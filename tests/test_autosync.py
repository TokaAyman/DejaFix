"""Automatic sync: local saves reach the dashboard, only for the chosen projects, and never break a save."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable

import anyio
import pytest
from fastapi.testclient import TestClient
from mcp import Client

from dejafix import autosync, cli
from dejafix.api import create_app
from dejafix.mcp_server import build_server
from dejafix.store import Store

URL = "https://dejafix.example"
SSH = "git@gitlab.com: Permission denied (publickey)."


@pytest.fixture()
def remote(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Store:
    (tmp_path / "server").mkdir()
    server = Store(tmp_path / "server" / "server.db")
    client = TestClient(create_app(server))
    server.down = 0  # type: ignore[attr-defined]  # how many requests still fail

    def fake_http(api: str, method: str, path: str, body: Any = None) -> Any:
        assert api == URL
        if server.down:  # type: ignore[attr-defined]
            server.down -= 1  # type: ignore[attr-defined]
            raise SystemExit("Cannot reach server")
        r = client.request(method, path, json=body)
        assert r.status_code < 400, r.text
        return r.json()
    monkeypatch.setattr(cli, "_http", fake_http)
    monkeypatch.setattr(autosync, "RETRY_SECONDS", (0.01, 0.01, 0.01))
    return server


def wait_for(check: Callable[[], bool]) -> None:
    end = time.monotonic() + 5
    while not check():
        assert time.monotonic() < end, "timed out"
        time.sleep(0.02)


def projects(s: Store) -> set[str]:
    return {p.project for p in s.list_projects()}


def test_mcp_save_reaches_dashboard_only_for_chosen_projects(store: Store, remote: Store) -> None:
    autosync.enable(store, URL, ["Mobile-App"])

    async def go() -> None:
        async with Client(build_server(store)) as c:
            args = {"error_message": SSH, "cause": "no key", "fix": "ssh-add"}
            for project in ("secret-work", "mobile-app"):  # same error in both: the text is shared, so stay local
                mixed = await c.call_tool("save_fix", {"project": project, "error_message": "KeyError: 'WORK_URL'",
                                                       "cause": "unset", "fix": "set it"})
                assert "Syncing" not in mixed.structured_content["message"]
            private = await c.call_tool("save_fix", {"project": "secret-work", **args, "error_message": "npm ERR! code E401"})
            assert "Syncing" not in private.structured_content["message"]
            shared = await c.call_tool("save_fix", {"project": "mobile-app", **args})
            assert URL in shared.structured_content["message"]
    anyio.run(go)
    wait_for(lambda: projects(remote) == {"mobile-app"})
    time.sleep(0.1)
    assert [r["error_message"] for r in remote.export_records()] == [SSH]
    assert projects(remote) == {"mobile-app"} and projects(store) == {"mobile-app", "secret-work"}


def test_retries_then_catches_up_after_a_wipe(store: Store, remote: Store) -> None:
    autosync.enable(store, URL, None)
    remote.down = 2  # type: ignore[attr-defined]
    store.save_fix("a", SSH, fix="ssh-add")
    assert autosync.trigger(store, "a") == URL
    wait_for(lambda: remote.stats().total_occurrences == 1)
    remote.reset()
    store.save_fix("b", SSH, fix="ssh-add")
    autosync.trigger(store, "b")
    wait_for(lambda: remote.stats().total_occurrences == 2)
    assert autosync.push(store, autosync.load(store)) == 0  # type: ignore[arg-type]


def test_cli_auto_on_status_off(store: Store, remote: Store, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit, match="Choose what to send"):
        cli.main(["--api", URL, "sync", "--auto"])
    assert autosync.load(store) is None
    cli.main(["--api", URL, "sync", "--auto", "--projects", "blog, shop"])
    cli.main(["add", "-p", "blog", "-e", SSH, "-c", "", "-f", "ssh-add"])
    assert projects(remote) == {"blog"}
    remote.down = 1  # type: ignore[attr-defined]
    cli.main(["add", "-p", "shop", "-e", SSH, "-c", "", "-f", "ssh-add"])  # offline: still saved locally
    assert "Saved locally" in capsys.readouterr().err and projects(store) == {"blog", "shop"}
    cli.main(["sync", "--status"])
    assert "blog, shop" in capsys.readouterr().out
    cli.main(["sync", "--off"])
    assert autosync.load(store) is None and autosync.trigger(store, "blog") is None


def test_broken_config_sends_nothing(store: Store) -> None:
    autosync.config_path(store).write_text('{"url": "x"}', encoding="utf-8")
    assert autosync.trigger(store, "a") is None
