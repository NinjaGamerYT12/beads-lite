import os
import re
from datetime import datetime, timezone
from typing import List

from . import git_manager, state_manager, minifier, security_shield

BLACKLISTED_FILES: set = {
    ".env", ".env.local", ".env.production", ".env.development",
    "*.key", "*.pem", "*.p12", "*.pfx", "*.jks",
    "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519",
    ".statepack",
}

DEFAULT_SOURCE_EXTS: set = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs",
    ".html", ".css", ".json", ".yaml", ".yml", ".toml",
    ".md", ".sh", ".bash", ".zsh", ".fish",
    ".c", ".cpp", ".h", ".hpp", ".java", ".rb", ".php",
    ".swift", ".kt", ".kts", ".scala",
}


def _is_blacklisted(filepath: str) -> bool:
    name = os.path.basename(filepath)
    for pat in BLACKLISTED_FILES:
        if pat.startswith("*"):
            if name.endswith(pat[1:]):
                return True
        elif name == pat:
            return True
    parts = filepath.replace(os.sep, "/").split("/")
    if ".statepack" in parts:
        return True
    return False


def _walk_project_files(root: str) -> List[str]:
    files: list[str] = []
    try:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and d != "__pycache__" and d != "node_modules"]
            for fn in filenames:
                full = os.path.join(dirpath, fn)
                if _is_blacklisted(full):
                    continue
                ext = os.path.splitext(fn)[1].lower()
                if ext in DEFAULT_SOURCE_EXTS:
                    files.append(full)
    except OSError:
        pass
    return files


def _semantic_rank(files: List[str], query_words: List[str]) -> List[str]:
    scored: list[tuple[int, str]] = []
    for fp in files:
        score = 0
        rel = fp.lower()
        for w in query_words:
            if w in rel:
                score += 10
        try:
            with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                head = f.read(4096).lower()
            for w in query_words:
                if w in head:
                    score += 3
        except OSError:
            pass
        scored.append((score, fp))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [fp for _, fp in scored]


def _get_language_tag(filepath: str) -> str:
    ext = os.path.splitext(filepath)[1].lower()
    lang_map = {
        ".py": "python",
        ".js": "javascript",
        ".jsx": "javascript",
        ".ts": "typescript",
        ".tsx": "typescript",
        ".go": "go",
        ".rs": "rust",
        ".html": "html",
        ".css": "css",
        ".json": "json",
        ".yaml": "yaml",
        ".yml": "yaml",
        ".toml": "toml",
        ".md": "markdown",
        ".sh": "bash",
        ".bash": "bash",
        ".zsh": "bash",
        ".fish": "fish",
        ".c": "c",
        ".cpp": "cpp",
        ".h": "c",
        ".hpp": "cpp",
        ".java": "java",
        ".rb": "ruby",
        ".php": "php",
        ".swift": "swift",
        ".kt": "kotlin",
        ".kts": "kotlin",
        ".scala": "scala",
    }
    return lang_map.get(ext, "")


def _build_tree_snapshot(root: str, files: List[str]) -> str:
    tree = ".\n"
    rel_files = [os.path.relpath(f, root) for f in files]
    rel_files.sort()
    for rf in rel_files:
        parts = rf.replace(os.sep, "/").split("/")
        indent = "  " * (len(parts) - 1)
        tree += f"{indent}├── {parts[-1]}\n"
    return tree


def build_package(state_dir: str, query: str = "") -> str:
    if git_manager.is_git_repo():
        branch = git_manager.get_current_branch()
        commit = git_manager.get_short_commit()
        changed = git_manager.get_changed_files()
        root = git_manager.get_toplevel() or os.getcwd()
    else:
        branch = ""
        commit = ""
        changed = []
        root = os.getcwd()

    sessions = state_manager.load_sessions(state_dir)
    br_state = sessions.get("branches", {}).get(branch, {}) if branch else {}

    files = _walk_project_files(root)

    if changed:
        changed_paths = {c["path"] for c in changed}
        # promote changed files to front
        changed_files = [f for f in files if os.path.relpath(f, root) in changed_paths]
        remaining = [f for f in files if f not in changed_files]
        files = changed_files + remaining

    if query:
        words = [w.lower() for w in re.findall(r"[a-zA-Z]\w{2,}", query)]
        if words:
            files = _semantic_rank(files, words)

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")

    package = f"# STATEPACK CONTEXT PACKAGE\n"
    package += f"Generated: {now} | Branch: {branch or '(no branch)'} | Commit: {commit or '(no commits)'}\n\n"

    tasks = br_state.get("tasks", [])
    bugs = br_state.get("bugs", [])
    package += "## ACTIVE REPOSITORY METADATA\n"
    package += "- Tracked Tasks:\n"
    if tasks:
        for t in tasks:
            package += f"  - {t}\n"
    else:
        package += "  _(none)_\n"
    package += "- Unresolved Bugs:\n"
    if bugs:
        for b in bugs:
            package += f"  - {b}\n"
    else:
        package += "  _(none)_\n"

    package += "\n## REPOSITORY TREE SNAPSHOT\n"
    package += "\n```\n"
    package += _build_tree_snapshot(root, files)
    package += "```\n\n"
    package += "## SOURCE FILE MANIFEST\n"

    for fp in files:
        rel = os.path.relpath(fp, root)
        if minifier.should_skip_file(fp):
            size_kb = os.path.getsize(fp) // 1024
            package += f"### File: {rel}\n"
            lang = _get_language_tag(fp)
            package += f"```{lang}\n"
            package += f"[FILE SKIPPED BY STATEPACK - Size ({size_kb} KB) exceeds 2 MB limit. Header/functions preserved.]\n"
            package += "```\n\n"
            continue

        try:
            with open(fp, "r", encoding="utf-8", errors="ignore") as fh:
                content = fh.read()
        except OSError:
            continue

        content = minifier.minify_text(content, fp)
        content = security_shield.scan_block(content)

        if not content.strip():
            continue

        lang = _get_language_tag(fp)
        package += f"### File: {rel}\n"
        package += f"```{lang}\n"
        package += content
        if not content.endswith("\n"):
            package += "\n"
        package += "```\n\n"

    return package
