import re
from typing import Tuple

REDACTED = "[REDACTED_BY_STATEPACK_SECURITY_SHIELD]"

SENSITIVE_KEY_PATTERNS: list[re.Pattern] = [
    re.compile(r"(?i)(aws_secret_access_key|jwt_secret|private_key|password|api_key|stripe_secret)"),
    re.compile(r"(?i)(ssh_private_key|secret_key|auth_token|access_token|refresh_token)"),
]

HIGH_ENTROPY_VALUE_PATTERNS: list[re.Pattern] = [
    re.compile(r"-----BEGIN\s+(RSA|EC|DSA|OPENSSH|PGP)\s+PRIVATE\s+KEY-----"),
    re.compile(r"\b[0-9a-fA-F]{32,}\b"),
    re.compile(r"\b(?:[A-Za-z0-9+/]{40,}(?:[=]{0,2})?)\b"),
]

VARIABLE_ASSIGN_PATTERN = re.compile(
    r"^(?P<indent>\s*)(?P<var>[a-zA-Z_][a-zA-Z0-9_]*)\s*(?::\s*[^=]*)?=\s*(?P<quote>[\"']?)(?P<value>.+?)(?P=quote)?\s*$"
)


def scan_line(line: str) -> str:
    lower_line = line.lower()

    # Check for high-entropy / private key headers first (independent of assignment)
    for pat in HIGH_ENTROPY_VALUE_PATTERNS:
        if pat.search(line):
            return REDACTED + "\n"

    matched_key = None
    for pat in SENSITIVE_KEY_PATTERNS:
        m = pat.search(lower_line)
        if m:
            matched_key = m.group(0)
            break

    if not matched_key:
        return line

    m = VARIABLE_ASSIGN_PATTERN.match(line)
    if not m:
        return line

    var_name = m.group("var")
    indent = m.group("indent")
    quote = m.group("quote") or ""
    return f"{indent}{var_name} = {quote}{REDACTED}{quote}"


def scan_block(text: str) -> str:
    lines = text.splitlines(keepends=True)
    result: list[str] = []
    for line in lines:
        result.append(scan_line(line.rstrip("\n")))
        if line.endswith("\n"):
            result.append("\n")
    return "".join(result)


def contains_sensitive_line(line: str) -> Tuple[bool, str]:
    original = line
    safe = scan_line(line)
    return safe != original, safe
