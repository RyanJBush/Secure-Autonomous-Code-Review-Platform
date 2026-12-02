import argparse
import hashlib
import json
import tempfile
from pathlib import Path

from benchmark.fixtures import HERE, build
from benchmark.score import score
from reviewer.report import save
from reviewer.scan import scan

ROOT = HERE.parent
# Manifest pinning the evaluator and implementation that `--out` runs now.
CURRENT_MANIFEST = "freeze-scope-v2.1.json"
# Each saved results directory is rescored against the manifest it was produced under.
MANIFESTS = {"evidence": "freeze.json", "results/scope-v2": "freeze-scope-v2.json"}
# Files that produce saved rows but are not executed when saved rows are rescored.
PRODUCERS = ("evaluate.py", "review.py", "reviewer/")
NOTES = {"heldout": "post-hoc regression check on the known miss, not an unbiased held-out estimate: "
                    "the scope-aware rule change was designed after the original held-out run and is "
                    "rescored on the same held-out fixtures"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, payload):
    path.write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n")


def verify_freeze(manifest=CURRENT_MANIFEST, rescore_only=False):
    """Check LF-normalized digests. With rescore_only, producer files are reported, not enforced."""
    differing = []
    for name, expected in read(HERE / manifest).items():
        digest = hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        if digest != expected:
            if rescore_only and name.startswith(PRODUCERS):
                differing.append(name)
            else:
                raise ValueError("frozen input differs from " + str(manifest) + ": " + name)
    return differing


def manifest_for(results):
    try:
        key = Path(results).resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        key = None
    if key not in MANIFESTS:
        raise SystemExit("no freeze manifest is recorded for results directory: " + str(results))
    return MANIFESTS[key]


def run(out):
    verify_freeze()
    out.mkdir()
    for split in ("dev", "heldout"):
        target = out / split
        target.mkdir()
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "fixture"
            base, head = build(repo, split)
            write(target / "commits.json", dict(base=base, head=head))
            for mode in ("changed", "full"):
                save(scan(repo, base, head, mode), target / mode)
    write(out / "metrics.json", dict(recompute(out), notes=NOTES))


def recompute(out):
    totals = {}
    for split in ("dev", "heldout"):
        target = out / split
        commits = read(target / "commits.json")
        labels = read(HERE / (split + "_labels.json"))
        totals[split] = {mode: score(read(target / mode / "review.json"), labels,
                                     mode=mode, **commits) for mode in ("changed", "full")}
    return totals


def verify(results):
    """Rescore saved rows against the manifest recorded for that results directory."""
    manifest = manifest_for(results)
    differing = verify_freeze(manifest, rescore_only=True)
    saved = read(Path(results) / "metrics.json")
    saved.pop("notes", None)
    if recompute(Path(results)) != saved:
        raise SystemExit("metrics differ")
    return manifest, differing


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--out", type=Path, help="new directory for both evaluation splits")
    group.add_argument("--verify", type=Path, help="rescore saved rows and compare with saved totals")
    args = cli.parse_args()
    if args.out:
        run(args.out)
        print((args.out / "metrics.json").read_text())
    else:
        manifest, differing = verify(args.verify)
        print("Scoring inputs match benchmark/" + manifest + " and all four saved metric records verified.")
        if differing:
            print("Producer files that differ from that manifest (not run when rescoring): " + ", ".join(differing))
