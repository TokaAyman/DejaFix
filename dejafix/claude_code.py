"""Claude Code integration: an automatic search that does not depend on the model's choice.

`dejafix setup claude-code` connects the MCP server and installs a `UserPromptSubmit` hook. The hook
runs on every message; when the message contains an error, DejaFix is searched right away and the
result is handed to Claude together with the message. Ordinary messages are left untouched.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

from .importers.claude_code import ERROR_LINE
from .mcp_server import AFTER_SEARCH

HOOK_EVENT = "UserPromptSubmit"
HOOK_MARK = "dejafix.cli"  # identifies our entry in settings.json

# Wider than ERROR_LINE (which reads command output): people also describe errors in their own words.
_IN_WORDS = re.compile(
    r"\b(?:errors?|exception|traceback|stack ?trace|crash(?:es|ed|ing)?|fail(?:s|ed|ing|ure)?|denied|refused|"
    r"does(?:n['’]?t| not) (?:work|match|build|start|compile|connect)|not (?:working|found|recognized)|"
    r"(?:can['’]?t|cannot|unable to) (?:push|pull|clone|install|build|run|start|connect|import|deploy|log ?in))\b",
    re.IGNORECASE)

Search = Callable[[str], list[dict[str, Any]]]


def mentions_error(prompt: str) -> bool:
    return bool(ERROR_LINE.search(prompt) or _IN_WORDS.search(prompt))


def prompt_context(prompt: str, search: Search) -> str:
    """Text added to Claude's context for this message ('' when the message has no error)."""
    if not mentions_error(prompt):
        return ""
    hits = search(prompt[:4000])
    if not hits:
        return ("DejaFix (the user's memory of fixed errors) was searched for this message: no past fix. "
                f"{AFTER_SEARCH}")
    lines = ["DejaFix (the user's memory of fixed errors) was searched for this message. Possible past fixes, best "
             "first. If one is really the same problem, begin your answer with the project where it was solved "
             "before, then that fix. Otherwise ignore them:"]
    for h in hits:
        f = h["fix"]
        lines.append(f"- #{f['id']} ({h['match']} match, seen {f['times_seen']}x in "
                     f"{', '.join(h.get('projects') or [f['project']])}, last {f['last_seen_at'][:10]})\n"
                     f"  error: {f['error_message'][:200]}\n  cause: {f['cause'][:200] or '-'}\n  fix: {f['fix'][:300]}"
                     + (f"\n  commands: {f['commands'][:300]}" if f.get("commands") else ""))
    lines.append(AFTER_SEARCH + " If you reuse one of these, pass its id as repeat_of.")
    return "\n".join(lines)


def run_prompt_hook(stdin_text: str, search: Search) -> str:
    """Never raises: a memory lookup must not block the user's message."""
    try:
        return prompt_context(str(json.loads(stdin_text).get("prompt") or ""), search)
    except (Exception, SystemExit):  # noqa: BLE001 - SystemExit: the CLI's HTTP helper
        return ""


# ------------------------------------------------------------------------ setup

def hook_command(api: str | None = None) -> str:
    python = Path(sys.executable).as_posix()  # forward slashes: the hook may run in Git Bash on Windows
    return f'"{python}" -m dejafix.cli{f" --api {api}" if api else ""} hook'


def install_hook(settings: Path, api: str | None = None) -> bool:
    """Add (or refresh) our hook, keeping every other setting. Returns False if nothing changed."""
    text = settings.read_text(encoding="utf-8") if settings.exists() else ""
    data = json.loads(text) if text.strip() else {}
    entry = {"hooks": [{"type": "command", "command": hook_command(api), "timeout": 15}]}
    groups = data.setdefault("hooks", {}).setdefault(HOOK_EVENT, [])
    kept = [g for g in groups if not _is_ours(g)]
    if len(kept) != len(groups) and entry in groups:
        return False
    data["hooks"][HOOK_EVENT] = [*kept, entry]
    if text:
        settings.with_name(settings.name + ".dejafix-backup").write_text(text, encoding="utf-8")
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return True


def remove_hook(settings: Path) -> bool:
    if not settings.exists():
        return False
    data = json.loads(settings.read_text(encoding="utf-8") or "{}")
    groups = data.get("hooks", {}).get(HOOK_EVENT, [])
    kept = [g for g in groups if not _is_ours(g)]
    if len(kept) == len(groups):
        return False
    if kept:
        data["hooks"][HOOK_EVENT] = kept
    else:
        del data["hooks"][HOOK_EVENT]
        if not data["hooks"]:
            del data["hooks"]
    settings.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return True


def _is_ours(group: dict[str, Any]) -> bool:
    return any(HOOK_MARK in str(h.get("command", "")) for h in group.get("hooks", []))


def mcp_add_command(api: str | None = None) -> list[str]:
    if api:
        return ["claude", "mcp", "add", "--transport", "http", "--scope", "user", "dejafix", api.rstrip("/") + "/mcp"]
    return ["claude", "mcp", "add", "--scope", "user", "dejafix", "--", Path(sys.executable).as_posix(), "-m",
            "dejafix.mcp_server"]


def connect_mcp(api: str | None = None) -> tuple[bool, str]:
    """Run `claude mcp add`. Returns (ok, message)."""
    cmd = mcp_add_command(api)
    exe = shutil.which("claude") or next(
        (str(p) for p in (Path.home() / ".local/bin/claude.exe", Path.home() / ".local/bin/claude") if p.exists()), None)
    if exe is None:
        return False, "Claude Code was not found. Run this yourself:\n  " + " ".join(cmd)
    r = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    out = (r.stdout + r.stderr).strip()
    if r.returncode == 0:
        return True, "MCP server 'dejafix' connected."
    if "already exists" in out:
        return True, "MCP server 'dejafix' was already connected (left as it is)."
    return False, f"Could not connect the MCP server: {out[:300]}"
