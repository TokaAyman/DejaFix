from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from dejafix.api import create_app
from dejafix.store import Store

SSH = "git@gitlab.com: Permission denied (publickey).\nfatal: Could not read from remote repository."


@pytest.fixture()
def client(store: Store) -> Iterator[TestClient]:
    with TestClient(create_app(store)) as c:
        yield c


def _post(client: TestClient, project: str = "shop-api", error: str = SSH, **kw: object) -> dict:
    r = client.post("/api/fixes", json={"project": project, "error_message": error, "fix": "ssh-add",
                                        "cause": "agent empty", **kw})
    assert r.status_code == 201, r.text
    return r.json()


def test_health(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_create_and_repeat(client: TestClient) -> None:
    a = _post(client, tags="ssh,gitlab", seen_at="2026-08-01T00:00:00Z")
    b = _post(client, project="portfolio")
    assert a["is_new"] and not b["is_new"] and b["times_seen"] == 2


def test_create_validation(client: TestClient) -> None:
    assert client.post("/api/fixes", json={"project": "", "error_message": "x", "fix": "y"}).status_code == 422
    assert client.post("/api/fixes", json={"project": "p"}).status_code == 422


def test_list_get_and_filters(client: TestClient) -> None:
    a = _post(client, seen_at="2026-08-01T00:00:00Z")
    _post(client, project="web", error="npm ERR! ERESOLVE unable to resolve dependency tree", seen_at="2026-11-01T00:00:00Z")
    assert len(client.get("/api/fixes").json()) == 2
    assert [f["project"] for f in client.get("/api/fixes", params={"category": "dependency"}).json()] == ["web"]
    assert [f["project"] for f in client.get("/api/fixes", params={"q": "publickey"}).json()] == ["shop-api"]
    assert [f["project"] for f in client.get("/api/fixes", params={"date_to": "2026-09-01"}).json()] == ["shop-api"]
    assert len(client.get("/api/fixes", params={"project": "web"}).json()) == 1
    detail = client.get(f"/api/fixes/{a['id']}").json()
    assert detail["occurrences"][0]["project"] == "shop-api"
    assert client.get("/api/fixes/999").status_code == 404


def test_search_endpoint(client: TestClient) -> None:
    _post(client)
    hits = client.get("/api/search", params={"q": SSH}).json()
    assert hits[0]["match"] == "exact"


def test_mark_result(client: TestClient) -> None:
    a = _post(client)
    r = client.post(f"/api/fixes/{a['id']}/result", json={"worked": False})
    assert r.status_code == 200 and r.json()["worked"] is False
    assert client.post("/api/fixes/999/result", json={"worked": True}).status_code == 404


def test_projects_timeline_offenders_stats(client: TestClient) -> None:
    _post(client, seen_at="2026-08-01T00:00:00Z")
    _post(client, project="portfolio", seen_at="2026-10-01T00:00:00Z")
    assert {p["project"] for p in client.get("/api/projects").json()} == {"shop-api", "portfolio"}
    tl = client.get("/api/timeline", params={"project": "portfolio"}).json()
    assert tl[0]["kind"] == "repeat"
    assert client.get("/api/repeat-offenders").json()[0]["times_seen"] == 2
    stats = client.get("/api/stats").json()
    assert stats["repeats_caught"] == 1 and stats["time_saved_minutes"] == 15


def test_events_polling(client: TestClient) -> None:
    _post(client)
    _post(client, project="b")
    events = client.get("/api/events", params={"after": 1}).json()
    assert [e["occurrence_id"] for e in events] == [2]


def test_sse_stream_delivers_occurrences(client: TestClient) -> None:
    _post(client)
    with client.stream("GET", "/api/stream", params={"after": 0, "max_seconds": 0}) as r:
        body = "".join(r.iter_text())
    assert r.headers["content-type"].startswith("text/event-stream")
    assert "event: ready" in body and "event: occurrence" in body and '"project":"shop-api"' in body


INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                   "clientInfo": {"name": "pytest", "version": "1"}}}
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def test_mcp_over_http(store: Store) -> None:
    with TestClient(create_app(store), base_url="http://localhost:8000") as c:
        r = c.post("/mcp", headers=MCP_HEADERS, json=INIT)
    assert r.status_code == 200, r.text
    assert "dejafix" in r.text and "search_past_errors" in r.text  # server name + instructions


def test_mcp_rejects_unknown_host_by_default(client: TestClient) -> None:
    # DNS-rebinding protection: only localhost unless DEJAFIX_ALLOWED_HOSTS is set.
    assert client.post("/mcp", headers=MCP_HEADERS, json=INIT).status_code == 421


def test_mcp_allows_configured_public_host(store: Store, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEJAFIX_ALLOWED_HOSTS", "dejafix.example.com")
    with TestClient(create_app(store), base_url="https://dejafix.example.com") as c:
        assert c.post("/mcp", headers=MCP_HEADERS, json=INIT).status_code == 200


def test_spa_fallback_without_build(client: TestClient) -> None:
    r = client.get("/api/nope")
    assert r.status_code == 404


def test_unknown_discovery_paths_are_404_not_html(client: TestClient, tmp_path: object,
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    import dejafix.api as api_mod
    static = Path(str(tmp_path)) / "static"
    static.mkdir()
    (static / "index.html").write_text("<html>dashboard</html>")
    monkeypatch.setattr(api_mod, "STATIC_DIR", static)
    assert client.get("/.well-known/agent-card.json").status_code == 404
    assert client.get("/.well-known/anything").status_code == 404
    assert client.get("/robots.txt").status_code == 404
    assert "dashboard" in client.get("/some/client/route").text  # SPA routes still work
