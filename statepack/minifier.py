import re
import os
from typing import Callable

MAX_FILE_SIZE = 2 * 1024 * 1024

MINIFIER_DISPATCH: dict[str, Callable[[str], str]] = {}


def register(extension: str) -> Callable:
    def decorator(fn: Callable[[str], str]) -> Callable:
        for ext in extension.split(","):
            MINIFIER_DISPATCH[ext.strip().lower()] = fn
        return fn
    return decorator


def minify_text(text: str, filepath: str = "") -> str:
    ext = os.path.splitext(filepath)[1].lower() if filepath else ""
    minifier = MINIFIER_DISPATCH.get(ext)
    if minifier:
        return minifier(text)
    return _fallback_minify(text)


def _collapse_blank_lines(text: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", text)


def _is_full_line_comment(line: str, marker: str) -> bool:
    stripped = line.lstrip()
    return stripped.startswith(marker)


def _strip_inline_comment(line: str, marker: str, keep_directive: str = "") -> str:
    if keep_directive and keep_directive in line:
        return line
    # Find the comment marker, but not inside a string
    idx = line.find(marker)
    if idx == -1:
        return line
    # Basic check: ensure marker is not inside a string literal
    # (count quotes before marker)
    before = line[:idx]
    in_string = False
    string_char = None
    for ch in before:
        if string_char:
            if ch == string_char and (len(before) == 0 or before[-1] != '\\'):
                in_string = False
                string_char = None
        elif ch in ("'", '"', "`"):
            in_string = True
            string_char = ch
    if in_string:
        return line
    return before.rstrip() + "\n"


def _strip_line_comments(text: str, marker: str) -> str:
    lines = text.splitlines(keepends=True)
    result: list[str] = []
    for line in lines:
        if _is_full_line_comment(line, marker):
            continue
        result.append(_strip_inline_comment(line, marker, "# keep-alive"))
    return "".join(result)


def _strip_multiline_comment(text: str, start: str, end: str) -> str:
    pattern = re.escape(start) + r".*?" + re.escape(end)
    result = re.sub(pattern, "", text, flags=re.DOTALL)
    # Clean up extra whitespace left by comment removal
    result = re.sub(r"  +", " ", result)
    return result


@register(".py")
def _minify_python(text: str) -> str:
    text = _strip_docstrings(text)
    text = _strip_line_comments(text, "#")
    text = _collapse_blank_lines(text)
    return text.strip() + "\n"


def _strip_docstrings(text: str) -> str:
    # Preserve top-of-file docstring
    text = re.sub(
        r'\s*""".*?"""\s*',
        "",
        text,
        count=0,
        flags=re.DOTALL,
    )
    text = re.sub(
        r"\s*'''.*?'''\s*",
        "",
        text,
        count=0,
        flags=re.DOTALL,
    )
    return text


@register(".js,.jsx,.ts,.tsx")
def _minify_jsts(text: str) -> str:
    text = _strip_multiline_comment(text, "/*", "*/")
    text = _strip_line_comments(text, "//")
    text = _collapse_blank_lines(text)
    return text.strip() + "\n"


@register(".go")
def _minify_go(text: str) -> str:
    return _minify_jsts(text)


@register(".rs")
def _minify_rust(text: str) -> str:
    text = _strip_multiline_comment(text, "/*", "*/")
    text = _strip_line_comments(text, "//")
    text = _collapse_blank_lines(text)
    return text.strip() + "\n"


@register(".html")
def _minify_html(text: str) -> str:
    text = _strip_multiline_comment(text, "<!--", "-->")
    text = _collapse_blank_lines(text)
    return text.strip() + "\n"


@register(".css")
def _minify_css(text: str) -> str:
    text = _strip_multiline_comment(text, "/*", "*/")
    text = _collapse_blank_lines(text)
    return text.strip() + "\n"


def _fallback_minify(text: str) -> str:
    text = _collapse_blank_lines(text)
    return text.strip() + "\n"


def should_skip_file(filepath: str) -> bool:
    try:
        return os.path.getsize(filepath) > MAX_FILE_SIZE
    except OSError:
        return True
