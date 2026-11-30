"""Recompute classification and coverage from saved reports and manual labels."""
from collections import Counter


def score(report, labels, *, head, base, mode):
    if (report["head"], report["base"], report["mode"]) != (head, base, mode):
        raise ValueError("wrong snapshot or mode")
    rows = report["coverage"]
    coverage = {r["path"]: r["status"] for r in rows}
    if coverage != labels["coverage"] or len(coverage) != len(rows) or report["scan_errors"]:
        raise ValueError("coverage differs from labels")
    counts = Counter(coverage.values())
    if any(report["counts"][k] != counts[k] for k in ("analyzed", "error", "skipped")):
        raise ValueError("inconsistent coverage counts")
    targets = set(map(tuple, labels["changed"]))
    noise = set(map(tuple, labels["unchanged"]))
    correct = false = unchanged = 0
    for f in report["findings"]:
        if f["head"] != head or coverage.get(f["path"]) != "analyzed":
            raise ValueError("finding has invalid provenance")
        key = (f["path"], f["rule"], f["line"])
        if key in targets and f["changed"]:
            targets.remove(key)
            correct += 1
        elif key in noise and not f["changed"]:
            noise.remove(key)
            unchanged += 1
        else:
            false += 1
    predicted = correct + false + unchanged
    positives = correct + len(targets)
    return dict(correct=correct, false=false, unchanged_noise=unchanged, missed=len(targets),
                precision={"numerator": correct, "denominator": predicted,
                           "value": correct / predicted if predicted else None},
                recall={"numerator": correct, "denominator": positives,
                        "value": correct / positives if positives else None},
                analyzed=counts["analyzed"], skipped=counts["skipped"], errors=counts["error"])
