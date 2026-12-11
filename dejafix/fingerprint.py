"""Error fingerprinting: the same error from two machines/projects gets the same hash.

We normalise away everything that changes between occurrences (paths, line
numbers, hashes, ids, timestamps, ports, usernames, repo names) and hash what is
left. Two errors with the same fingerprint are treated as one recurring error.
"""

from __future__ import annotations

import hashlib
import re

_SUBS: list[tuple[re.Pattern[str], str]] = [
    # ANSI colour codes
    (re.compile(r"\x1b\[[0-9;]*[a-zA-Z]"), ""),
    # URLs: keep scheme + host, drop path/query (repo names differ per project)
    (re.compile(r"\b([a-z][a-z0-9+.\-]*://)(?:[^/\s@]+@)?([^/\s:]+)(?::\d+)?[^\s'\"]*"), r"\1\2/<path>"),
    # scp-style git remotes: git@gitlab.com:owner/repo.git
    (re.compile(r"\b[\w.\-]+@([\w.\-]+\.[a-z]{2,}):[\w.\-/~]+"), r"<user>@\1:<repo>"),
    # host:owner/repo without a user (e.g. "To gitlab.com:acme/chat-bot.git")
    (re.compile(r"\b((?:[\w\-]+\.)+[a-z]{2,}):[\w.\-~]+/[\w.\-/]+"), r"\1:<repo>"),
    # Plain user@host
    (re.compile(r"\b[\w.\-]+@([\w\-]+(?:\.[\w\-]+)+)"), r"<user>@\1"),
    # UUIDs
    (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"), "<uuid>"),
    # ISO timestamps / dates / clock times
    (re.compile(r"\b\d{4}-\d{2}-\d{2}[t ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:z|[+\-]\d{2}:?\d{2})?"), "<ts>"),
    (re.compile(r"\b\d{4}[-/]\d{2}[-/]\d{2}\b"), "<date>"),
    (re.compile(r"\b\d{1,2}:\d{2}:\d{2}(?:\.\d+)?\b"), "<time>"),
    # Windows paths (C:\Users\me\proj\file.py) and home-relative paths
    (re.compile(r"\b[a-z]:[\\/][^\s'\"<>|:]*"), "<path>"),
    (re.compile(r"~[\\/][^\s'\"<>|:]*"), "<path>"),
    # Unix absolute paths (at least two segments)
    (re.compile(r"(?<![\w.<])/(?:[\w.\-@+]+/)+[\w.\-@+]*"), "<path>"),
    # Hex hashes (git SHAs, container ids)
    (re.compile(r"\b[0-9a-f]{7,64}\b"), "<hash>"),
    # IP addresses and host:port
    (re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"), "<ip>"),
    (re.compile(r":\d{2,5}\b"), ":<port>"),
    # line/col references
    (re.compile(r"\bline \d+"), "line <n>"),
    # Any remaining number (versions, pids, counts)
    (re.compile(r"\d+"), "<n>"),
    # Collapse whitespace
    (re.compile(r"\s+"), " "),
]


def normalize_error(text: str) -> str:
    """Lowercase the error and strip the parts that vary between occurrences."""
    out = text.lower()
    for pattern, repl in _SUBS:
        out = pattern.sub(repl, out)
    return out.strip(" .")


def fingerprint(text: str) -> str:
    """Stable 16-hex-char fingerprint of an error message."""
    return hashlib.sha256(normalize_error(text).encode("utf-8")).hexdigest()[:16]


_TOKEN = re.compile(r"[a-z_][a-z0-9_\-]{2,}|<[a-z]+>")

# Thresholds measured on the demo corpus: true repeats score >= 0.95 overlap / >= 0.5
# Jaccard; the closest *different* pair (two tracebacks for different missing modules)
# scores 0.77 overlap. See tests/test_fingerprint.py.
NEAR_OVERLAP = 0.95
NEAR_JACCARD = 0.5
STRONG_JACCARD = 0.85  # same length, one or two identifiers differ (e.g. container names)
MIN_TOKENS = 4


def error_tokens(text: str) -> set[str]:
    return set(_TOKEN.findall(normalize_error(text)))


def is_same_error(a: str, b: str) -> bool:
    """Fuzzy repeat detection for when exact fingerprints differ.

    Catches the same error with an extra/missing trailing line, or a different
    container/package name. Uses the overlap coefficient (handles one message
    being a shorter excerpt of the other) guarded by Jaccard (stops short generic
    messages from matching everything).
    """
    ta, tb = error_tokens(a), error_tokens(b)
    if min(len(ta), len(tb)) < MIN_TOKENS:
        return False
    inter = len(ta & tb)
    overlap = inter / min(len(ta), len(tb))
    jaccard = inter / len(ta | tb)
    return (overlap >= NEAR_OVERLAP and jaccard >= NEAR_JACCARD) or jaccard >= STRONG_JACCARD


QUERY_MIN_TOKENS = 5


def query_matches_error(query: str, error: str) -> bool:
    """Search-only check: a pasted excerpt (e.g. just the first line) of a stored error.

    Looser than is_same_error (no Jaccard guard, since excerpts are shorter by design),
    so it is never used for dedupe, only to label search hits as the same error.
    """
    tq, te = error_tokens(query), error_tokens(error)
    if len(tq) < QUERY_MIN_TOKENS:
        return False
    return len(tq & te) / len(tq) >= NEAR_OVERLAP or is_same_error(query, error)
