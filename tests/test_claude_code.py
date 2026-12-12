"""Claude Code integration: automatic search hook and one-command setup."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from dejafix import claude_code as cc
from dejafix import cli
from dejafix.store import Store

PORT = "Error response from daemon: Bind for 0.0.0.0:5432 failed: port is already allocated"


@pytest.mark.parametrize("prompt", [
    "docker compose up fails with: Bind for 0.0.0.0:5432 failed", "I can't push my code, what now?",
    "src refspec main does not match any", "KeyError: 'DATABASE_URL'", "pip is not working today",
    "git@gitlab.com: Permission denied (publickey)"])
def test_error_messages_are_detected(prompt: str) -> None:
    assert cc.mentions_error(prompt)


@pytest.mark.parametrize("prompt", ["Can you suggest 3 short names for my landing page?", "okay that worked!",
                                    "Write a function that adds two numbers", "Thanks, explain how the port mapping works"])
def test_ordinary_messages_are_left_alone(prompt: str) -> None:
    assert not cc.mentions_error(prompt)


def hook(prompt: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"prompt": prompt, "hook_event_name": cc.HOOK_EVENT})))
    cli.main(["hook"])
    return capsys.readouterr().out


def test_hook_finds_the_past_fix(store: Store, capsys: pytest.CaptureFixture[str],
                                 monkeypatch: pytest.MonkeyPatch) -> None:
    store.save_fix("shop-api", PORT, fix="docker ps, stop the old container", cause="old compose stack")
    out = hook("docker compose up fails with: " + PORT, capsys, monkeypatch)
    assert "shop-api" in out and "stop the old container" in out and "repeat_of" in out
    assert hook("suggest a name for my blog", capsys, monkeypatch) == ""
    assert "no past fix" in hook("zzqx exploded with error qqq", capsys, monkeypatch)


def test_hook_never_blocks_the_message() -> None:
    def broken(_: str) -> list[dict]:
        raise RuntimeError("database locked")
    assert cc.run_prompt_hook(json.dumps({"prompt": PORT}), broken) == ""
    assert cc.run_prompt_hook("not json", broken) == ""


def test_setup_keeps_other_settings_and_is_repeatable(tmp_path: Path) -> None:
    settings = tmp_path / "settings.json"
    other = {"hooks": [{"type": "command", "command": "my-own-hook"}]}
    settings.write_text(json.dumps({"model": "opus", "hooks": {cc.HOOK_EVENT: [other], "Stop": [other]}}))
    assert cc.install_hook(settings) is True
    assert cc.install_hook(settings) is False  # nothing to change the second time
    data = json.loads(settings.read_text())
    assert data["model"] == "opus" and data["hooks"]["Stop"] == [other]
    assert len(data["hooks"][cc.HOOK_EVENT]) == 2 and other in data["hooks"][cc.HOOK_EVENT]
    assert (tmp_path / "settings.json.dejafix-backup").exists()
    assert cc.install_hook(settings, api="https://x.example") is True  # switching server replaces, not duplicates
    assert len(json.loads(settings.read_text())["hooks"][cc.HOOK_EVENT]) == 2
    assert cc.remove_hook(settings) is True
    assert json.loads(settings.read_text())["hooks"] == {cc.HOOK_EVENT: [other], "Stop": [other]}


def test_setup_command(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    settings = tmp_path / "new" / "settings.json"
    monkeypatch.setattr(cc, "connect_mcp", lambda api=None: (True, "connected"))
    cli.main(["setup", "claude-code", "--settings", str(settings)])
    assert "-m dejafix.cli hook" in settings.read_text() and "Restart Claude Code" in capsys.readouterr().out
    cli.main(["setup", "claude-code", "--settings", str(settings), "--remove"])
    assert json.loads(settings.read_text()) == {}
