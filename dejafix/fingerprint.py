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
