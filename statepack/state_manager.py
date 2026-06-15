import json
import os
import tempfile
from datetime import datetime, timezone


DEFAULT_SESSIONS = {
    "active_branch": "",
    "branches": {},
}


def _atomic_write(path: str, data: dict) -> None:
    tmp = None
    try:
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path) or ".")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except Exception:
        if tmp and os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except Exception:
                pass
        raise


def _read_sessions(path: str) -> dict:
    if not os.path.exists(path):
        return dict(DEFAULT_SESSIONS)
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return dict(DEFAULT_SESSIONS)
        data.setdefault("active_branch", "")
        data.setdefault("branches", {})
        return data
    except (json.JSONDecodeError, OSError):
        return dict(DEFAULT_SESSIONS)


def load_sessions(state_dir: str) -> dict:
    path = os.path.join(state_dir, "sessions.json")
    return _read_sessions(path)


def save_sessions(state_dir: str, sessions: dict) -> None:
    path = os.path.join(state_dir, "sessions.json")
    _atomic_write(path, sessions)


def update_branch_state(
    state_dir: str, branch: str, commit: str, task: str = "", bugs: str = ""
) -> dict:
    sessions = load_sessions(state_dir)
    sessions["active_branch"] = branch
    br_data = sessions["branches"].setdefault(branch, {"tasks": [], "bugs": [], "last_commit": "", "last_updated": ""})
    if task:
        br_data["tasks"] = _append_unique(br_data.get("tasks", []), task)
    if bugs:
        br_data["bugs"] = _append_unique(br_data.get("bugs", []), bugs)
    br_data["last_commit"] = commit
    br_data["last_updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    save_sessions(state_dir, sessions)
    return sessions


def _append_unique(lst: list, item: str) -> list:
    if item not in lst:
        lst.append(item)
    return lst


def get_branch_state(state_dir: str, branch: str) -> dict:
    sessions = load_sessions(state_dir)
    return sessions.get("branches", {}).get(branch, {"tasks": [], "bugs": [], "last_commit": "", "last_updated": ""})
