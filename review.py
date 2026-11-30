"""CLI entry point. Run with python -I -B from the trusted reviewer checkout."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reviewer.gitread import ReviewError
from reviewer.report import destination, save
from reviewer.scan import scan


def main():
    cli = argparse.ArgumentParser(description="Review changed Python lines in two local Git commits.")
    for flag in ("repo", "base", "head", "out"):
        cli.add_argument("--" + flag, required=True)
    args = cli.parse_args()
    try:
        root = Path(args.repo).resolve(strict=True)
        output = destination(root, args.out)
        result = scan(root, args.base, args.head, scratch=output.parent)
        save(result, output)
    except (ReviewError, OSError, RuntimeError) as exc:
        print(str(exc) if isinstance(exc, ReviewError) else "repository or output I/O failed", file=sys.stderr)
        return 2
    print(f"{result['status']}: {len(result['findings'])} findings; "
          f"{result['counts']['skipped']} skipped; {result['counts']['error']} errors")
    return 3 if result["status"] == "partial" else 0


if __name__ == "__main__":
    sys.exit(main())
