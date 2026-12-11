from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import anyio
import pytest
from fastapi.testclient import TestClient
from mcp import Client

from dejafix.api import create_app
from dejafix.cli import main
from dejafix.demo import seed
from dejafix.digest import build_digest
from dejafix.mcp_server import build_server
from dejafix.store import Store

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)
SSH = "git@gitlab.com: Permission denied (publickey).\nfatal: Could not read from remote repository."


def test_digest_counts_only_the_period(store: Store) -> None:
    store.save_fix("old", SSH, fix="ssh-add", seen_at="2026-10-01T10:00:00Z")          # before period
    store.save_fix("a", SSH, fix="ssh-add", seen_at="2026-12-08T10:00:00Z")            # repeat, in period
    store.save_fix("b", SSH, fix="ssh-add", seen_at="2026-12-10T10:00:00Z")            # repeat, in period
    store.save_fix("b", "KeyError: 'DATABASE_URL'", fix=".env", seen_at="2026-12-09T10:00:00Z")  # new
    d = build_digest(store, days=7, now=NOW)
    assert (d.errors_logged, d.new_fixes, d.repeats_caught) == (3, 1, 2)
    assert d.time_saved_minutes == 30
    assert d.active_projects == ["a", "b"]
    top = d.top_repeats[0]
    assert top.times_in_period == 2 and top.times_total == 3 and top.projects == ["a", "b"]
    assert any("happened 3 times" in s for s in d.suggestions)
    assert "### Kept coming back" in d.markdown and "KeyError: 'DATABASE_URL'" in d.markdown


def test_empty_period(store: Store) -> None:
    d = build_digest(store, days=7, now=NOW)
    assert d.errors_logged == 0 and "Quiet period" in d.suggestions[0]


def test_digest_on_demo_data(store: Store) -> None:
    seed(store)
    d = build_digest(store, days=7)
    assert d.errors_logged > 0 and d.repeats_caught > 0 and d.top_repeats


def test_digest_api_mcp_cli(store: Store, capsys: pytest.CaptureFixture[str]) -> None:
    seed(store)
    with TestClient(create_app(store)) as c:
        r = c.get("/api/digest", params={"days": 30})
        assert r.status_code == 200 and r.json()["markdown"].startswith("## DejaFix digest")
        assert c.get("/api/digest", params={"days": 0}).status_code == 422

    async def go() -> Any:
        async with Client(build_server(store)) as client:
            return await client.call_tool("get_weekly_digest", {"days": 14})
    res = anyio.run(go)
    assert not res.is_error and res.content[0].text.startswith("## DejaFix digest")
    assert res.structured_content["days"] == 14

    main(["digest", "--days", "30"])
    assert "## DejaFix digest: last 30 days" in capsys.readouterr().out
