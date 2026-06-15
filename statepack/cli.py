import argparse
import os
import shutil
import subprocess
import sys
import textwrap
import pathlib

from . import __version__, git_manager, state_manager, context_packer

STATE_DIR_NAME = ".statepack"


def _ansi(color: str, text: str, bold: bool = False) -> str:
    codes = {
        "red": "31",
        "green": "32",
        "yellow": "33",
        "cyan": "36",
        "gray": "90",
    }
    parts = ["\033[" + codes.get(color, "0")]
    if bold:
        parts[0] += ";1"
    parts[0] += "m"
    parts.append(text)
    parts.append("\033[0m")
    return "".join(parts)


def _get_state_dir() -> str:
    if git_manager.is_git_repo():
        root = git_manager.get_toplevel()
        if root:
            return os.path.join(root, STATE_DIR_NAME)
    return os.path.join(os.getcwd(), STATE_DIR_NAME)


def _ensure_state_dir(state_dir: str) -> None:
    os.makedirs(state_dir, exist_ok=True)
    config_path = os.path.join(state_dir, "config.json")
    sessions_path = os.path.join(state_dir, "sessions.json")
    gitignore_path = os.path.join(state_dir, ".gitignore")

    if not os.path.exists(config_path):
        import json
        from datetime import datetime, timezone
        cfg = {
            "version": __version__,
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "max_file_size_bytes": 2097152,
            "keep_directive": "# keep-alive",
        }
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)

    if not os.path.exists(sessions_path):
        state_manager.save_sessions(state_dir, {
            "active_branch": "",
            "branches": {},
        })

    if not os.path.exists(gitignore_path):
        with open(gitignore_path, "w", encoding="utf-8") as f:
            f.write("*\n")


def _append_to_root_gitignore(state_dir: str) -> None:
    parent = os.path.dirname(state_dir)
    gitignore_path = os.path.join(parent, ".gitignore")
    entry = f"\n# statepack local data store\n{STATE_DIR_NAME}/\n"
    if os.path.exists(gitignore_path):
        with open(gitignore_path, "r", encoding="utf-8") as f:
            existing = f.read()
        if STATE_DIR_NAME not in existing:
            with open(gitignore_path, "a", encoding="utf-8") as f:
                f.write(entry)
    else:
        with open(gitignore_path, "w", encoding="utf-8") as f:
            f.write(entry)


def cmd_init(args: argparse.Namespace) -> None:
    state_dir = _get_state_dir()
    _ensure_state_dir(state_dir)
    _append_to_root_gitignore(state_dir)
    print(_ansi("green", f"✓ Initialized statepack in {state_dir}", bold=True))


def cmd_status(args: argparse.Namespace) -> None:
    state_dir = _get_state_dir()
    sessions = state_manager.load_sessions(state_dir)

    if git_manager.is_git_repo():
        branch = git_manager.get_current_branch() or "(detached HEAD)"
        commit = git_manager.get_short_commit() or "(no commits)"
        changed = git_manager.get_changed_files()
    else:
        branch = "(not a git repository)"
        commit = ""
        changed = []

    print(_ansi("cyan", "STATEPACK STATUS", bold=True))
    print(f"  Branch: {_ansi('cyan', branch)}")
    if commit:
        print(f"  Commit: {_ansi('gray', commit)}")

    br_state = sessions.get("branches", {}).get(git_manager.get_current_branch(), {})
    tasks = br_state.get("tasks", [])
    bugs = br_state.get("bugs", [])

    print(f"\n  {_ansi('yellow', 'Tracked Tasks:')}")
    if tasks:
        for t in tasks:
            print(f"    • {t}")
    else:
        print(f"    {_ansi('gray', '(none)')}")

    print(f"  {_ansi('yellow', 'Bugs:')}")
    if bugs:
        for b in bugs:
            print(f"    • {b}")
    else:
        print(f"    {_ansi('gray', '(none)')}")

    if changed:
        total_size = 0
        root = git_manager.get_toplevel() or os.getcwd()
        for c in changed:
            fp = os.path.join(root, c["path"])
            if os.path.isfile(fp):
                total_size += os.path.getsize(fp)
        est_tokens = total_size // 4
        print(f"\n  {_ansi('yellow', 'Modified Files:')} {len(changed)} ({est_tokens} estimated tokens)")
        for c in changed:
            status_char = {"M": "M", "A": "A", "D": "D", "untracked": "?", "modified": "M", "staged": "A"}.get(c["status"], " ")
            print(f"    [{status_char}] {c['path']}")
    else:
        print(f"\n  {_ansi('gray', 'No modified or untracked files.')}")


def cmd_save(args: argparse.Namespace) -> None:
    state_dir = _get_state_dir()
    if not git_manager.is_git_repo():
        print(_ansi("red", "✗ Error: Not a git repository. `save` requires an active git repo.", bold=True), file=sys.stderr)
        sys.exit(1)

    branch = git_manager.get_current_branch()
    if not branch:
        print(_ansi("red", "✗ Error: No active branch (detached HEAD). Check out a branch first.", bold=True), file=sys.stderr)
        sys.exit(1)

    commit = git_manager.get_short_commit()
    sessions = state_manager.update_branch_state(
        state_dir, branch, commit,
        task=args.task or "",
        bugs=args.bugs or "",
    )
    print(_ansi("green", f"✓ Saved state for branch '{branch}' @ {commit}", bold=True))


def cmd_pack(args: argparse.Namespace) -> None:
    state_dir = _get_state_dir()
    if not os.path.exists(state_dir):
        print(_ansi("yellow", "⚠ No .statepack directory found. Run 'statepack init' first.", bold=True), file=sys.stderr)

    query = args.query or ""
    package = context_packer.build_package(state_dir, query)
    print(package, end="")


def _copy_to_clipboard(text: str) -> bool:
    platform = sys.platform
    try:
        if platform == "darwin":
            proc = subprocess.Popen(["pbcopy"], stdin=subprocess.PIPE)
            proc.communicate(input=text.encode("utf-8"))
            return proc.returncode == 0
        elif platform.startswith("linux"):
            for tool in ("xclip", "xsel"):
                exe = shutil.which(tool)
                if exe:
                    args = [exe, "-selection", "clipboard"] if tool == "xclip" else [exe, "--clipboard", "--input"]
                    proc = subprocess.Popen(args, stdin=subprocess.PIPE)
                    proc.communicate(input=text.encode("utf-8"))
                    return proc.returncode == 0
            return False
        elif platform == "win32":
            proc = subprocess.Popen(["clip"], stdin=subprocess.PIPE, shell=True)
            proc.communicate(input=text.encode("utf-8"))
            return proc.returncode == 0
        return False
    except (FileNotFoundError, subprocess.SubprocessError):
        return False


def cmd_feed(args: argparse.Namespace) -> None:
    state_dir = _get_state_dir()
    if not os.path.exists(state_dir):
        print(_ansi("yellow", "⚠ No .statepack directory found. Run 'statepack init' first.", bold=True), file=sys.stderr)

    query = args.query or ""
    package = context_packer.build_package(state_dir, query)

    if _copy_to_clipboard(package):
        print(_ansi("green", "✓ Context package copied to clipboard!", bold=True))
        line_count = len(package.splitlines())
        char_count = len(package)
        print(_ansi("gray", f"  ({line_count} lines, {char_count} characters)"))
    else:
        print(_ansi("yellow", "⚠ Clipboard tool unavailable. Writing to stdout:", bold=True), file=sys.stderr)
        print(package, end="")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="statepack",
        description="Local Git-backed AI coding memory layer and context token minifier.",
        epilog="For more information, see the project README.",
    )
    parser.add_argument("--version", action="version", version=f"statepack {__version__}")

    sub = parser.add_subparsers(dest="command")

    p_init = sub.add_parser("init", help="Initialize .statepack data store in the current repository.")
    p_init.set_defaults(func=cmd_init)

    p_status = sub.add_parser("status", help="Show active branch, tasks, bugs, and file changes.")
    p_status.set_defaults(func=cmd_status)

    p_save = sub.add_parser("save", help="Save a session state block for the current branch.")
    p_save.add_argument("--task", type=str, default="", help="Task description to record.")
    p_save.add_argument("--bugs", type=str, default="", help="Bug description to record.")
    p_save.set_defaults(func=cmd_save)

    p_pack = sub.add_parser("pack", help="Build and print an optimized context package.")
    p_pack.add_argument("query", type=str, nargs="?", default="", help="Optional search query to prioritize relevant files.")
    p_pack.set_defaults(func=cmd_pack)

    p_feed = sub.add_parser("feed", help="Build and copy context package to clipboard.")
    p_feed.add_argument("query", type=str, nargs="?", default="", help="Optional search query to prioritize relevant files.")
    p_feed.set_defaults(func=cmd_feed)

    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
