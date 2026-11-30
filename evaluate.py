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


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, payload):
    path.write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n")


def verify_freeze():
    for name, expected in read(HERE / "freeze-scope-v2.json").items():
        digest = hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        if digest != expected:
            raise ValueError("frozen input differs: " + name)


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
    write(out / "metrics.json", recompute(out))


def recompute(out):
    verify_freeze()
    totals = {}
    for split in ("dev", "heldout"):
        target = out / split
        commits = read(target / "commits.json")
        labels = read(HERE / (split + "_labels.json"))
        totals[split] = {mode: score(read(target / mode / "review.json"), labels,
                                     mode=mode, **commits) for mode in ("changed", "full")}
    return totals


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
        if recompute(args.verify) != read(args.verify / "metrics.json"):
            raise SystemExit("metrics differ")
        print("Frozen inputs and all four saved metric records verified.")
