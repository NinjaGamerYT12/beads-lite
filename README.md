<p align="center">
  <img src="demo.gif" alt="statepack demo" width="720">
</p>

<h1 align="center">statepack</h1>
<p align="center">
  <b>Local Git-backed AI coding memory layer &amp; context token minifier</b><br>
  Eliminate context drift. Reduce token waste. Ship faster.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10+-blue.svg">
  <img src="https://img.shields.io/badge/license-MIT-green.svg">
  <img src="https://img.shields.io/badge/dependencies-zero-success.svg">
  <img src="https://img.shields.io/badge/platform-macOS%20%7C%20Linux%20%7C%20Windows-lightgrey.svg">
</p>

---

## Why statepack?

Every time you switch branches, juggle features, or dump a codebase into an AI chat, you waste **thousands of tokens** on redundant code, boilerplate comments, and lost session history. Statepack fixes this by treating your Git repository as a **persistent semantic cache** — stripping noise, remembering context, and keeping your AI focused on what matters.

| Problem | Solution |
|---------|----------|
| 🧠 **Context drift** across sessions | Branch-aware state persistence with task/bug tracking |
| 💸 **Token waste** on comments, whitespace, formatting | Smart minifier strips 40-70% of non-essential tokens |
| 🔑 **Secret leakage** in AI prompts | Security shield auto-redacts credentials in transit |
| 📦 **Manual context assembly** | One-command pack/feed to clipboard |
| 🌐 **Cloud dependency anxiety** | Zero external deps — pure stdlib Python |

---

## Quick Start

```bash
pip install .

cd your-git-project
statepack init                    # Initialize data store
statepack status                  # See branch, tasks, file changes
statepack save --task "Fix auth"  # Record a task for this branch
statepack pack                    # Build optimized context
statepack feed                    # Build + copy to clipboard
```

---

## Features

### 🧩 Git-Native State Tracking
Maps active sessions, tasks, and file sets directly to Git branches and commits. Switch branches, switch context — statepack remembers what you were working on.

```bash
statepack save --task "Implement JWT middleware" --bugs "Empty auth header crash"
statepack save --task "Add refresh token rotation"
statepack status
# → Branch: feature/auth
# → Tasks:  Implement JWT middleware, Add refresh token rotation
# → Bugs:   Empty auth header crash
```

### ✂️ Token-Optimizing Minifier
Strips comments, docstrings, and excessive whitespace across multiple languages without breaking code logic. Smaller context = cheaper/faster AI calls = happier developer.

| Language | Extensions | What's stripped |
|----------|-----------|-----------------|
| Python | `.py` | `#` comments, `"""..."""` (non-top-level), blank lines |
| JavaScript / TypeScript | `.js .jsx .ts .tsx` | `//` and `/* */` comments |
| Go | `.go` | `//` and `/* */` comments |
| Rust | `.rs` | `//` and `/* */` comments |
| HTML | `.html` | `<!-- -->` comments |
| CSS | `.css` | `/* */` comments |

Files larger than 2 MB are automatically skipped to protect memory.

### 🛡️ Security Shield
Every line is scanned before it reaches the output. Hardcoded credentials, API keys, private keys, and secrets are **automatically redacted** — the variable name stays (so AI can write valid code) but the value is replaced:

```python
# Before                           # After
API_KEY = "sk-live-abc123"         API_KEY = "[REDACTED_BY_STATEPACK_SECURITY_SHIELD]"
JWT_SECRET = "super-secret-123"    JWT_SECRET = "[REDACTED_BY_STATEPACK_SECURITY_SHIELD]"
-----BEGIN RSA PRIVATE KEY-----    [REDACTED_BY_STATEPACK_SECURITY_SHIELD]
PASSWORD = "hunter2"               PASSWORD = "[REDACTED_BY_STATEPACK_SECURITY_SHIELD]"
```

### 🔍 Semantic Query Matching
Pass a prompt to `pack` and statepack ranks files by relevance — matching file names, directory paths, and import content against your query:

```bash
statepack pack "fix auth routing"
# → Prioritizes auth.py, routes/, middleware/ files
```

### 📋 Clipboard Integration
`feed` works like `pack` but pipes directly to your system clipboard — macOS `pbcopy`, Linux `xclip`/`xsel`, Windows `clip`. Falls back to stdout if no clipboard tool is available.

---

## Commands Reference

| Command | Description |
|---------|-------------|
| `statepack init` | Initializes `.statepack/` data store and appends it to `.gitignore` |
| `statepack status` | Shows active Git branch, commit hash, tracked tasks, bugs, and modified files with estimated token count |
| `statepack save --task "..." --bugs "..."` | Records a task and/or bug description for the current Git branch |
| `statepack pack [query]` | Builds a minified, security-scanned Markdown context package; optional query for semantic file ranking |
| `statepack feed [query]` | Same as `pack` but copies output to system clipboard |

### Output Format

```
# STATEPACK CONTEXT PACKAGE
Generated: 2026-06-15T16:40:00+00:00 | Branch: feature/auth | Commit: a1b2c3d

## ACTIVE REPOSITORY METADATA
- Tracked Tasks:
  - Implement JWT middleware
- Unresolved Bugs:
  - Empty auth header crash

## REPOSITORY TREE SNAPSHOT
.
├── auth.py
├── server.js
└── utils.py

## SOURCE FILE MANIFEST
### File: auth.py
```python
import jwt
def authenticate(token):
    secret = os.getenv('JWT_SECRET')
    return jwt.decode(token, secret, algorithms=['HS256'])
```
```

---

## Architecture

```
                 ┌─────────────┐
                 │    CLI      │  argparse + ANSI UI
                 └──────┬──────┘
          ┌─────────────┼──────────────┐
          ▼             ▼              ▼
   ┌──────────┐  ┌──────────┐  ┌──────────────┐
   │   Git    │  │  State   │  │  Minifier    │
   │ Manager  │  │ Manager  │  │  Engine      │
   └──────────┘  └──────────┘  └──────┬───────┘
          ┌─────────────┼──────────────┤
          ▼             ▼              ▼
   ┌──────────┐  ┌──────────┐  ┌──────────────┐
   │ Security │  │ Context  │  │  Output      │
   │ Shield   │  │ Packer   │  │  (stdout/clip)│
   └──────────┘  └──────────┘  └──────────────┘
```

Every component uses **zero external dependencies** — only Python standard library modules (`os`, `sys`, `json`, `subprocess`, `argparse`, `re`, `datetime`, `tempfile`).

---

## Edge Case Handling

- **No Git repo**: Falls back to plain directory scanning with a yellow warning
- **Files >2 MB**: Skipped with a header-only placeholder to protect memory
- **No clipboard tool**: Gracefully falls back to stdout printing
- **Encoding issues**: Uses `errors='ignore'` to survive binary/legacy files
- **Detached HEAD / empty repo**: Handles gracefully without crashing

---

## Installation

```bash
# From source
git clone <repo>
cd statepack
pip install .

# Verify
statepack --version
```

---

## Development

```bash
# Run tests
python3 -m unittest discover tests/ -v

# Install in editable mode
pip install -e .
```

---

## License

MIT — use it, ship it, build on it.
