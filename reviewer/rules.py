"""Trusted AST worker. Input is UTF-8 data. Output contains positions and IDs only."""
import ast
import io
import json
import sys
import tokenize
import warnings
from collections import Counter

SHELL = {"run", "Popen", "call", "check_call", "check_output"}
RULES = {
    "PY-SHELL-001": (
        "This subprocess call explicitly enables shell parsing. Its arguments may be interpreted as shell syntax.",
        "Check whether shell features are needed. Prefer an argument list with shell=False."),
    "PY-YAML-001": (
        "This call selects PyYAML's unsafe loader, which can construct Python objects.",
        "Use yaml.safe_load for ordinary YAML data and validate the expected structure."),
}


def bound_names(node):
    if isinstance(node, ast.alias):
        yield node.asname or node.name.split(".")[0]
    elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
        yield node.id
    elif isinstance(node, ast.arg):
        yield node.arg
    elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
                           ast.ExceptHandler, ast.MatchAs, ast.MatchStar, ast.MatchMapping)):
        yield getattr(node, "name", None) or getattr(node, "rest", None)
    elif isinstance(node, (ast.Global, ast.Nonlocal)):
        yield from node.names
    elif type(node).__name__ in {"TypeVar", "ParamSpec", "TypeVarTuple"}:
        yield node.name


class Scope:
    def __init__(self, parent=None, is_class=False):
        self.parent = parent
        self.is_class = is_class
        self.names = Counter()

    def shadows(self, name):
        scope = self
        while scope.parent is not None:
            if name in scope.names or "*" in scope.names:
                return True
            scope = scope.parent
        return False


def lexical_scopes(tree):
    """Index nodes and bindings; resolve only the original unconditional module imports."""
    module = Scope()
    locations = {}

    def visit(node, scope):
        locations[node] = scope
        scope.names.update(name for name in bound_names(node) if name)
        if isinstance(node, ast.Global):
            # A nested global write can affect any caller; conservatively suppress it.
            module.names.update(node.names)
        children = list(ast.iter_child_nodes(node))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            # Methods do not close over the class namespace. Defaults, decorators,
            # annotations and class bases are evaluated in the enclosing scope.
            nested = Scope(scope.parent if scope.is_class else scope, isinstance(node, ast.ClassDef))
            body = [node.body] if isinstance(node, ast.Lambda) else node.body
            for child in children:
                if child in body:
                    visit(child, nested)
                elif isinstance(child, ast.arguments):
                    for arg in ast.iter_child_nodes(child):
                        if isinstance(arg, ast.arg):
                            nested.names[arg.arg] += 1
                            if arg.annotation:
                                visit(arg.annotation, scope)
                        else:
                            visit(arg, scope)
                else:
                    visit(child, scope)
            return
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            nested = Scope(scope.parent if scope.is_class else scope)
            first = node.generators[0]
            visit(first.iter, scope)
            for gen in node.generators:
                visit(gen.target, nested)
                if gen is not first:
                    visit(gen.iter, nested)
                for condition in gen.ifs:
                    visit(condition, nested)
            for child in children:
                if not isinstance(child, ast.comprehension):
                    visit(child, nested)
            # Assignment expressions bind outside a comprehension.
            for expr in ast.walk(node):
                if isinstance(expr, ast.NamedExpr):
                    scope.names.update(bound_names(expr.target))
            return
        for child in children:
            visit(child, scope)

    visit(tree, module)
    return module, locations


def matches(tree):
    module, locations = lexical_scopes(tree)
    nodes = locations.keys()
    counts = module.names
    if "*" in counts:
        return []
    imports = {}
    for stmt in tree.body:
        if isinstance(stmt, (ast.Import, ast.ImportFrom)):
            for alias in stmt.names:
                local = alias.asname or alias.name.split(".")[0]
                if counts[local] != 1:
                    continue
                if isinstance(stmt, ast.Import) and alias.name in {"subprocess", "yaml"}:
                    imports[local] = (alias.name, (stmt.end_lineno, stmt.end_col_offset))
                elif isinstance(stmt, ast.ImportFrom) and stmt.level == 0 and stmt.module in {"subprocess", "yaml"}:
                    imports[local] = (stmt.module + "." + alias.name, (stmt.end_lineno, stmt.end_col_offset))

    def target(func):
        if isinstance(func, ast.Name):
            key, suffix = func.id, ""
        elif isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            key, suffix = func.value.id, "." + func.attr
        else:
            return None
        if locations[func].shadows(key):
            return None
        binding = imports.get(key)
        if binding and binding[1] <= (func.lineno, func.col_offset):
            return binding[0] + suffix
        return None

    rebound = {target(n) for n in nodes if isinstance(n, ast.Attribute)
               and isinstance(n.ctx, (ast.Store, ast.Del))}
    hits = set()
    for node in nodes:
        if not isinstance(node, ast.Call):
            continue
        name = target(node.func)
        if not name or name in rebound:
            continue
        if name == "yaml.unsafe_load":
            rule, anchor = "PY-YAML-001", node.func
        elif name.startswith("subprocess.") and name[11:] in SHELL:
            anchor = next((k for k in node.keywords if k.arg == "shell"
                           and isinstance(k.value, ast.Constant) and k.value.value is True), None)
            if anchor is None:
                continue
            rule = "PY-SHELL-001"
        else:
            continue
        hits.add((rule, anchor.lineno, anchor.end_lineno, anchor.col_offset + 1,
                  node.func.lineno, node.func.end_lineno, node.func.col_offset + 1))
    return sorted(hits)


def analyze(data):
    try:
        encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
        if encoding not in {"utf-8", "utf-8-sig"}:
            return {"error": "unsupported source encoding"}
        source = data.decode(encoding)
        if "\r" in source.replace("\r\n", ""):
            return {"error": "unsupported CR-only line breaks"}
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(source)
        return {"matches": matches(tree)}
    except (SyntaxError, UnicodeError, ValueError):
        return {"error": "invalid Python source or encoding"}
    except (RecursionError, MemoryError):
        return {"error": "parser resource limit"}


if __name__ == "__main__":
    print(json.dumps(analyze(sys.stdin.buffer.read(96 * 1024 + 1))))
