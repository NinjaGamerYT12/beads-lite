import subprocess
import os
import sys


def _run_git(*args: str) -> str:
    try:
        result = subprocess.run(
            ["git", *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        if result.returncode != 0:
            return ""
        return result.stdout.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return ""


def get_current_branch() -> str:
    branch = _run_git("branch", "--show-current")
    return branch or ""


def get_short_commit() -> str:
    sha = _run_git("rev-parse", "--short", "HEAD")
    return sha or ""


def get_changed_files() -> list[dict]:
    output = _run_git("status", "--porcelain")
    if not output:
        return []
    files: list[dict] = []
    for line in output.splitlines():
        if len(line) < 4:
            continue
        xy = line[:2]
        path = line[3:].strip()
        if xy == "??":
            status = "untracked"
        elif xy.strip() in ("M", "A", "D", "R", "C"):
            status = "staged"
        else:
            status = "modified"
        files.append({"path": path, "status": status})
    return files


def is_git_repo(path: str | None = None) -> bool:
    target = path or os.getcwd()
    try:
        result = subprocess.run(
            ["git", "-C", target, "rev-parse", "--git-dir"],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
        return result.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def get_toplevel() -> str:
    return _run_git("rev-parse", "--show-toplevel")
