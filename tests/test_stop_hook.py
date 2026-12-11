from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "integrations" / "claude-code" / "dejafix_stop_hook.py"


def run_hook(tmp_path: Path, transcript: list[dict], active: bool = False) -> str:
    t = tmp_path / "t.jsonl"
    t.write_text("\n".join(json.dumps(x) for x in transcript), encoding="utf-8")
    payload = json.dumps({"transcript_path": str(t), "stop_hook_active": active, "hook_event_name": "Stop"})
    r = subprocess.run([sys.executable, str(HOOK)], input=payload, capture_output=True, text=True, timeout=10)
    assert r.returncode == 0
    return r.stdout.strip()


ERR = {"type": "tool_result", "content": "git@gitlab.com: Permission denied (publickey).\nfatal: Could not read"}


def test_reminds_when_error_and_no_save(tmp_path: Path) -> None:
    out = json.loads(run_hook(tmp_path, [ERR, {"type": "text", "content": "fixed it"}]))
    assert out["decision"] == "block" and "save_fix" in out["reason"]


def test_silent_when_fix_already_saved(tmp_path: Path) -> None:
    assert run_hook(tmp_path, [ERR, {"type": "tool_use", "name": "mcp__dejafix__save_fix"}]) == ""


def test_silent_without_errors(tmp_path: Path) -> None:
    assert run_hook(tmp_path, [{"type": "text", "content": "renamed a variable"}]) == ""


def test_never_blocks_twice(tmp_path: Path) -> None:
    assert run_hook(tmp_path, [ERR], active=True) == ""


def test_bad_input_never_breaks_session() -> None:
    r = subprocess.run([sys.executable, str(HOOK)], input="not json", capture_output=True, text=True, timeout=10)
    assert r.returncode == 0 and r.stdout == ""
