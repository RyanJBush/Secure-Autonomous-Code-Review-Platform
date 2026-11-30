import json
from pathlib import Path

from .gitread import ReviewError


def markdown(report):
    lines = ["# Python change review", "", f"Base commit: {report['base']}",
             f"Head commit: {report['head']}", f"Reporting mode: {report['mode']}",
             f"Coverage: {report['status']}", "", "## Findings", ""]
    if not report["findings"]:
        lines.append("No matching advisory findings in analyzed files.")
    for f in report["findings"]:
        lines.extend([f"### {f['rule']}", "",
                      f"    {json.dumps(f['path'])} line {f['line']} at {f['head']}",
                      f"    anchor {f['anchor_start']}-{f['anchor_end']}, start column {f['anchor_column']}, changed={f['changed']}",
                      "", f["rationale"], "", f["remediation"], ""])
    counts = report["counts"]
    summary = ", ".join(f"{counts[k]} {k}" for k in ("analyzed", "skipped", "error"))
    lines.extend(["", "## Coverage", "", summary, ""])
    for c in report["coverage"]:
        origin = " from " + json.dumps(c["previous_path"]) if "previous_path" in c else ""
        lines.append(f"    {json.dumps(c['path'])}{origin} [{c['change']}] {c['status']}  {c.get('reason', c.get('blob', ''))}")
    lines.extend(["", *report["scan_errors"]])
    return "\n".join(lines).rstrip() + "\n"


def destination(repo, output):
    # Resolve parent links, including existing Windows junctions, before creating anything.
    target = Path(output).resolve()
    if target.is_relative_to(repo.resolve()):
        raise ReviewError("choose output outside the reviewed repository")
    if target.exists() or not target.parent.is_dir():
        raise ReviewError("choose a new output directory under an existing parent")
    return target


def save(report, target):
    payload = json.dumps(report, indent=2, ensure_ascii=True, sort_keys=True) + "\n"
    md = markdown(report)
    target.mkdir()
    try:
        for name, content in (("review.json", payload), ("review.md", md)):
            with (target / name).open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(content)
    except BaseException:
        for name in ("review.json", "review.md"):
            (target / name).unlink(missing_ok=True)
        target.rmdir()
        raise
