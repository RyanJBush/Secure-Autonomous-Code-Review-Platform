import json
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

from .gitread import BLOB_LIMIT, FILE_LIMIT, Reader, ReviewError
from .rules import RULES

WORKER = Path(__file__).with_name("rules.py").resolve()


def inspect(reader, row, mode):
    path, origin, status, oldmode, newmode, old, new = row
    entry = {"path": path, "change": status, "status": "skipped"}
    if origin is not None:
        entry["previous_path"] = origin
    if status == "D":
        entry["reason"] = "deleted; no head blob"
    elif status.startswith("R"):
        entry["reason"] = "exact-content rename; no changed head lines"
    elif not path.endswith(".py"):
        entry["reason"] = "unsupported extension"
    elif status not in {"A", "M"} or newmode not in {"100644", "100755"}:
        entry["reason"] = "unsupported change or file type"
    else:
        try:
            reader.check_blob(new)
            blob = reader.run("cat-file", "blob", new, limit=BLOB_LIMIT)
            if blob.count(b"\n") + int(bool(blob) and not blob.endswith(b"\n")) > 4096:
                raise ReviewError("source line limit")
            changed = None if status == "A" else reader.lines(old, new)
            remaining = min(4, reader.deadline - time.monotonic())
            if remaining <= 0:
                raise ReviewError("review time limit")
            proc = subprocess.run([sys.executable, "-I", "-B", str(WORKER)], input=blob,
                                  cwd=reader.private, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  timeout=remaining, check=False)
            if proc.returncode:
                raise ReviewError("parser worker failed")
            parsed = json.loads(proc.stdout)
            if "error" in parsed:
                raise ReviewError(parsed["error"])
            hits = []
            for rule, start, end, col, call_start, call_end, call_col in parsed["matches"]:
                line = start if changed is None else next(
                    (n for n in range(start, end + 1) if n in changed), None)
                if line is None and rule == "PY-SHELL-001":
                    selector_line = next((n for n in range(call_start, call_end + 1) if n in changed), None)
                    if selector_line is not None:
                        line, start, end, col = selector_line, call_start, call_end, call_col
                if mode == "changed" and line is None:
                    continue
                rationale, remediation = RULES[rule]
                hits.append(dict(path=path, rule=rule, line=line or start, anchor_start=start,
                                 anchor_end=end, anchor_column=col, changed=line is not None,
                                 rationale=rationale, remediation=remediation))
            entry.update(status="analyzed", blob=new)
            return entry, hits
        except (ReviewError, subprocess.TimeoutExpired) as exc:
            entry.update(status="error", reason=str(exc) if isinstance(exc, ReviewError) else "parser time limit")
    return entry, []


def scan(repo, base_ref, head_ref, mode="changed", *, scratch=None):
    if mode not in {"changed", "full"}:
        raise ReviewError("unsupported review mode")
    scratch = Path(scratch or tempfile.gettempdir()).resolve()
    if scratch.is_relative_to(repo.resolve()):
        raise ReviewError("choose a temporary directory outside the reviewed repository")
    with tempfile.TemporaryDirectory(prefix="review-", dir=scratch) as tmp:
        reader = Reader(repo, Path(tmp))
        base, head = reader.resolve(base_ref), reader.resolve(head_ref)
        coverage, findings, errors = [], [], []
        try:
            for i, row in enumerate(reader.changes(base, head)):
                if i >= FILE_LIMIT or time.monotonic() >= reader.deadline:
                    errors.append("file count or review time limit; remaining paths unexamined")
                    break
                entry, hits = inspect(reader, row, mode)
                coverage.append(entry)
                findings.extend(dict(head=head, **hit) for hit in hits)
        except ReviewError as exc:
            errors.append(str(exc))
    counts = Counter(c["status"] for c in coverage)
    return dict(schema=1, mode=mode, base=base, head=head,
                status="partial" if errors or counts["skipped"] or counts["error"] else "complete",
                counts={k: counts[k] for k in ("analyzed", "skipped", "error")},
                scan_errors=errors, coverage=sorted(coverage, key=lambda c: c["path"]),
                findings=sorted(findings, key=lambda f: (f["path"], f["line"], f["anchor_column"], f["rule"])))
