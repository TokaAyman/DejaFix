"""`dejafix sync`: local <-> server, idempotent via occurrence uids."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from dejafix import cli
from dejafix.api import create_app
from dejafix.store import Store

SSH = "git@gitlab.com: Permission denied (publickey).\nfatal: Could not read from remote repository."


@pytest.fixture()
def remote(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Store:
    server_store = Store(tmp_path / "server.db")
    client = TestClient(create_app(server_store))

    def fake_http(api: str, method: str, path: str, body: Any = None) -> Any:
        r = client.request(method, path, json=body)
        assert r.status_code < 400, r.text
        return r.json()
    monkeypatch.setattr(cli, "_http", fake_http)
    return server_store


def test_push_pull_and_idempotent(store: Store, remote: Store, capsys: pytest.CaptureFixture[str]) -> None:
    store.save_fix("laptop-proj", SSH, fix="ssh-add", minutes_spent=40, seen_at="2026-08-01T10:00:00Z")
    remote.save_fix("web-proj", SSH, fix="ssh-add", minutes_spent=3, seen_at="2026-09-01T10:00:00Z")
    remote.save_fix("web-proj", "KeyError: 'DATABASE_URL'", fix=".env", seen_at="2026-09-02T10:00:00Z")

    cli.main(["--api", "https://dejafix.example", "sync"])
    assert "pushed 1 new occurrence(s), pulled 2" in capsys.readouterr().out
    for s in (store, remote):  # both sides now hold the same 3 occurrences
        st = s.stats()
        assert (st.total_fixes, st.total_occurrences, st.repeats_caught) == (2, 3, 1)

    cli.main(["--api", "https://dejafix.example", "sync"])  # second run changes nothing
    assert "pushed 0 new occurrence(s), pulled 0" in capsys.readouterr().out
    assert store.stats().total_occurrences == 3 and remote.stats().total_occurrences == 3
    # measured minutes travel with the records
    assert store.stats().measured_repeats == 1


def test_sync_requires_api(store: Store) -> None:
    with pytest.raises(SystemExit, match="needs a server"):
        cli.main(["sync"])


def test_export_import_roundtrip_keeps_uids(store: Store, tmp_path: Path) -> None:
    store.save_fix("a", SSH, fix="ssh-add", seen_at="2026-08-01T10:00:00Z")
    records = store.export_records()
    other = Store(tmp_path / "other.db")
    for r in records:
        other.import_record(r)
    for r in records:  # importing again is a no-op
        assert other.import_record(r).message.startswith("Already synced")
    assert other.stats().total_occurrences == 1


def test_export_endpoint_needs_token_when_set(store: Store, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEJAFIX_API_TOKEN", "t0k")
    with TestClient(create_app(store)) as c:
        assert c.get("/api/export").status_code == 401
        assert c.get("/api/export", headers={"Authorization": "Bearer t0k"}).status_code == 200
        assert c.get("/api/stats").status_code == 200  # dashboard reads stay public
