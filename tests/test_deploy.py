"""Deployment features: MCP discovery docs, optional token, demo cap, Render host config."""

from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from dejafix import config
from dejafix.api import create_app
from dejafix.store import Store

INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                   "clientInfo": {"name": "pytest", "version": "1"}}}
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
FIX = {"project": "p", "error_message": "boom happened here", "fix": "restart"}


def test_server_card_matches_schema_rules(store: Store) -> None:
    with TestClient(create_app(store), base_url="https://dejafix.example.com") as c:
        r = c.get("/mcp/server-card", headers={"Origin": "https://registry.example"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/mcp-server-card+json")
    assert r.headers["access-control-allow-origin"] == "*"
    card = r.json()
    for key in ("$schema", "name", "version", "description"):  # required by the v1 schema
        assert card[key]
    assert card["$schema"] == "https://static.modelcontextprotocol.io/schemas/v1/server-card.schema.json"
    assert re.fullmatch(r"[a-zA-Z0-9.-]+/[a-zA-Z0-9._-]+", card["name"])
    assert 1 <= len(card["description"]) <= 100
    assert card["remotes"][0] == {"type": "streamable-http", "url": "https://dejafix.example.com/mcp",
                                  "supportedProtocolVersions": ["2025-06-18", "2025-11-25"]}
    assert card["repository"]["source"] == "github"


def test_server_card_etag_and_ai_catalog(store: Store) -> None:
    with TestClient(create_app(store), base_url="https://dejafix.example.com") as c:
        first = c.get("/mcp/server-card")
        again = c.get("/mcp/server-card", headers={"If-None-Match": first.headers["etag"]})
        cat = c.get("/.well-known/ai-catalog.json")
    assert again.status_code == 304
    assert cat.headers["content-type"].startswith("application/ai-catalog+json")
    entry = cat.json()["entries"][0]
    assert entry["type"] == "application/mcp-server-card+json"
    assert entry["url"] == "https://dejafix.example.com/mcp/server-card"
    assert entry["identifier"] == "urn:air:dejafix.example.com:server:dejafix"
    assert entry["displayName"] == "DejaFix"


def test_ard_catalog_and_wellknown_verify(store: Store, monkeypatch: pytest.MonkeyPatch) -> None:
    with TestClient(create_app(store), base_url="https://dejafix.example.com") as c:
        ard = c.get("/.well-known/ard.json")
        assert ard.status_code == 200 and ard.headers["access-control-allow-origin"] == "*"
        e = ard.json()["entries"][0]
        assert {"identifier", "displayName", "type", "url"} <= set(e)  # ARD required fields
        assert c.get("/.well-known/wellknown-verify.txt").status_code == 404  # off unless configured
    monkeypatch.setenv("DEJAFIX_WELLKNOWN_VERIFY", "abc123")
    with TestClient(create_app(store)) as c:
        assert c.get("/.well-known/wellknown-verify.txt").text == "wellknown-verify=abc123\n"


def test_wellknown_manifest_shape() -> None:
    from dejafix.discovery import wellknown_manifest
    m = wellknown_manifest("https://dejafix.onrender.com")["manifest"]
    assert m["kind"] == "mcp_server" and m["protocols"] == ["mcp"]
    assert m["endpoints"] == [{"url": "https://dejafix.onrender.com/mcp", "type": "mcp_streamable_http", "auth": "none"}]
    assert {s["name"] for s in m["skills"]} == {"search_past_errors", "save_fix", "list_projects",
                                                 "get_project_timeline", "get_repeat_offenders", "mark_fix_result",
                                                 "get_weekly_digest"}


def test_public_url_env_overrides_request_host(store: Store, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEJAFIX_PUBLIC_URL", "https://dejafix.onrender.com/")
    with TestClient(create_app(store)) as c:
        assert c.get("/mcp/server-card").json()["remotes"][0]["url"] == "https://dejafix.onrender.com/mcp"


def test_token_gate(store: Store, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEJAFIX_API_TOKEN", "s3cret-token")
    with TestClient(create_app(store), base_url="http://localhost:8000") as c:
        # reads stay public
        assert c.get("/health").json()["auth"] == "token"
        assert c.get("/api/stats").status_code == 200
        assert c.get("/mcp/server-card").status_code == 200
        # writes and MCP need the token
        assert c.post("/api/fixes", json=FIX).status_code == 401
        assert c.post("/api/fixes", json=FIX, headers={"Authorization": "Bearer wrong"}).status_code == 401
        assert c.post("/mcp", json=INIT, headers=MCP_HEADERS).status_code == 401
        ok = {"Authorization": "Bearer s3cret-token"}
        assert c.post("/api/fixes", json=FIX, headers=ok).status_code == 201
        assert c.post("/mcp", json=INIT, headers={**MCP_HEADERS, **ok}).status_code == 200
        card = c.get("/mcp/server-card").json()
    header = card["remotes"][0]["headers"][0]
    assert header["name"] == "Authorization" and header["isSecret"] is True
    assert "s3cret-token" not in str(card)  # the card describes the header, never the value


def test_max_fixes_cap(store: Store, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEJAFIX_MAX_FIXES", "2")
    store.save_fix("p", "first error text here", fix="a")
    store.save_fix("p", "second different failure", fix="b")
    store.save_fix("q", "first error text here", fix="a")  # repeats still count
    with pytest.raises(ValueError, match="full"):
        store.save_fix("p", "a third brand new problem", fix="c")


def test_railway_domain_is_allowed_and_public(monkeypatch: pytest.MonkeyPatch, store: Store) -> None:
    monkeypatch.setenv("RAILWAY_PUBLIC_DOMAIN", "dejafix-production.up.railway.app")
    assert config.allowed_hosts() == ["dejafix-production.up.railway.app"]
    assert config.public_url() == "https://dejafix-production.up.railway.app"
    with TestClient(create_app(store), base_url="https://dejafix-production.up.railway.app") as c:
        assert c.post("/mcp", json=INIT, headers=MCP_HEADERS).status_code == 200


def test_render_hostname_is_allowed(monkeypatch: pytest.MonkeyPatch, store: Store) -> None:
    monkeypatch.setenv("RENDER_EXTERNAL_HOSTNAME", "dejafix.onrender.com")
    assert config.allowed_hosts() == ["dejafix.onrender.com"]
    with TestClient(create_app(store), base_url="https://dejafix.onrender.com") as c:
        assert c.post("/mcp", json=INIT, headers=MCP_HEADERS).status_code == 200
        assert c.post("/mcp", json=INIT, headers={**MCP_HEADERS, "Host": "evil.example"}).status_code == 421


def test_registry_server_json_matches_server_card() -> None:
    import json
    from pathlib import Path

    from dejafix import __version__
    from dejafix.discovery import DESCRIPTION, SERVER_NAME

    reg = json.loads((Path(__file__).resolve().parents[1] / "server.json").read_text(encoding="utf-8"))
    assert reg["$schema"].endswith("/server.schema.json")
    assert reg["name"] == SERVER_NAME and reg["name"].startswith("io.github.")
    assert reg["description"] == DESCRIPTION and len(reg["description"]) <= 100  # registry limit
    assert reg["version"] == __version__
    assert reg["remotes"] == [{"type": "streamable-http", "url": "https://dejafix.onrender.com/mcp"}]
