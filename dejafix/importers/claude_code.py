"""Backfill DejaFix from Claude Code session logs (~/.claude/projects/*/*.jsonl).

An "episode" is a shell command that failed, followed later in the same session by the same
kind of command succeeding. From it we build a fix record:

- error_message: the key error lines of the failed output
- commands:      shell commands run between the failure and the success (incl. the success)
- cause / fix:   the assistant's own explanation written in between
- project:       folder name of the session's working directory
- seen_at:       timestamp of the failure

Failures that never succeed later are skipped: they are not fixes. Everything runs locally,
and all text is redacted before it is written anywhere.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Iterable, Iterator

from ..fingerprint import fingerprint
from ..redact import redact

SHELL_TOOLS = {"Bash", "PowerShell"}
LOOKAHEAD_EVENTS = 60
MAX_ERROR_LINES = 8

# Strong error signals in command output (kept specific to avoid flagging normal logs).
ERROR_LINE = re.compile(
    r"(\b\w*(?:Error|Exception)\b:|\bfatal:|^error:|npm ERR!|\bERR_[A-Z_]+|Permission denied|"
    r"command not found|is not recognized as an internal or external command|No such file or directory|"
    r"\bFAILED\b|\bfailed to\b|cannot find module|ModuleNotFoundError|Traceback \(most recent call last\)|"
    r"! \[(?:remote )?rejected\]|Could not resolve|Connection refused|EADDRINUSE|address already in use|"
    r"port is already allocated|Access denied|Unauthorized|\b40[134]\b.*(?:Forbidden|Not Found|Unauthorized))",
    re.IGNORECASE | re.MULTILINE,
)
# Commands that only look around; they are not part of a fix.
READ_ONLY = re.compile(r"^\s*(?:ls|dir|cat|type|head|tail|pwd|echo|grep|rg|find|Get-ChildItem|Get-Content|"
                       r"Select-String|which|where|git (?:status|log|diff|show)\b)", re.IGNORECASE)
# Commands whose *output* may legitimately contain error words (searching files, fetching pages,
# printing logs). Their output only counts as a failure when the tool itself reported an error.
INSPECTION = re.compile(r"(?:^|[|;&]\s*)(?:grep|rg|cat|head|tail|sed|awk|curl|wget|git (?:log|diff|show|grep)|"
                        r"Select-String|Get-Content|docker logs|find)\b", re.IGNORECASE)
TAIL_LINES = 15  # real errors are printed at the end of the output


@dataclass
class Event:
    kind: str  # "cmd" | "result" | "text"
    timestamp: str
    cwd: str
    tool_id: str = ""
    command: str = ""
    output: str = ""
    is_error: bool = False
    text: str = ""


@dataclass
class Candidate:
    project: str
    error_message: str
    cause: str
    fix: str
    commands: str
    seen_at: str
    session: str
    tags: list[str] = field(default_factory=lambda: ["imported", "claude-code"])
    tool_context: str = "claude-code-import"

    def to_import(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("session")
        return d


def _text_of(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


def read_events(path: Path) -> Iterator[Event]:
    """Flatten one session file into ordered command / result / text events."""
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("type") not in ("user", "assistant") or d.get("isSidechain"):
                continue
            content = (d.get("message") or {}).get("content")
            if not isinstance(content, list):
                continue
            ts, cwd = d.get("timestamp") or "", d.get("cwd") or ""
            for b in content:
                if not isinstance(b, dict):
                    continue
                t = b.get("type")
                if t == "tool_use" and b.get("name") in SHELL_TOOLS:
                    cmd = (b.get("input") or {}).get("command") or ""
                    yield Event("cmd", ts, cwd, tool_id=b.get("id", ""), command=cmd)
                elif t == "tool_result":
                    yield Event("result", ts, cwd, tool_id=b.get("tool_use_id", ""),
                                output=_text_of(b.get("content")), is_error=bool(b.get("is_error")))
                elif t == "text" and d.get("type") == "assistant":
                    txt = (b.get("text") or "").strip()
                    if txt:
                        yield Event("text", ts, cwd, text=txt)


def _project_name(cwd: str) -> str:
    if not cwd:
        return "unknown"
    p = PureWindowsPath(cwd) if (":" in cwd or "\\" in cwd) else PurePosixPath(cwd)
    return p.name or "unknown"


def _command_key(cmd: str) -> str:
    """Rough 'kind' of a command: first two meaningful words, e.g. 'git push', 'npm install'."""
    segments = [s.strip() for s in re.split(r"&&|;|\|\||\n", cmd.strip()) if s.strip()]
    first = next((s for s in segments if not re.match(r"(?i)^(?:cd|set-location|export|set)\b", s)), "")
    words = [w for w in re.findall(r"[\w@./:-]+", first.lower()) if not w.startswith("-")]
    if words and re.search(r"(?:^|/|\\)\.venv|python", words[0]):
        words = words[1:] or words
    if words and words[0] in ("-m",):
        words = words[1:]
    return " ".join(words[:2])


def _error_excerpt(output: str) -> str:
    lines = [l.rstrip() for l in output.splitlines() if l.strip()]
    hits = [i for i, l in enumerate(lines) if ERROR_LINE.search(l)]
    if not hits:
        return "\n".join(lines[-MAX_ERROR_LINES:])
    keep: list[int] = []
    for i in hits:
        for j in (i, i + 1):
            if j < len(lines) and j not in keep:
                keep.append(j)
    return "\n".join(lines[i] for i in sorted(keep)[:MAX_ERROR_LINES])


def _first_sentences(text: str, limit: int = 400) -> str:
    text = re.sub(r"\s+", " ", re.sub(r"[`*#>|]", "", text)).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    return cut[: cut.rfind(". ") + 1] if ". " in cut else cut + "…"


def _is_failure(ev: Event, command: str = "") -> bool:
    if ev.is_error:
        return True
    if INSPECTION.search(command):
        return False
    tail = "\n".join((ev.output or "").splitlines()[-TAIL_LINES:])
    return bool(ERROR_LINE.search(tail))


def headline(error: str) -> str:
    """Most informative line: the last error line of a traceback, else the first error line."""
    lines = [l.strip() for l in error.splitlines() if l.strip()]
    noise = ("traceback", "the above exception", "during handling of the above exception")
    hits = [l for l in lines if ERROR_LINE.search(l) and not l.lower().startswith(noise)]
    if not hits:
        return lines[0] if lines else ""
    return hits[-1] if any(l.lower().startswith("traceback") for l in lines) else hits[0]


def find_episodes(events: list[Event], session: str = "") -> list[Candidate]:
    cmds = {e.tool_id: e for e in events if e.kind == "cmd"}
    results = [(i, e) for i, e in enumerate(events) if e.kind == "result" and e.tool_id in cmds]
    out: list[Candidate] = []
    used_until = -1
    for idx, (i, res) in enumerate(results):
        if i <= used_until or not _is_failure(res, cmds[res.tool_id].command):
            continue
        failed_cmd = cmds[res.tool_id]
        key = _command_key(failed_cmd.command)
        if not key:
            continue
        # Look ahead for the same kind of command succeeding.
        success_at = None
        for j, later in results[idx + 1:]:
            if j - i > LOOKAHEAD_EVENTS:
                break
            if _command_key(cmds[later.tool_id].command) == key and not _is_failure(later, cmds[later.tool_id].command):
                success_at = j
                break
        if success_at is None:
            continue
        between = events[i + 1: success_at + 1]
        texts = [e.text for e in between if e.kind == "text"]
        commands = [e.command.strip() for e in between if e.kind == "cmd" and not READ_ONLY.match(e.command)]
        if not texts and len(commands) < 1:
            continue
        cause = _first_sentences(texts[0]) if texts else ""
        fix = _first_sentences(texts[-1]) if len(texts) > 1 else (
            f"Re-ran after: {commands[0][:200]}" if commands else "")
        if not fix:
            continue
        out.append(Candidate(
            project=_project_name(res.cwd or failed_cmd.cwd),
            error_message=_error_excerpt(res.output)[:2000],
            cause=cause,
            fix=fix,
            commands="\n".join(dict.fromkeys(c[:300] for c in commands))[:2000] or failed_cmd.command[:300],
            seen_at=res.timestamp or failed_cmd.timestamp,
            session=session,
        ))
        used_until = success_at
    return out


def scan(projects_dir: Path, since: str | None = None) -> list[Candidate]:
    """All episodes in all main session logs under projects_dir, deduped by fingerprint, redacted."""
    found: dict[str, Candidate] = {}
    for path in sorted(projects_dir.glob("*/*.jsonl")):
        for c in find_episodes(list(read_events(path)), session=path.stem):
            if since and c.seen_at and c.seen_at < since:
                continue
            c.error_message, c.cause, c.fix, c.commands = (
                redact(c.error_message), redact(c.cause), redact(c.fix), redact(c.commands))
            fp = fingerprint(c.error_message)
            if fp not in found or c.seen_at < found[fp].seen_at:
                found[fp] = c
    return sorted(found.values(), key=lambda c: c.seen_at)


def default_projects_dir() -> Path:
    return Path.home() / ".claude" / "projects"


def to_json(candidates: Iterable[Candidate]) -> str:
    return json.dumps({"fixes": [c.to_import() for c in candidates]}, indent=2, ensure_ascii=False)
