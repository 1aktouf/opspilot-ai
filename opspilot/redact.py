import re

_SECRET = re.compile(
    r"""(?ix)
    (\b[\w-]*(?:password|passwd|secret|token|api[_-]?key)\b["']?\s*(?:[:=]|\bis\b)\s*["']?) [^\s"',;]+
    | (\bbearer\s+) [\w.~+/=-]{8,}
    | (\w+://[^\s:/@]+:) [^\s@]+ (?=@)
    | \b(?:sk-[\w-]{16,} | gh[pousr]_\w{20,} | AKIA[0-9A-Z]{16})\b
    """
)


def redact(text: str) -> str:
    """Blank out common credential shapes. shortcut: pattern-based, use a real secret scanner for real data."""
    return _SECRET.sub(lambda m: f"{m[1] or m[2] or m[3] or ''}[redacted]", text)
