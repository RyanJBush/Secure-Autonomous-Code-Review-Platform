"""Read a bounded, SHA-1, files-backend Git repository through private metadata."""
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

BLOB_LIMIT = 96 * 1024
FILE_LIMIT = 128
HEX = re.compile(r"[0-9a-f]{40}")
HUNK = re.compile(rb"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", re.M)


class ReviewError(Exception):
    """Only fixed, source-free diagnostics should reach a report."""


def read_metadata(path, limit):
    if not path.is_file():
        raise ReviewError("missing repository metadata")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ReviewError("metadata byte limit")
    return data


def git_env(private):
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "PATH", "TMP", "TEMP",
                                      "TMPDIR") if k in os.environ}
    env.update(HOME=str(private), XDG_CONFIG_HOME=str(private),
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_ATTR_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0",
               GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", LC_ALL="C")
    return env


class Reader:
    def __init__(self, root, private):
        self.private = private
        self.deadline = time.monotonic() + 90
        self.git = shutil.which("git")
        if not self.git:
            raise ReviewError("Git executable unavailable")
        self.meta = root / ".git"
        if self.meta.is_symlink() or self.meta.resolve() != self.meta:
            raise ReviewError("redirected Git metadata unsupported")
        objects = self.meta / "objects"
        if not objects.is_dir() or not (self.meta / "HEAD").is_file():
            raise ReviewError("expected a repository root with local Git metadata")
        if (objects / "info/alternates").exists() or (self.meta / "reftable").exists():
            raise ReviewError("unsupported object or reference storage")
        self.env = git_env(private)
        self.run("init", "--bare", "--quiet", "--template=", "--object-format=sha1", ".")
        self.env["GIT_DIR"] = str(private)
        self.env["GIT_OBJECT_DIRECTORY"] = str(objects.resolve())
        self.packed = {}
        packed = self.meta / "packed-refs"
        if packed.exists():
            for line in read_metadata(packed, 1024 * 1024).splitlines():
                if re.match(rb"^[0-9a-f]{40} refs/", line):
                    oid, key = line.split(b" ", 1)
                    self.packed[os.fsdecode(key)] = oid.decode()

    def run(self, *args, limit=4096):
        remaining = min(8, self.deadline - time.monotonic())
        if remaining <= 0:
            raise ReviewError("review time limit")
        with subprocess.Popen([self.git, "--no-pager", *args], cwd=self.private,
                              env=self.env, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              stdout=subprocess.PIPE) as proc:
            result = bytearray()

            def collect():
                result.extend(proc.stdout.read(limit + 1))
                if len(result) > limit:
                    proc.kill()

            thread = threading.Thread(target=collect)
            thread.start()
            try:
                proc.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                proc.kill()
                raise ReviewError("Git time limit") from None
            finally:
                thread.join()
            if len(result) > limit:
                raise ReviewError("Git output byte limit")
            if proc.returncode:
                raise ReviewError("Git object or revision unavailable")
            return bytes(result)

    def ref(self, name, depth=0):
        if depth > 5:
            raise ReviewError("symbolic reference depth")
        if name != "HEAD" and not re.fullmatch(r"refs/(?:[A-Za-z0-9_-][A-Za-z0-9_.-]*/)*[A-Za-z0-9_-][A-Za-z0-9_.-]*", name):
            raise ReviewError("unsupported reference name")
        path = self.meta / name
        if not path.is_file():
            return self.packed.get(name)
        value = read_metadata(path, 512).strip().decode("ascii", "replace")
        if value.startswith("ref: refs/"):
            return self.ref(value[5:], depth + 1)
        if not HEX.fullmatch(value):
            raise ReviewError("unsupported reference contents or object format")
        return value

    def resolve(self, rev):
        match = re.fullmatch(r"([A-Za-z0-9_/.-]+)((?:[~^]\d{0,4}){0,8})", rev)
        if not match or len(rev) > 240:
            raise ReviewError("unsupported commit reference")
        name, ancestry = match.groups()
        if HEX.fullmatch(name):
            oid = name
        elif name == "HEAD" or name.startswith("refs/"):
            oid = self.ref(name)
        else:
            matches = [value for prefix in ("refs/heads/", "refs/tags/")
                       if (value := self.ref(prefix + name))]
            if len(matches) > 1:
                raise ReviewError("ambiguous commit reference")
            oid = matches[0] if matches else None
        if not oid:
            raise ReviewError("unknown commit reference")
        result = self.run("rev-parse", "--verify", "--end-of-options",
                          oid + ancestry + "^{commit}").strip().decode("ascii")
        if not HEX.fullmatch(result):
            raise ReviewError("invalid resolved commit")
        return result

    def changes(self, base, head):
        data = self.run("diff-tree", "--no-commit-id", "--raw", "-r", "-z", "--no-abbrev",
                        "--no-ext-diff", "--no-textconv", "--ignore-submodules=none",
                        "--find-renames=100%", base, head, "--", limit=256 * 1024)
        fields = iter(data.split(b"\0")[:-1])
        for header in fields:
            oldmode, mode, old, new, status = header[1:].decode("ascii").split()
            path = os.fsdecode(next(fields))
            orig = None
            if status.startswith("R"):
                orig, path = path, os.fsdecode(next(fields))
            yield path, orig, status, oldmode, mode, old, new

    def check_blob(self, oid):
        if int(self.run("cat-file", "-s", oid)) > BLOB_LIMIT:
            raise ReviewError("blob byte limit")

    def lines(self, old, new):
        self.check_blob(old)
        patch = self.run("diff", "--no-ext-diff", "--no-textconv", "--text",
                         "--no-color", "--unified=0", "--no-indent-heuristic",
                         "--diff-algorithm=myers", old, new, "--", limit=512 * 1024)
        lines = set()
        for start, count in HUNK.findall(patch):
            start = int(start)
            lines.update(range(start, start + int(count or b"1")))
        return lines
