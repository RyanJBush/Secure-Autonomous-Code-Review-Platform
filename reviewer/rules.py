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


def matches(tree):
    nodes = list(ast.walk(tree))
    counts = Counter(name for node in nodes for name in bound_names(node))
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
