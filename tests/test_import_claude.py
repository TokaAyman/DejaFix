"""Claude Code session-log importer, on a synthetic session file."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dejafix.cli import main
from dejafix.importers import claude_code as cc
from dejafix.store import Store

CWD = "D:\\code\\new-landing-page"
TOKEN = "glpat-" + "aaaaBBBBccccDDDD1234"


def line(kind: str, ts: str, content: list[dict], **extra: object) -> str:
    return json.dumps({"type": kind, "timestamp": ts, "cwd": CWD, "message": {"content": content}, **extra})


def cmd(i: str, command: str, ts: str) -> str:
    return line("assistant", ts, [{"type": "tool_use", "id": i, "name": "Bash", "input": {"command": command}}])


def result(i: str, out: str, ts: str, err: bool = False) -> str:
    return line("user", ts, [{"type": "tool_result", "tool_use_id": i, "content": out, "is_error": err}])


def text(t: str, ts: str) -> str:
    return line("assistant", ts, [{"type": "text", "text": t}])


SESSION = [
    cmd("1", "git push -u origin main", "2026-09-01T10:00:00Z"),
    result("1", f"git@gitlab.com: Permission denied (publickey).\nfatal: Could not read from remote repository.\n"
                f"remote url https://oauth2:{TOKEN}@gitlab.com/x.git", "2026-09-01T10:00:01Z", err=True),
    text("The SSH key isn't loaded into ssh-agent, so GitLab rejects the connection.", "2026-09-01T10:00:05Z"),
    cmd("2", "ls ~/.ssh", "2026-09-01T10:00:10Z"),
    result("2", "id_ed25519 id_ed25519.pub", "2026-09-01T10:00:11Z"),
    cmd("3", "ssh-add ~/.ssh/id_ed25519", "2026-09-01T10:00:20Z"),
    result("3", "Identity added", "2026-09-01T10:00:21Z"),
    text("Loaded the key with ssh-add. Pushing again should work now.", "2026-09-01T10:00:25Z"),
    cmd("4", "git push -u origin main", "2026-09-01T10:00:30Z"),
    result("4", "branch 'main' set up to track 'origin/main'.", "2026-09-01T10:00:35Z"),
    # A failure that is never fixed: must be skipped.
    cmd("5", "npm run build", "2026-09-01T11:00:00Z"),
    result("5", "npm ERR! code ELIFECYCLE\nError: build failed", "2026-09-01T11:00:01Z", err=True),
    text("Giving up on this for today.", "2026-09-01T11:00:05Z"),
    # Sidechain (subagent) lines are ignored.
    line("assistant", "2026-09-01T12:00:00Z", [{"type": "tool_use", "id": "9", "name": "Bash",
                                                "input": {"command": "git push"}}], isSidechain=True),
]


@pytest.fixture()
def projects(tmp_path: Path) -> Path:
    d = tmp_path / "projects" / "D--code-new-landing-page"
    d.mkdir(parents=True)
    (d / "session1.jsonl").write_text("\n".join(SESSION + ["not json at all"]), encoding="utf-8")
    return tmp_path / "projects"


def test_finds_fixed_episode_and_skips_unfixed(projects: Path) -> None:
    found = cc.scan(projects)
    assert len(found) == 1
    c = found[0]
    assert c.project == "new-landing-page"
    assert "Permission denied (publickey)" in c.error_message
    assert "ssh-agent" in c.cause
    assert "ssh-add" in c.fix
    assert "ssh-add ~/.ssh/id_ed25519" in c.commands and "ls ~/.ssh" not in c.commands  # read-only dropped
    assert c.seen_at == "2026-09-01T10:00:01Z"


def test_secrets_redacted_in_review_output(projects: Path) -> None:
    out = cc.to_json(cc.scan(projects))
    assert TOKEN not in out and "[REDACTED]" in out


def test_since_filter(projects: Path) -> None:
    assert cc.scan(projects, since="2026-10-01") == []


def test_headline_picks_the_real_error_line() -> None:
    tb = ("Traceback (most recent call last):\n  File \"a.py\", line 3\nValueError: inner\n\n"
          "The above exception was the direct cause of the following exception:\n\nKeyError: 'name'")
    assert cc.headline(tb) == "KeyError: 'name'"
    assert cc.headline("git@gitlab.com: Permission denied (publickey).\nfatal: x") .startswith("git@gitlab.com")


def test_inspection_output_is_not_a_failure() -> None:
    ev = cc.Event("result", "", "", output="docs/a.md: Permission denied (publickey) example")
    assert not cc._is_failure(ev, "grep -rn publickey docs/")
    assert cc._is_failure(ev, "git push")


def test_command_key() -> None:
    assert cc._command_key("cd app && git push -u origin main") == "git push"
    assert cc._command_key(".venv/Scripts/python -m pytest -q") == "pytest"  # flags ignored
    assert cc._command_key("npm install --legacy-peer-deps") == "npm install"


def test_cli_dry_run_then_apply(projects: Path, tmp_path: Path, store: Store,
                                capsys: pytest.CaptureFixture[str]) -> None:
    review = tmp_path / "review.json"
    main(["import-claude", "--dir", str(projects), "--out", str(review)])
    out = capsys.readouterr().out
    assert "1 fixed error(s) found" in out and review.exists()
    assert store.count() == 0  # dry run writes nothing to the DB
    main(["import", str(review)])
    assert store.count() == 1
    fix = store.list_fixes()[0]
    assert fix.tool_context == "claude-code-import" and "imported" in fix.tags
    main(["import-claude", "--dir", str(projects), "--apply"])
    assert "0 new fixes, 1 repeats" in capsys.readouterr().out
