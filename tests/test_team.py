"""Team mode: named tokens attribute saves to people; reads stay public."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from dejafix import config
from dejafix.api import create_app
from dejafix.store import Store

SSH = "git@gitlab.com: Permission denied (publickey).\nfatal: Could not read from remote repository."
FIX = {"project": "web", "error_message": SSH, "fix": "ssh-add", "cause": "agent empty"}
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def test_team_tokens_parsing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEJAFIX_TEAM_TOKENS", "alice:tok-a, bob:tok-b ,broken, :x,y:")
    monkeypatch.setenv("DEJAFIX_API_TOKEN", "shared")
    assert config.team_tokens() == {"tok-a": "alice", "tok-b": "bob"}
    assert config.accepted_tokens() == {"tok-a": "alice", "tok-b": "bob", "shared": None}


def test_api_saves_are_attributed(store: Store, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEJAFIX_TEAM_TOKENS", "alice:tok-a,bob:tok-b")
    with TestClient(create_app(store)) as c:
        assert c.post("/api/fixes", json=FIX).status_code == 401
        assert c.post("/api/fixes", json=FIX, headers={"Authorization": "Bearer nope"}).status_code == 401
        a = c.post("/api/fixes", json=FIX, headers={"Authorization": "Bearer tok-a"}).json()
        c.post("/api/fixes", json={**FIX, "project": "api", "saved_by": "mallory"},  # spoof ignored
               headers={"Authorization": "Bearer tok-b"})
        detail = c.get(f"/api/fixes/{a['id']}").json()  # reads stay public
        timeline = c.get("/api/timeline").json()
    assert [o["saved_by"] for o in detail["occurrences"]] == ["alice", "bob"]
    assert {e["saved_by"] for e in timeline} == {"alice", "bob"}


def test_mcp_saves_are_attributed(store: Store, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEJAFIX_TEAM_TOKENS", "alice:tok-a")
    init = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                       "clientInfo": {"name": "pytest", "version": "1"}}}
    call = {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": "save_fix", "arguments": {**FIX}}}
    h: dict[str, Any] = {**MCP_HEADERS, "Authorization": "Bearer tok-a"}
    with TestClient(create_app(store), base_url="http://localhost:8000") as c:
        r = c.post("/mcp", json=init, headers=h)
        assert r.status_code == 200
        sid = r.headers.get("mcp-session-id")
        if sid:
            h["Mcp-Session-Id"] = sid
            c.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}, headers=h)
        r = c.post("/mcp", json=call, headers=h)
        assert r.status_code == 200, r.text
    assert store.get_fix(1).occurrences[0].saved_by == "alice"


def test_sync_keeps_original_author(store: Store, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEJAFIX_TEAM_TOKENS", "bob:tok-b")
    rec = {**FIX, "uid": "u-1", "saved_by": "alice", "seen_at": "2026-08-01T00:00:00Z"}
    with TestClient(create_app(store)) as c:
        c.post("/api/fixes", json=rec, headers={"Authorization": "Bearer tok-b"})
    assert store.get_fix(1).occurrences[0].saved_by == "alice"
