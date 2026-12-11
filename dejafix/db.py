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

-- Searches made by the AI (search_past_errors), used to measure time-to-fix.
CREATE TABLE IF NOT EXISTS searches (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    query         TEXT    NOT NULL,
    query_fp      TEXT    NOT NULL,
    project       TEXT,
    searched_at   TEXT    NOT NULL,
    top_fix_id    INTEGER,
    match         TEXT,                 -- exact | near | text | NULL (nothing found)
    occurrence_id INTEGER               -- set once a save_fix consumed this search
);
CREATE INDEX IF NOT EXISTS idx_searches_time ON searches(searched_at);

-- Optional semantic search: one vector per fix (DEJAFIX_EMBEDDINGS=local).
CREATE TABLE IF NOT EXISTS embeddings (
    fix_id    INTEGER PRIMARY KEY REFERENCES fixes(id) ON DELETE CASCADE,
    model     TEXT NOT NULL,
    text_hash TEXT NOT NULL,
    vector    BLOB NOT NULL
);
"""

# Columns added after the first release: (table, column, definition). Applied to old databases.
MIGRATIONS = [
    ("fixes", "original_minutes", "REAL"),        # measured time to fix it the first time
    ("occurrences", "minutes_to_fix", "REAL"),    # measured time for this occurrence
    ("occurrences", "uid", "TEXT"),               # global id, makes sync idempotent
    ("occurrences", "saved_by", "TEXT"),          # team mode: who saved this occurrence
]


def _migrate(conn: sqlite3.Connection) -> None:
    for table, column, definition in MIGRATIONS:
        cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    conn.execute("UPDATE occurrences SET uid = lower(hex(randomblob(16))) WHERE uid IS NULL")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_occ_uid ON occurrences(uid)")


def init_db(path: Path | str) -> None:
    path = Path(path)
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as conn:
        had_fts = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'fixes_fts'").fetchone() is not None
        conn.executescript(SCHEMA)
        _migrate(conn)
        if not had_fts:
            # Index created on a DB that may already hold rows (e.g. restored/imported file): build it.
            conn.execute("INSERT INTO fixes_fts(fixes_fts) VALUES ('rebuild')")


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
