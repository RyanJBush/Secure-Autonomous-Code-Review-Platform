"""Independent checks of the shipped, frozen evidence without invoking scan or score."""
import difflib
import json
import re
import tempfile
import unittest
from pathlib import Path

from benchmark.fixtures import HERE, build, fixture_git


def load(path):
    return json.loads(path.read_bytes())


class SavedEvidenceTests(unittest.TestCase):
    def test_reports_against_git_labels_and_markdown(self):
        evidence = HERE.parent / "evidence"
        totals = load(evidence / "metrics.json")
        for split in ("dev", "heldout"):
            case = load(HERE / f"{split}.json")
            labels = load(HERE / f"{split}_labels.json")
            positives = set(map(tuple, labels["changed"]))
            unchanged = set(map(tuple, labels["unchanged"]))
            with tempfile.TemporaryDirectory() as private:
                repo = Path(private) / "fixture"
                base, head = build(repo, split)
                for mode in ("changed", "full"):
                    with self.subTest(split=split, mode=mode):
                        folder = evidence / split / mode
                        report = load(folder / "review.json")
                        self.assertEqual((report["base"], report["head"]), (base, head))
                        self.assertEqual(report["status"], "partial")
                        self.assertEqual({r["path"]: r["status"] for r in report["coverage"]},
                                         labels["coverage"])
                        for row in report["coverage"]:
                            if row["status"] == "analyzed":
                                blob_id = fixture_git(repo, "rev-parse", head + ":" + row["path"]).decode().strip()
                                self.assertEqual(blob_id, row["blob"])
                        md = (folder / "review.md").read_text(encoding="utf-8")
                        locations = re.findall(r'^### ([A-Z0-9-]+)\n\n    (".*") line (\d+) at ([a-f0-9]+)$', md, re.M)
                        keys = set()
                        for f, (rule, path, line, commit) in zip(report["findings"], locations, strict=True):
                            name = f["path"]
                            self.assertEqual((rule, json.loads(path), int(line), commit),
                                             (f["rule"], name, f["line"], head))
                            self.assertEqual(f["head"], head)
                            self.assertTrue(f["anchor_start"] <= f["line"] <= f["anchor_end"])
                            old = case["base"].get(name, "").splitlines()
                            new = case["head"][name].splitlines()
                            added = {n for op, _, _, lo, hi in difflib.SequenceMatcher(None, old, new).get_opcodes()
                                     if op != "equal" for n in range(lo + 1, hi + 1)}
                            self.assertEqual(f["changed"], f["line"] in added)
                            self.assertIn(f["rationale"], md)
                            self.assertIn(f["remediation"], md)
                            keys.add((name, rule, int(line)))
                        self.assertEqual(len(keys), len(locations))
                        metrics = totals[split][mode]
                        tp = len(keys & positives)
                        noise = len(keys & unchanged)
                        self.assertEqual((tp, len(keys - positives - unchanged), len(positives - keys), noise),
                                         tuple(metrics[k] for k in ("correct", "false", "missed", "unchanged_noise")))
                        for metric, denominator in (("recall", len(positives)), ("precision", len(keys))):
                            self.assertEqual(metrics[metric], {"numerator": tp, "denominator": denominator,
                                                               "value": tp / denominator if denominator else None})
                        for metric, status in (("skipped", "skipped"), ("errors", "error"), ("analyzed", "analyzed")):
                            self.assertEqual(metrics[metric], list(labels["coverage"].values()).count(status))
