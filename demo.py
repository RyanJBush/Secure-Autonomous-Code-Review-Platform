import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

from benchmark.fixtures import build

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the public reviewer on an inert temporary fixture.")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "fixture"
        base, head = build(repo, "dev")
        command = [sys.executable, "-I", "-B", str(Path(__file__).with_name("review.py")),
                   "--repo", str(repo), "--base", base, "--head", head, "--out", args.out]
        run = subprocess.run(command)
        if run.returncode != 3:
            raise SystemExit(run.returncode or "expected partial coverage")
        print("Demo completed with expected partial coverage. See review.json and review.md.")
