"""Secret redaction: runs on every field before anything touches the database.

Error output often contains tokens (git remote URLs with credentials, curl
commands with Authorization headers, .env dumps). We never want those stored.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

PLACEHOLDER = "[REDACTED]"


@dataclass(frozen=True)
class _Rule:
    name: str
    pattern: re.Pattern[str]
    # Replacement template; may reference groups (e.g. r"\1[REDACTED]").
    repl: str


def _r(name: str, pattern: str, repl: str = PLACEHOLDER, flags: int = 0) -> _Rule:
    return _Rule(name, re.compile(pattern, flags), repl)


# Order matters: most specific first, generic fallbacks last.
_RULES: list[_Rule] = [
    _r(
        "private_key",
        r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)",
        "[REDACTED_PRIVATE_KEY]",
        re.DOTALL,
    ),
    _r("github_token", r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    _r("gitlab_token", r"\bgl(?:pat|dt|rt|ptt|cbt|oas)-[A-Za-z0-9_\-]{16,}"),
    _r("openai_anthropic_key", r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{16,}"),
    _r("aws_access_key", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    _r("slack_token", r"\bxox[abposr]-[A-Za-z0-9\-]{10,}"),
    _r("google_api_key", r"\bAIza[0-9A-Za-z_\-]{35}"),
    _r("stripe_key", r"\b[rs]k_(?:live|test)_[A-Za-z0-9]{16,}"),
    _r("npm_token", r"\bnpm_[A-Za-z0-9]{30,}"),
    _r("jwt", r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}"),
    # https://user:token@host -> https://[REDACTED]@host
    _r("url_credentials", r"(?i)\b([a-z][a-z0-9+.\-]*://)[^/\s:@]+:[^/\s@]+@", r"\1" + PLACEHOLDER + "@"),
    # Authorization: Bearer xxx / Basic xxx / token xxx
    _r(
        "authorization_header",
        r"(?i)(\b(?:proxy-)?authorization\b[\"']?\s*[:=]\s*[\"']?(?:bearer|basic|token|digest)?\s*)[^\s\"',;]+",
        r"\1" + PLACEHOLDER,
    ),
    # password=..., api_key: ..., "secret": "..."
    _r(
        "key_value_secret",
        r"(?i)(\b[a-z0-9_\-]*(?:password|passwd|pwd|secret|token|api[_\-]?key|access[_\-]?key|private[_\-]?key|client[_\-]?secret)[\"']?\s*[:=]\s*[\"']?)(?!\[REDACTED)[^\s\"',;&]+",
        r"\1" + PLACEHOLDER,
    ),
]

# Generic high-entropy strings (long hex / base64). Checked by a function so
# we can skip things that look like paths or ordinary words.
_LONG_HEX = re.compile(r"\b[0-9a-fA-F]{48,}\b")
_LONG_B64 = re.compile(r"(?<![A-Za-z0-9+/_\-])[A-Za-z0-9+/_\-]{40,}={0,2}")


def _looks_like_secret(s: str) -> bool:
    if s.count("/") > 1 or s.count("-") > 4 or s.count("_") > 4:
        return False  # paths, slugs, snake_case identifiers
    has_upper = any(c.isupper() for c in s)
    has_lower = any(c.islower() for c in s)
    has_digit = any(c.isdigit() for c in s)
    return has_upper and has_lower and has_digit


def redact_with_count(text: str | None) -> tuple[str, int]:
    """Return (redacted_text, number_of_secrets_removed)."""
    if not text:
        return text or "", 0
    count = 0
    for rule in _RULES:
        text, n = rule.pattern.subn(rule.repl, text)
        count += n

    text, n = _LONG_HEX.subn(PLACEHOLDER, text)
    count += n

    def _b64(m: re.Match[str]) -> str:
        nonlocal count
        if PLACEHOLDER in m.group(0) or not _looks_like_secret(m.group(0)):
            return m.group(0)
        count += 1
        return PLACEHOLDER

    text = _LONG_B64.sub(_b64, text)
    return text, count


def redact(text: str | None) -> str:
    return redact_with_count(text)[0]
