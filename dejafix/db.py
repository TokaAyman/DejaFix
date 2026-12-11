"""SQLite schema and connection helper. One file, FTS5 full-text index."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS fixes (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    project           TEXT    NOT NULL,
    error_message     TEXT    NOT NULL,
    error_fingerprint TEXT    NOT NULL UNIQUE,
    category          TEXT    NOT NULL DEFAULT 'other',
    cause             TEXT    NOT NULL DEFAULT '',
    fix               TEXT    NOT NULL,
    commands          TEXT,
    tags              TEXT    NOT NULL DEFAULT '',
    tool_context      TEXT,
    created_at        TEXT    NOT NULL,
    last_seen_at      TEXT    NOT NULL,
    times_seen        INTEGER NOT NULL DEFAULT 1,
    worked            INTEGER,              -- NULL = unknown, 1 = worked, 0 = did not
    worked_count      INTEGER NOT NULL DEFAULT 0,
    failed_count      INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_fixes_project   ON fixes(project);
CREATE INDEX IF NOT EXISTS idx_fixes_last_seen ON fixes(last_seen_at);

CREATE TABLE IF NOT EXISTS occurrences (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    fix_id       INTEGER NOT NULL REFERENCES fixes(id) ON DELETE CASCADE,
    project      TEXT    NOT NULL,
    seen_at      TEXT    NOT NULL,
    tool_context TEXT
);

CREATE INDEX IF NOT EXISTS idx_occ_fix     ON occurrences(fix_id);
CREATE INDEX IF NOT EXISTS idx_occ_project ON occurrences(project);

-- External-content FTS5 index kept in sync by triggers.
CREATE VIRTUAL TABLE IF NOT EXISTS fixes_fts USING fts5(
    error_message, cause, fix, tags, project,
    content='fixes', content_rowid='id',
    tokenize='porter unicode61'
);

CREATE TRIGGER IF NOT EXISTS fixes_ai AFTER INSERT ON fixes BEGIN
    INSERT INTO fixes_fts(rowid, error_message, cause, fix, tags, project)
    VALUES (new.id, new.error_message, new.cause, new.fix, new.tags, new.project);
END;

CREATE TRIGGER IF NOT EXISTS fixes_ad AFTER DELETE ON fixes BEGIN
    INSERT INTO fixes_fts(fixes_fts, rowid, error_message, cause, fix, tags, project)
    VALUES ('delete', old.id, old.error_message, old.cause, old.fix, old.tags, old.project);
END;

CREATE TRIGGER IF NOT EXISTS fixes_au AFTER UPDATE ON fixes BEGIN
    INSERT INTO fixes_fts(fixes_fts, rowid, error_message, cause, fix, tags, project)
    VALUES ('delete', old.id, old.error_message, old.cause, old.fix, old.tags, old.project);
    INSERT INTO fixes_fts(rowid, error_message, cause, fix, tags, project)
    VALUES (new.id, new.error_message, new.cause, new.fix, new.tags, new.project);
END;
"""


def init_db(path: Path | str) -> None:
    path = Path(path)
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as conn:
        conn.executescript(SCHEMA)


@contextmanager
def connect(path: Path | str) -> Iterator[sqlite3.Connection]:
    """Short-lived connection per operation: safe across threads and processes."""
    conn = sqlite3.connect(str(path), timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")  # lets MCP server + API read/write concurrently
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
