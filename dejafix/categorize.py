"""Keyword-based error categorisation (cheap, deterministic, no model needed)."""

from __future__ import annotations

import re

CATEGORIES = ("git", "auth", "network", "build", "dependency", "config", "runtime", "other")

# First matching rule wins, so order from most to least specific.
_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("git", re.compile(
        r"\bgit\b|publickey|^remote:|\bgit (?:push|pull|fetch|clone)|\[(?:remote )?rejected\]|failed to push|"
        r"rebase|merge conflict|unrelated histories|protected branch|non-fast-forward|detached head|"
        r"\borigin/|remote origin|\.git\b|gitlab|github|ssh-agent|host key", re.I | re.M)),
    ("network", re.compile(
        r"\bcors\b|access-control-allow|econnrefused|econnreset|etimedout|timed? ?out|\bdns\b|"
        r"getaddrinfo|address already in use|eaddrinuse|port is already allocated|\bssl\b|certificate|"
        r"connection refused|proxy|\b50[234]\b", re.I)),
    ("build", re.compile(
        r"\bbuild\b|failed to solve|compile|compilation|webpack|\bvite\b|rollup|\btsc\b|typescript|"
        r"syntaxerror|dockerfile|linker|cmake|gradle|maven", re.I)),
    ("dependency", re.compile(
        r"\bpip\b|\bnpm\b|\byarn\b|\bpnpm\b|eresolve|peer dep|no module named|modulenotfounderror|"
        r"cannot find module|could not resolve|resolutionimpossible|version conflict|"
        r"conflicting dependencies|node_modules|package\.json|poetry", re.I)),
    ("auth", re.compile(
        r"\b401\b|\b403\b|unauthori[sz]ed|forbidden|permission denied|access denied|invalid token|"
        r"expired token|credentials|authentication|login failed|oauth", re.I)),
    ("config", re.compile(
        r"environment variable|\benv\b|\.env\b|not set|missing (?:config|setting|key)|config|settings|"
        r"keyerror: '[a-z_]*(?:url|key|secret|host|port|token)'|not recognized as an internal or external|"
        r"command not found|running scripts is disabled|execution polic|\bpath\b", re.I)),
    ("runtime", re.compile(
        r"traceback|exception|typeerror|valueerror|attributeerror|referenceerror|null|undefined|"
        r"segmentation fault|panic|stack overflow|out of memory", re.I)),
]


def _match(text: str) -> str:
    for category, pattern in _RULES:
        if pattern.search(text):
            return category
    return "other"


def categorize(error: str, cause: str = "") -> str:
    """Categorise by the error text; only consult the cause if the error alone is ambiguous."""
    cat = _match(error)
    return cat if cat != "other" or not cause else _match(cause)
