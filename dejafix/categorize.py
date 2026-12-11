"""Keyword-based error categorisation (cheap, deterministic, no model needed)."""

from __future__ import annotations

import re

CATEGORIES = ("git", "auth", "network", "build", "dependency", "config", "runtime", "other")

# First matching rule wins, so order from most to least specific.
_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("git", re.compile(
        r"\bgit\b|publickey|remote:|\bpush\b|\bpull\b|\bfetch\b|rebase|merge conflict|protected branch|"
        r"non-fast-forward|detached head|\borigin/|remote origin|\.git\b|gitlab|github|ssh-agent|host key", re.I)),
    ("dependency", re.compile(
        r"\bpip\b|\bnpm\b|\byarn\b|\bpnpm\b|eresolve|peer dep|no module named|modulenotfounderror|"
        r"cannot find module|could not resolve|resolutionimpossible|version conflict|requirement|"
        r"wheel|node_modules|package\.json|poetry|conflicting dependencies", re.I)),
    ("auth", re.compile(
        r"\b401\b|\b403\b|unauthori[sz]ed|forbidden|permission denied|access denied|invalid token|"
        r"expired token|credentials|authentication|login failed|oauth", re.I)),
    ("network", re.compile(
        r"\bcors\b|access-control-allow|econnrefused|econnreset|etimedout|timed? ?out|\bdns\b|"
        r"getaddrinfo|address already in use|eaddrinuse|port is already allocated|ssl|certificate|"
        r"connection refused|network|proxy|\b50[234]\b", re.I)),
    ("build", re.compile(
        r"\bbuild\b|compile|compilation|webpack|\bvite\b|\btsc\b|typescript|syntaxerror|dockerfile|"
        r"docker build|linker|cmake|gradle|maven", re.I)),
    ("config", re.compile(
        r"environment variable|\benv\b|\.env\b|not set|missing (?:config|setting|key)|config|"
        r"settings|keyerror: '[a-z_]*(?:url|key|secret|host|port)", re.I)),
    ("runtime", re.compile(
        r"traceback|exception|typeerror|valueerror|attributeerror|referenceerror|null|undefined|"
        r"segmentation fault|panic|stack overflow|out of memory", re.I)),
]


def categorize(text: str) -> str:
    for category, pattern in _RULES:
        if pattern.search(text):
            return category
    return "other"
