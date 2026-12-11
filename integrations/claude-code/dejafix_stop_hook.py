#!/usr/bin/env python3
"""Optional Claude Code Stop hook: remind Claude to save a fix to DejaFix.

When Claude is about to stop, this reads the session transcript. If the session
contains an error AND no DejaFix `save_fix` call, it asks Claude (once) to save
the fix or to stop if nothing was fixed. Never blocks twice in a row
(`stop_hook_active`), never fails the session (any problem -> exit 0).

Register in ~/.claude/settings.json (see settings.example.json next to this file).
"""

from __future__ import annotations

import json
import re
import sys

ERROR_PATTERN = re.compile(
    r"Traceback \(most recent call last\)|\b\w*(?:Error|Exception):|\bfatal:|npm ERR!|"
    r"Permission denied|command not found|not recognized as an internal|FAILED|"
    r"exit code [1-9]|failed to (?:push|solve|compile|build)",
)

REMINDER = (
    "DejaFix check: this session contained an error but no fix was saved. If you solved an "
    "error, call the DejaFix `save_fix` tool now (project, error_message, cause, fix, commands). "
    "If nothing was actually fixed, simply stop."
)


def should_remind(transcript_lines: list[str]) -> bool:
    saw_error = False
    for line in transcript_lines:
        if "save_fix" in line:  # tool name appears as e.g. mcp__dejafix__save_fix
            return False
        if not saw_error and ERROR_PATTERN.search(line):
            saw_error = True
    return saw_error


def main() -> int:
    try:
        data = json.load(sys.stdin)
        if data.get("stop_hook_active"):
            return 0  # we already reminded once; let Claude stop
        path = data.get("transcript_path")
        if not path:
            return 0
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        if should_remind(lines):
            print(json.dumps({"decision": "block", "reason": REMINDER}))
    except Exception:  # noqa: BLE001 - a reminder hook must never break the session
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
