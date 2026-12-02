"""Manifest selection for `evaluate.py --verify` and the freeze digest checks."""
import json
import tempfile
import unittest
from pathlib import Path

import evaluate

ROOT = evaluate.ROOT


class ManifestSelectionTests(unittest.TestCase):
    def test_each_results_directory_uses_its_own_manifest(self):
        self.assertEqual(evaluate.manifest_for(ROOT / "evidence"), "freeze.json")
        self.assertEqual(evaluate.manifest_for(ROOT / "results" / "scope-v2"), "freeze-scope-v2.json")
        with self.assertRaises(SystemExit):
            evaluate.manifest_for(ROOT / "benchmark")

    def test_original_evidence_rescores_against_original_freeze(self):
        manifest, differing = evaluate.verify(ROOT / "evidence")
        self.assertEqual(manifest, "freeze.json")
        # The v2 rules and the revised evaluator post-date the original freeze; rescoring does not run them.
        self.assertEqual(differing, ["evaluate.py", "reviewer/rules.py"])

    def test_scope_v2_results_rescore_against_v2_freeze(self):
        manifest, differing = evaluate.verify(ROOT / "results" / "scope-v2")
        self.assertEqual(manifest, "freeze-scope-v2.json")
        self.assertEqual(differing, ["evaluate.py"])

    def test_current_manifest_pins_everything_that_out_runs(self):
        self.assertEqual(evaluate.verify_freeze(), [])

    def test_scope_v2_heldout_is_labelled_post_hoc(self):
        notes = json.loads((ROOT / "results" / "scope-v2" / "metrics.json").read_text(encoding="utf-8"))["notes"]
        self.assertTrue(notes["heldout"].startswith("post-hoc regression check on the known miss"))
        self.assertIn("not an unbiased held-out estimate", notes["heldout"])

    def test_scoring_inputs_are_enforced_and_producers_only_when_regenerating(self):
        original = json.loads((evaluate.HERE / "freeze.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            labels = Path(tmp) / "labels.json"
            labels.write_text(json.dumps(dict(original, **{"benchmark/heldout_labels.json": "0" * 64})))
            with self.assertRaisesRegex(ValueError, "heldout_labels"):
                evaluate.verify_freeze(labels, rescore_only=True)
            rules = Path(tmp) / "rules.json"
            current = json.loads((evaluate.HERE / evaluate.CURRENT_MANIFEST).read_text(encoding="utf-8"))
            rules.write_text(json.dumps(dict(current, **{"reviewer/rules.py": "0" * 64})))
            self.assertEqual(evaluate.verify_freeze(rules, rescore_only=True), ["reviewer/rules.py"])
            with self.assertRaisesRegex(ValueError, "rules.py"):
                evaluate.verify_freeze(rules)
