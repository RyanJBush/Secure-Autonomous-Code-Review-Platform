import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmark.fixtures import build, fixture_git
from benchmark.score import score
from reviewer.gitread import BLOB_LIMIT, Reader, ReviewError
from reviewer.report import destination, markdown
from reviewer.scan import scan

ROOT = Path(__file__).resolve().parents[1]


def fingerprint(repo):
    return {p.relative_to(repo).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in repo.rglob("*") if p.is_file()}


class RepositoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.repo = Path(cls.tmp.name) / "project"
        cls.base, cls.head = build(cls.repo, "dev")

    def cli(self, output, base=None, head=None):
        return subprocess.run([sys.executable, "-I", "-B", str(ROOT / "review.py"),
                               "--repo", str(self.repo), "--base", base or self.base,
                               "--head", head or self.head, "--out", str(output)],
                              capture_output=True, check=False)

    def test_changed_lines_and_baseline(self):
        report = scan(self.repo, self.base, self.head)
        self.assertEqual([(f["path"], f["line"]) for f in report["findings"]],
                         [("demo file.py", 6), ("loader.py", 2)])
        self.assertEqual(report["counts"], {"analyzed": 4, "skipped": 1, "error": 1})
        full = scan(self.repo, self.base, self.head, "full")
        self.assertEqual([x["line"] for x in full["findings"] if not x["changed"]], [2])
        self.assertEqual(report["findings"], [x for x in full["findings"] if x["changed"]])

    def test_external_reports_deterministic_and_source_free(self):
        out = Path(self.tmp.name)
        for name in ("one", "two"):
            self.assertEqual(self.cli(out / name).returncode, 3)
        for name in ("review.json", "review.md"):
            self.assertEqual((out / "one" / name).read_bytes(), (out / "two" / name).read_bytes())
        report = json.loads((out / "one/review.json").read_bytes())
        md = (out / "one/review.md").read_text(encoding="utf-8")
        self.assertEqual(markdown(report), md)
        for f in report["findings"]:
            self.assertIn(f'    {json.dumps(f["path"])} line {f["line"]} at {self.head}', md)
            for key in ("rule", "rationale", "remediation"):
                self.assertIn(f[key], md)
        for private in ("load(document)", "flag = True", "sp.run(", "def missing("):
            self.assertNotIn(private, md + json.dumps(report))

    def test_invalid_or_reused_destination(self):
        inside = self.repo / "report"
        self.assertEqual(self.cli(inside).returncode, 2)
        self.assertFalse(inside.exists())
        existing = Path(self.tmp.name) / "exists"
        existing.mkdir()
        self.assertEqual(self.cli(existing).returncode, 2)
        self.assertEqual(list(existing.iterdir()), [])
        with self.assertRaises(ReviewError):
            destination(self.repo, self.repo.parent / "project" / ".git" / "x")

    def test_invalid_ref_does_not_create_report(self):
        for name in ("--all", "../outside", "missing", "HEAD:path"):
            with self.subTest(name=name):
                output = Path(self.tmp.name) / "failed"
                self.assertEqual(self.cli(output, head=name).returncode, 2)
                self.assertFalse(output.exists())

    def test_no_change_complete(self):
        result = scan(self.repo, "HEAD", "HEAD")
        self.assertEqual((result["status"], result["findings"], result["coverage"]), ("complete", [], []))

    def test_bounded_inventory_and_git_output(self):
        with patch("reviewer.scan.FILE_LIMIT", 1):
            report = scan(self.repo, "HEAD~1", "HEAD")
        self.assertEqual(report["status"], "partial")
        self.assertTrue(report["scan_errors"])
        with tempfile.TemporaryDirectory() as private:
            reader = Reader(self.repo, Path(private))
            with self.assertRaisesRegex(ReviewError, "output byte limit"):
                reader.run("cat-file", "-p", self.head, limit=2)

    def test_worker_timeout_visible(self):
        # Run Git normally. Only the parser worker is simulated as timing out.
        with patch("reviewer.scan.subprocess.run", side_effect=subprocess.TimeoutExpired("worker", 4)):
            report = scan(self.repo, self.base, self.head)
        self.assertEqual(report["status"], "partial")
        self.assertIn("parser time limit", {r.get("reason") for r in report["coverage"]})

    def test_ref_resolution_tags_ambiguity_and_packing(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "fixture"
            base, head = build(repo, "dev")
            fixture_git(repo, "tag", "-a", "v1", "-m", "fixture")
            fixture_git(repo, "tag", "fixture", base)
            fixture_git(repo, "pack-refs", "--all")
            with tempfile.TemporaryDirectory() as private:
                reader = Reader(repo, Path(private))
                for rev in ("v1", head, "HEAD", "refs/heads/fixture"):
                    self.assertEqual(reader.resolve(rev), head)
                self.assertEqual(reader.resolve("v1^"), base)
                with self.assertRaisesRegex(ReviewError, "ambiguous"):
                    reader.resolve("fixture")

    def test_dirty_checkout_and_external_helpers(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "target"
            base, head = build(repo, "dev")
            (repo / "demo file.py").write_bytes(b"staged draft\n")
            fixture_git(repo, "add", "--", "demo file.py")
            (repo / "demo file.py").write_bytes(b"unstaged draft\n")
            (repo / "draft.txt").write_bytes(b"untracked\n")
            (repo / ".gitattributes").write_bytes(b"*.py diff=observer\n")
            missing = "fixture-helper-does-not-exist"
            fixture_git(repo, "config", "diff.external", missing)
            fixture_git(repo, "config", "diff.observer.textconv", missing)
            fixture_git(repo, "config", "diff.observer.command", missing)
            # Include the attribute in a commit as well as in the dirty worktree.
            fixture_git(repo, "add", ".gitattributes")
            fixture_git(repo, "commit", "--only", "-qm", "attributes", "--", ".gitattributes")
            observed_head = fixture_git(repo, "rev-parse", "HEAD").decode().strip()
            before = fingerprint(repo)
            original = subprocess.Popen
            commands = []

            def record(argv, **kwargs):
                commands.append((argv, kwargs["cwd"]))
                return original(argv, **kwargs)

            with patch.dict(os.environ, {"GIT_EXTERNAL_DIFF": missing, "GIT_DIR": "bogus"}):
                with patch("subprocess.Popen", side_effect=record):
                    report = scan(repo, base, observed_head)
            self.assertEqual(before, fingerprint(repo))
            self.assertEqual([(f["head"], f["line"]) for f in report["findings"]],
                             [(observed_head, 6), (observed_head, 2)])
            diffs = [args for args, _ in commands if "diff" in args or "diff-tree" in args]
            self.assertTrue(diffs)
            for args in diffs:
                self.assertIn("--no-ext-diff", args)
                self.assertIn("--no-textconv", args)
            self.assertTrue(all(not Path(cwd).is_relative_to(repo) for _, cwd in commands))
            self.assertFalse(any(missing in args for args, _ in commands))

    def test_multiline_selector_keyword_unchanged_args_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "fixture"
            _, _ = build(repo, "dev")
            name = "case.py"
            src = b"import subprocess as s\ns.other(\n    value,\n    shell=True,\n)\n"
            (repo / name).write_bytes(src)
            fixture_git(repo, "add", name)
            fixture_git(repo, "commit", "-qm", "base")
            (repo / name).write_bytes(src.replace(b"s.other(", b"s.run("))
            fixture_git(repo, "add", name)
            blob = fixture_git(repo, "hash-object", "-w", "--stdin", data=b"ignored-target\n").decode().strip()
            fixture_git(repo, "update-index", "--add", "--cacheinfo", f"120000,{blob},link.py")
            fixture_git(repo, "commit", "-qm", "head")
            result = scan(repo, "HEAD^", "HEAD")
            self.assertEqual([f["line"] for f in result["findings"]], [2])
            self.assertEqual(result["coverage"][1]["status"], "skipped")
            (repo / name).write_bytes(src.replace(b"s.other(", b"s.run(").replace(b"value,", b"other,"))
            fixture_git(repo, "add", name)
            fixture_git(repo, "commit", "-qm", "argument only")
            self.assertEqual(scan(repo, "HEAD^", "HEAD")["findings"], [])

    def test_large_source_and_exact_rename_delete(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "fixture"
            build(repo, "dev")
            fixture_git(repo, "mv", "demo file.py", "moved.py")
            fixture_git(repo, "rm", "safe.py")
            (repo / "large.py").write_bytes(b"#" * (BLOB_LIMIT + 1))
            fixture_git(repo, "add", "large.py")
            fixture_git(repo, "commit", "-qm", "scope")
            r = scan(repo, "HEAD^", "HEAD")
            self.assertEqual(r["counts"], {"analyzed": 0, "skipped": 2, "error": 1})
            self.assertEqual(r["coverage"][1]["previous_path"], "demo file.py")
            self.assertEqual(r["coverage"][0]["reason"], "blob byte limit")

    def test_undefined_metrics(self):
        r = scan(self.repo, "HEAD", "HEAD")
        m = score(r, {"coverage": {}, "changed": [], "unchanged": []},
                  mode="changed", base=self.head, head=self.head)
        self.assertIsNone(m["precision"]["value"])
        self.assertIsNone(m["recall"]["value"])

    def test_edited_move_is_delete_plus_add(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "fixture"
            build(repo, "dev")
            fixture_git(repo, "mv", "loader.py", "another.py")
            with (repo / "another.py").open("ab") as stream:
                stream.write(b"# extra line\n")
            fixture_git(repo, "add", "another.py")
            fixture_git(repo, "commit", "-qm", "edited move")
            result = scan(repo, "HEAD^", "HEAD")
            self.assertEqual([r["change"] for r in result["coverage"]], ["A", "D"])
            self.assertEqual([(f["path"], f["line"]) for f in result["findings"]], [("another.py", 2)])

    def test_single_finding_when_two_anchors_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "fixture"
            build(repo, "dev")
            path = repo / "test.py"
            path.write_bytes(b"import subprocess as s\ns.other(\n    args,\n    shell=False,\n)\n")
            fixture_git(repo, "add", "test.py")
            fixture_git(repo, "commit", "-qm", "before")
            path.write_bytes(path.read_bytes().replace(b"s.other", b"s.run").replace(b"False", b"True"))
            fixture_git(repo, "add", "test.py")
            fixture_git(repo, "commit", "-qm", "after")
            report = scan(repo, "HEAD^", "HEAD")
            self.assertEqual([f["line"] for f in report["findings"]], [4])
