"""Only constructs repositories from the bundled, trusted synthetic fixture manifests."""
import json
import shutil
import subprocess
from pathlib import Path

from reviewer.gitread import git_env

HERE = Path(__file__).resolve().parent


def fixture_git(repo, *args, data=None):
    env = git_env(repo.parent)
    env.update(GIT_AUTHOR_NAME="Fixture", GIT_COMMITTER_NAME="Fixture",
               GIT_AUTHOR_EMAIL="fixture@example.invalid", GIT_COMMITTER_EMAIL="fixture@example.invalid",
               GIT_AUTHOR_DATE="2001-01-01T00:00:00Z", GIT_COMMITTER_DATE="2001-01-01T00:00:00Z")
    return subprocess.run([shutil.which("git"), "-c", "core.autocrlf=false", *args],
                          input=data, cwd=repo, env=env, check=True, capture_output=True).stdout


def build(repo, split):
    spec = json.loads((HERE / (split + ".json")).read_text(encoding="utf-8"))
    repo.mkdir()
    fixture_git(repo, "init", "--quiet", "--initial-branch=fixture", "--template=", "--object-format=sha1")
    previous = set()
    commits = []
    for side in ("base", "head"):
        snapshot = spec[side]
        for name in previous - snapshot.keys():
            (repo / name).unlink()
        for name, content in snapshot.items():
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode("utf-8"))
        fixture_git(repo, "add", "-A")
        fixture_git(repo, "commit", "-qm", side)
        commits.append(fixture_git(repo, "rev-parse", "HEAD").decode().strip())
        previous = set(snapshot)
    return commits
