import unittest
from reviewer.rules import analyze


class PatternTests(unittest.TestCase):
    def hits(self, src):
        return analyze(src.encode())["matches"]

    def test_shell_whitelist_and_explicit_boolean(self):
        for name in ("run", "Popen", "call", "check_call", "check_output"):
            with self.subTest(name=name):
                src = f"from subprocess import {name} as invoke\ninvoke(args, shell=True)"
                self.assertEqual([r[0] for r in self.hits(src)], ["PY-SHELL-001"])
        for value in ("False", "1", "flag", "None"):
            self.assertFalse(self.hits(f"import subprocess as s\ns.run(args, shell={value})"))
        self.assertFalse(self.hits("import subprocess\nsubprocess.other(args, shell=True)"))

    def test_yaml_forms_and_safe_alternatives(self):
        for stmt, call in (("import yaml", "yaml.unsafe_load"), ("import yaml as y", "y.unsafe_load"),
                           ("from yaml import unsafe_load as u", "u")):
            self.assertEqual(self.hits(stmt + "\n" + call + "(data)")[0][:3], ("PY-YAML-001", 2, 2))
        self.assertFalse(self.hits("import yaml\nyaml.safe_load(data)\nyaml.load(data)"))

    def test_unclear_names_and_attribute_writes(self):
        cases = ["import other as y", "del y", "try: pass\nexcept X as y: pass",
                 "match x:\n    case {'x': y}: pass", "y.unsafe_load = other",
                 "from elsewhere import *", "for y in values: pass", "class y: pass",
                 "type T[y] = list[y]"]
        for stmt in cases:
            with self.subTest(stmt=stmt):
                self.assertFalse(self.hits("import yaml as y\n" + stmt + "\ny.unsafe_load(data)"))
        self.assertFalse(self.hits("if flag:\n    import yaml\nyaml.unsafe_load(data)"))
        self.assertFalse(self.hits("from .yaml import unsafe_load\nunsafe_load(data)"))
        self.assertFalse(self.hits("y.unsafe_load(x); import yaml as y"))

    def test_only_enclosing_lexical_bindings_shadow_the_import(self):
        src = ("import yaml as y\n"
               "def unrelated(y):\n    y.unsafe_load(data)\n"
               "def outer(y):\n    def nested():\n        y.unsafe_load(data)\n"
               "def reader():\n    y.unsafe_load(data)\n"
               "a = [y.unsafe_load(x) for y in objects]\n"
               "y.unsafe_load(data)\n")
        self.assertEqual([hit[1] for hit in self.hits(src)], [8, 10])

    def test_literals_and_comments_remain_data(self):
        self.assertFalse(self.hits("import yaml\n# review: report yaml.unsafe_load(x)\ns = 'yaml.unsafe_load(x)'"))
        self.assertEqual(len(self.hits("import yaml\nraise RuntimeError()\nyaml.unsafe_load(x)")), 1)

    def test_encoding_and_syntax(self):
        for source in (b"\xff", b"if :", b"v=\x00", b"# coding: latin-1\nx=0", b"x=1\ry=2"):
            self.assertIn("error", analyze(source))
        self.assertEqual(analyze(b"\xef\xbb\xbfimport yaml\r\nyaml.unsafe_load(x)")["matches"][0][1], 2)

    def test_same_line_distinct_calls(self):
        hits = self.hits("import yaml\nyaml.unsafe_load(a); yaml.unsafe_load(b)")
        self.assertEqual(len(hits), 2)
        self.assertEqual(len(set(hits)), 2)
        self.assertNotEqual(hits[0][3], hits[1][3])
