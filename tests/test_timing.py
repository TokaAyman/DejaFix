"""Measured time-to-fix: search starts the clock, save_fix stops it."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import anyio
from mcp import Client

from dejafix.db import connect
from dejafix.fingerprint import fingerprint
from dejafix.mcp_server import build_server
from dejafix.store import Store

SSH = "git@gitlab.com: Permission denied (publickey).\nfatal: Could not read from remote repository."


def _age_last_search(store: Store, minutes: float) -> None:
    ts = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with connect(store.path) as conn:
        conn.execute("UPDATE searches SET searched_at = ? WHERE id = (SELECT MAX(id) FROM searches)", (ts,))


def test_first_fix_and_reuse_are_measured(store: Store) -> None:
    # First time: nothing found, 40 minutes of debugging, then save.
    assert store.search(SSH, record=True) == []
    _age_last_search(store, 40)
    first = store.save_fix("shop-api", SSH, fix="ssh-add", cause="agent empty")
    assert first.minutes_to_fix is not None and 39.5 <= first.minutes_to_fix <= 40.5
    assert "Took 40 min" in first.message

    # Months later: found immediately, fixed in 3 minutes.
    hits = store.search(SSH.split("\n")[0], record=True)
    assert hits and hits[0].match in ("exact", "near")
    _age_last_search(store, 3)
    again = store.save_fix("portfolio", SSH, fix="ssh-add")
    assert again.minutes_to_fix is not None and 2.5 <= again.minutes_to_fix <= 3.5
    assert "vs 40 min originally" in again.message

    s = store.stats()
    assert s.measured_repeats == 1
    assert 36.5 <= s.measured_saved_minutes <= 37.5
    assert s.time_saved_minutes == round(s.measured_saved_minutes)  # no unmeasured repeats

    detail = store.get_fix(first.id)
    assert detail.original_minutes == first.minutes_to_fix
    assert [o.minutes_to_fix is not None for o in detail.occurrences] == [True, True]


def test_search_is_consumed_once_and_unrelated_saves_unmeasured(store: Store) -> None:
    store.search(SSH, record=True)
    _age_last_search(store, 10)
    assert store.save_fix("a", "KeyError: 'DATABASE_URL'", fix=".env").minutes_to_fix is None  # different error
    assert store.save_fix("a", SSH, fix="ssh-add").minutes_to_fix is not None
    assert store.save_fix("b", SSH, fix="ssh-add").minutes_to_fix is None  # search already used


def test_explicit_minutes_and_unmeasured_fall_back_to_assumption(store: Store) -> None:
    store.save_fix("a", SSH, fix="ssh-add", minutes_spent=30, seen_at="2026-08-01T00:00:00Z")
    store.save_fix("b", SSH, fix="ssh-add", minutes_spent=5, seen_at="2026-09-01T00:00:00Z")
    store.save_fix("c", SSH, fix="ssh-add", seen_at="2026-10-01T00:00:00Z")  # unmeasured repeat
    s = store.stats()
    assert (s.measured_repeats, s.measured_saved_minutes) == (1, 25)
    assert s.time_saved_minutes == 25 + 15
    assert store.save_fix("d", "x happened here", fix="y", minutes_spent=9999).minutes_to_fix is None  # absurd


def test_dashboard_searches_do_not_start_the_clock(store: Store) -> None:
    store.search(SSH)  # record defaults to False (dashboard / CLI)
    with connect(store.path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM searches").fetchone()[0] == 0


def test_mcp_search_then_save_is_measured(store: Store) -> None:
    async def go() -> Any:
        async with Client(build_server(store)) as c:
            await c.call_tool("search_past_errors", {"query": SSH})
            return await c.call_tool("save_fix", {"project": "p", "error_message": SSH, "cause": "c", "fix": "ssh-add"})
    r = anyio.run(go)
    assert r.structured_content["minutes_to_fix"] is not None


def test_old_database_is_migrated(tmp_path: Path) -> None:
    db = tmp_path / "old.db"
    conn = sqlite3.connect(db)
    conn.executescript("""
        CREATE TABLE fixes (id INTEGER PRIMARY KEY AUTOINCREMENT, project TEXT NOT NULL, error_message TEXT NOT NULL,
          error_fingerprint TEXT NOT NULL UNIQUE, category TEXT NOT NULL DEFAULT 'other', cause TEXT NOT NULL DEFAULT '',
          fix TEXT NOT NULL, commands TEXT, tags TEXT NOT NULL DEFAULT '', tool_context TEXT, created_at TEXT NOT NULL,
          last_seen_at TEXT NOT NULL, times_seen INTEGER NOT NULL DEFAULT 1, worked INTEGER,
          worked_count INTEGER NOT NULL DEFAULT 0, failed_count INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE occurrences (id INTEGER PRIMARY KEY AUTOINCREMENT, fix_id INTEGER NOT NULL, project TEXT NOT NULL,
          seen_at TEXT NOT NULL, tool_context TEXT);
        INSERT INTO fixes (project, error_message, error_fingerprint, fix, created_at, last_seen_at)
          VALUES ('old', 'boom happened', 'FP', 'restart', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z');
        INSERT INTO occurrences (fix_id, project, seen_at) VALUES (1, 'old', '2026-01-01T00:00:00Z');
    """.replace("FP", fingerprint("boom happened")))
    conn.close()
    store = Store(db)  # runs migrations
    assert store.get_fix(1).original_minutes is None
    assert store.save_fix("new", "boom happened", fix="restart", minutes_spent=4).times_seen == 2
