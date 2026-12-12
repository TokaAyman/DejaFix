"""All reads/writes of fix history. MCP server, REST API and CLI all call this module."""

from __future__ import annotations

import hashlib
import logging
import math
import re
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

from . import config, semantic
from .categorize import CATEGORIES, categorize
from .db import connect, init_db
from .fingerprint import fingerprint, is_same_error, query_matches_error
from .models import (
    CategoryCount,
    Fix,
    FixDetail,
    Occurrence,
    ProjectSummary,
    RepeatOffender,
    SaveResult,
    SearchHit,
    Stats,
    TimelineEvent,
    WeekBucket,
)
from .redact import redact_with_count

log = logging.getLogger("dejafix.store")

MAX_FIELD_CHARS = 20_000
MAX_MEASURED_MINUTES = 180  # a search older than this is not the same debugging session
RRF_K = 10                     # reciprocal rank fusion constant (small corpus: keep ranks influential)
SEMANTIC_ONLY_TOP = 3          # a fix found only by meaning must be in the top 3 by similarity
SEMANTIC_RELATIVE_FLOOR = 0.8  # ...and within 80% of the best similarity

_STOPWORDS = frozenset(
    "a an and are as at be but by for from has have i in is it its of on or that the this to was "
    "were will with error errors fatal failed fail warning".split()
)


class NotFoundError(LookupError):
    pass


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_tags(tags: str | Iterable[str] | None) -> list[str]:
    if not tags:
        return []
    items = tags.split(",") if isinstance(tags, str) else list(tags)
    seen: list[str] = []
    for t in items:
        t = t.strip().lower()
        if t and t not in seen:
            seen.append(t)
    return seen


def _row_to_fix(row: sqlite3.Row) -> Fix:
    d = dict(row)
    d["tags"] = _parse_tags(d.get("tags"))
    d["worked"] = None if d.get("worked") is None else bool(d["worked"])
    return Fix(**{k: v for k, v in d.items() if k in Fix.model_fields})


class Store:
    def __init__(self, path: Path | str | None = None,
                 embedder: tuple[str, semantic.Embedder] | None | str = "auto") -> None:
        self.path = Path(path) if path else config.db_path()
        init_db(self.path)
        self._embedder = embedder  # "auto" = decide from DEJAFIX_EMBEDDINGS on first use

    @property
    def embedder(self) -> tuple[str, semantic.Embedder] | None:
        if self._embedder == "auto":
            self._embedder = semantic.get_embedder()
        return self._embedder  # type: ignore[return-value]

    def _ensure_embeddings(self, conn: sqlite3.Connection) -> None:
        """Embed fixes that have no vector yet (or whose text changed). Lazy, batched."""
        model, embed = self.embedder  # type: ignore[misc]
        rows = conn.execute(
            "SELECT f.id, f.error_message, f.cause, f.tags, e.text_hash, e.model FROM fixes f "
            "LEFT JOIN embeddings e ON e.fix_id = f.id").fetchall()
        todo = []
        for r in rows:
            text = semantic.fix_text(r["error_message"], r["cause"], r["tags"])
            h = hashlib.sha256(text.encode()).hexdigest()[:16]
            if r["text_hash"] != h or r["model"] != model:
                todo.append((r["id"], text, h))
        for i in range(0, len(todo), 64):
            batch = todo[i:i + 64]
            vectors = embed([t for _, t, _ in batch])
            conn.executemany(
                "INSERT OR REPLACE INTO embeddings (fix_id, model, text_hash, vector) VALUES (?, ?, ?, ?)",
                [(fid, model, h, semantic.pack(v)) for (fid, _, h), v in zip(batch, vectors)])

    def _semantic_ranking(self, conn: sqlite3.Connection, query: str, where_extra: str,
                          params: list[object]) -> list[tuple[sqlite3.Row, float]]:
        """Fixes ordered by embedding similarity to the query (best first)."""
        try:
            self._ensure_embeddings(conn)
            model, embed = self.embedder  # type: ignore[misc]
            qv = embed([semantic.fix_text(query, "")])[0]
            rows = conn.execute(
                f"SELECT f.*, e.vector FROM fixes f JOIN embeddings e ON e.fix_id = f.id "
                f"WHERE e.model = ?{where_extra}", [model, *params]).fetchall()
        except Exception as e:  # noqa: BLE001 - semantic search must never break search
            log.warning("semantic search skipped: %s", e)
            return []
        scored = [(r, semantic.cosine(qv, semantic.unpack(r["vector"]))) for r in rows]
        return sorted(scored, key=lambda x: x[1], reverse=True)

    def _fuse(self, hits: dict[int, SearchHit], sem: list[tuple[sqlite3.Row, float]]) -> None:
        """Hybrid ranking with Reciprocal Rank Fusion (scale-free: BM25 and cosine are not comparable).

        Exact / same-error matches keep their fixed top scores. Keyword hits are re-ranked by
        combining their keyword rank with their meaning rank. A fix found only by meaning is added
        if it is in the top SEMANTIC_ONLY_TOP and reasonably close to the best similarity.
        """
        if not sem:
            return
        text = sorted((h for h in hits.values() if h.match == "text"), key=lambda h: h.score, reverse=True)
        text_rank = {h.fix.id: i for i, h in enumerate(text)}
        sem_rank = {r["id"]: i for i, (r, _) in enumerate(sem)}
        best = sem[0][1]

        def rrf(fid: int) -> float:
            s = 1 / (RRF_K + sem_rank[fid]) if fid in sem_rank else 0.0
            return s + (1 / (RRF_K + text_rank[fid]) if fid in text_rank else 0.0)

        for h in text:
            h.score = round(100 * rrf(h.fix.id), 4)
        for i, (r, sim) in enumerate(sem[:SEMANTIC_ONLY_TOP]):
            if r["id"] not in hits and sim >= SEMANTIC_RELATIVE_FLOOR * best and sim > 0:
                hits[r["id"]] = SearchHit(fix=_row_to_fix(r), score=round(100 * rrf(r["id"]), 4), match="semantic")

    # ------------------------------------------------------------------ write

    def save_fix(
        self,
        project: str,
        error_message: str,
        fix: str,
        cause: str = "",
        commands: str | None = None,
        tags: str | Iterable[str] | None = None,
        category: str | None = None,
        tool_context: str | None = None,
        seen_at: str | None = None,
        minutes_spent: float | None = None,
        uid: str | None = None,
        saved_by: str | None = None,
        repeat_of: int | None = None,
    ) -> SaveResult:
        """Save a fix. `repeat_of` is the id of the past fix the caller reused: the AI often rewords
        the error, so this links the repeat even when the text alone would not match."""
        if uid:  # sync: this exact occurrence is already here -> no-op
            done = self._existing_occurrence(uid)
            if done is not None:
                return done
        project = (project or "").strip()
        if not project:
            raise ValueError("project is required")
        if not (error_message or "").strip():
            raise ValueError("error_message is required")
        if not (fix or "").strip():
            raise ValueError("fix is required")

        redacted = 0
        fields: dict[str, str | None] = {}
        for name, value in (
            ("error_message", error_message),
            ("cause", cause or ""),
            ("fix", fix),
            ("commands", commands),
        ):
            if value is None:
                fields[name] = None
                continue
            clean, n = redact_with_count(value.strip()[:MAX_FIELD_CHARS])
            fields[name] = clean
            redacted += n

        err = fields["error_message"] or ""
        fp = fingerprint(err)
        cat = (category or "").strip().lower()
        if cat not in CATEGORIES:
            cat = categorize(err, fields["cause"] or "")
        tag_list = _parse_tags(tags)
        when = seen_at or utcnow()
        client = tool_context or config.default_client()

        with connect(self.path) as conn:
            existing = conn.execute(
                "SELECT * FROM fixes WHERE error_fingerprint = ?", (fp,)
            ).fetchone()
            if existing is None and repeat_of is not None:
                existing = conn.execute("SELECT * FROM fixes WHERE id = ?", (repeat_of,)).fetchone()
            existing = existing or self._find_near(conn, err)
            if existing is None:
                cap = config.max_fixes()
                if cap and conn.execute("SELECT COUNT(*) FROM fixes").fetchone()[0] >= cap:
                    raise ValueError(f"This DejaFix instance is full ({cap} fixes, demo safety limit).")
                cur = conn.execute(
                    """INSERT INTO fixes (project, error_message, error_fingerprint, category, cause,
                           fix, commands, tags, tool_context, created_at, last_seen_at, times_seen)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                    (project, err, fp, cat, fields["cause"], fields["fix"], fields["commands"],
                     ",".join(tag_list), client, when, when),
                )
                fix_id = int(cur.lastrowid or 0)
                times_seen, is_new = 1, True
            else:
                fix_id = int(existing["id"])
                times_seen = int(existing["times_seen"]) + 1
                is_new = False
                merged_tags = _parse_tags(_parse_tags(existing["tags"]) + tag_list)
                # Latest confirmed fix wins; keep old values when new ones are empty.
                conn.execute(
                    """UPDATE fixes SET times_seen = ?, last_seen_at = MAX(last_seen_at, ?),
                           fix = ?, cause = ?, commands = ?, tags = ?
                       WHERE id = ?""",
                    (times_seen, when, fields["fix"] or existing["fix"],
                     fields["cause"] or existing["cause"],
                     fields["commands"] or existing["commands"],
                     ",".join(merged_tags), fix_id),
                )
            # Time-to-fix: explicit, or measured from the AI's earlier search for this error.
            search_id = None
            if minutes_spent is None and seen_at is None:
                search_id, minutes_spent = self._measure_from_search(conn, err, fp, fix_id, when)
            minutes = (round(float(minutes_spent), 1)
                       if minutes_spent is not None and 0 <= float(minutes_spent) <= MAX_MEASURED_MINUTES else None)
            cur = conn.execute(
                "INSERT INTO occurrences (fix_id, project, seen_at, tool_context, minutes_to_fix, uid, saved_by) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (fix_id, project, when, client, minutes, uid or uuid.uuid4().hex, saved_by),
            )
            if search_id is not None:
                conn.execute("UPDATE searches SET occurrence_id = ? WHERE id = ?", (cur.lastrowid, search_id))
            if is_new and minutes is not None:
                conn.execute("UPDATE fixes SET original_minutes = ? WHERE id = ?", (minutes, fix_id))
            original = None if is_new else existing["original_minutes"]

        if is_new:
            msg = f"Saved new fix #{fix_id} for project '{project}'."
            if minutes is not None:
                msg += f" Took {minutes:g} min to fix."
        else:
            msg = (f"Repeat error: fix #{fix_id} has now been seen {times_seen} times "
                   f"(first fixed in '{existing['project']}').")
            if minutes is not None and original is not None:
                msg += f" Fixed in {minutes:g} min this time vs {original:g} min originally."
        if redacted:
            msg += f" Redacted {redacted} secret(s) before saving."
        log.info("save_fix project=%s id=%s new=%s seen=%s redacted=%s minutes=%s",
                 project, fix_id, is_new, times_seen, redacted, minutes)
        return SaveResult(id=fix_id, is_new=is_new, times_seen=times_seen, fingerprint=fp,
                          category=cat, redacted_secrets=redacted, message=msg, minutes_to_fix=minutes)

    def _existing_occurrence(self, uid: str) -> SaveResult | None:
        with connect(self.path) as conn:
            r = conn.execute(
                "SELECT f.id, f.times_seen, f.error_fingerprint, f.category FROM occurrences o "
                "JOIN fixes f ON f.id = o.fix_id WHERE o.uid = ?", (uid,)).fetchone()
        if r is None:
            return None
        return SaveResult(id=r["id"], is_new=False, times_seen=r["times_seen"], fingerprint=r["error_fingerprint"],
                          category=r["category"], redacted_secrets=0, message=f"Already synced (fix #{r['id']}).")

    def export_records(self) -> list[dict[str, object]]:
        """Every occurrence with its fix data, oldest first: the unit of sync/backup (has a stable uid)."""
        with connect(self.path) as conn:
            rows = conn.execute(
                """SELECT o.uid, o.project, o.seen_at, o.tool_context, o.minutes_to_fix, o.saved_by,
                          f.error_message, f.cause, f.fix, f.commands, f.tags, f.category
                   FROM occurrences o JOIN fixes f ON f.id = o.fix_id ORDER BY o.seen_at, o.id""").fetchall()
        return [{"uid": r["uid"], "project": r["project"], "error_message": r["error_message"], "cause": r["cause"],
                 "fix": r["fix"], "commands": r["commands"], "tags": _parse_tags(r["tags"]),
                 "category": r["category"], "seen_at": r["seen_at"], "tool_context": r["tool_context"],
                 "minutes_spent": r["minutes_to_fix"], "saved_by": r["saved_by"]} for r in rows]

    def fix_projects_by_uid(self) -> dict[str, set[str]]:
        """Occurrence uid -> every project (lower case) that shares its fix text."""
        with connect(self.path) as conn:
            rows = conn.execute("SELECT o.uid, p.project FROM occurrences o "
                                "JOIN occurrences p ON p.fix_id = o.fix_id").fetchall()
        out: dict[str, set[str]] = {}
        for r in rows:
            out.setdefault(r["uid"], set()).add(r["project"].lower())
        return out

    def import_record(self, rec: dict[str, object]) -> SaveResult:
        return self.save_fix(
            project=str(rec["project"]), error_message=str(rec["error_message"]), fix=str(rec["fix"]),
            cause=str(rec.get("cause") or ""), commands=rec.get("commands"),  # type: ignore[arg-type]
            tags=rec.get("tags"), category=rec.get("category"),  # type: ignore[arg-type]
            tool_context=rec.get("tool_context"), seen_at=rec.get("seen_at"),  # type: ignore[arg-type]
            minutes_spent=rec.get("minutes_spent"), uid=rec.get("uid"),  # type: ignore[arg-type]
            saved_by=rec.get("saved_by"))  # type: ignore[arg-type]

    def _measure_from_search(self, conn: sqlite3.Connection, err: str, fp: str, fix_id: int,
                             when: str) -> tuple[int | None, float | None]:
        """Find the AI's most recent unconsumed search for this error; minutes since then."""
        since = (datetime.fromisoformat(when.replace("Z", "+00:00"))
                 - timedelta(minutes=MAX_MEASURED_MINUTES)).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows = conn.execute(
            "SELECT * FROM searches WHERE occurrence_id IS NULL AND searched_at >= ? AND searched_at <= ? "
            "ORDER BY searched_at DESC LIMIT 20", (since, when)).fetchall()
        for r in rows:
            if (r["query_fp"] == fp or r["top_fix_id"] == fix_id and r["match"] in ("exact", "near")
                    or query_matches_error(r["query"], err)):
                start = datetime.fromisoformat(r["searched_at"].replace("Z", "+00:00"))
                end = datetime.fromisoformat(when.replace("Z", "+00:00"))
                return int(r["id"]), max(0.0, (end - start).total_seconds() / 60)
        return None, None

    def mark_fix_result(self, fix_id: int, worked: bool) -> Fix:
        col = "worked_count" if worked else "failed_count"
        with connect(self.path) as conn:
            cur = conn.execute(
                f"UPDATE fixes SET worked = ?, {col} = {col} + 1 WHERE id = ?",
                (1 if worked else 0, fix_id),
            )
            if cur.rowcount == 0:
                raise NotFoundError(f"No fix with id {fix_id}")
            row = conn.execute("SELECT * FROM fixes WHERE id = ?", (fix_id,)).fetchone()
        log.info("mark_fix_result id=%s worked=%s", fix_id, worked)
        return _row_to_fix(row)

    def reset(self) -> None:
        """Delete all history (used by the demo seeder)."""
        with connect(self.path) as conn:
            conn.execute("DELETE FROM occurrences")
            conn.execute("DELETE FROM fixes")
            conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('fixes', 'occurrences')")
        log.info("reset database %s", self.path)

    def count(self) -> int:
        with connect(self.path) as conn:
            return int(conn.execute("SELECT COUNT(*) FROM fixes").fetchone()[0])

    # ------------------------------------------------------------------- read

    def get_fix(self, fix_id: int) -> FixDetail:
        with connect(self.path) as conn:
            row = conn.execute("SELECT * FROM fixes WHERE id = ?", (fix_id,)).fetchone()
            if row is None:
                raise NotFoundError(f"No fix with id {fix_id}")
            occ = conn.execute(
                "SELECT * FROM occurrences WHERE fix_id = ? ORDER BY seen_at, id", (fix_id,)
            ).fetchall()
        occurrences = [Occurrence(**dict(o)) for o in occ]
        projects = list(dict.fromkeys(o.project for o in occurrences))
        return FixDetail(**_row_to_fix(row).model_dump(), occurrences=occurrences, projects=projects)

    @staticmethod
    def _fts_query(text: str) -> str | None:
        tokens = [t for t in dict.fromkeys(re.findall(r"[a-z][a-z0-9_]+", text.lower()))
                  if t not in _STOPWORDS][:32]
        return " OR ".join(f'"{t}"' for t in tokens) or None

    def _near_candidates(self, conn: sqlite3.Connection, err: str, where_extra: str = "",
                         params: list[object] | None = None, for_search: bool = False) -> list[sqlite3.Row]:
        """Fixes whose error text is a near-duplicate of `err` (see fingerprint.is_same_error).

        for_search=True also accepts `err` being an excerpt of the stored error.
        """
        same = query_matches_error if for_search else is_same_error
        q = self._fts_query(err)
        if not q:
            return []
        rows = conn.execute(
            f"""SELECT f.* FROM fixes_fts JOIN fixes f ON f.id = fixes_fts.rowid
                WHERE fixes_fts MATCH ?{where_extra} ORDER BY bm25(fixes_fts, 10.0, 0, 0, 0, 0) LIMIT 10""",
            [f"error_message : ({q})", *(params or [])],
        ).fetchall()
        return [r for r in rows if same(err, r["error_message"])]

    def _find_near(self, conn: sqlite3.Connection, err: str) -> sqlite3.Row | None:
        found = self._near_candidates(conn, err)
        return found[0] if found else None

    def _projects_for(self, conn: sqlite3.Connection, ids: list[int]) -> dict[int, list[str]]:
        if not ids:
            return {}
        marks = ",".join("?" * len(ids))
        rows = conn.execute(
            f"SELECT fix_id, project, MIN(seen_at) AS first FROM occurrences "
            f"WHERE fix_id IN ({marks}) GROUP BY fix_id, project ORDER BY first",
            ids,
        ).fetchall()
        out: dict[int, list[str]] = {}
        for r in rows:
            out.setdefault(r["fix_id"], []).append(r["project"])
        return out

    def search(self, query: str, project: str | None = None, limit: int = 5,
               category: str | None = None, record: bool = False) -> list[SearchHit]:
        """Exact fingerprint match first, then FTS5/BM25 ranked by feedback and frequency."""
        query = (query or "").strip()
        limit = max(1, min(limit, 100))
        if not query:
            return []
        clean_query, _ = redact_with_count(query)
        fp = fingerprint(clean_query)
        match_expr = self._fts_query(clean_query)

        filters, params = [], []
        if project:
            filters.append("(f.project = ? OR f.id IN (SELECT fix_id FROM occurrences WHERE project = ?))")
            params += [project, project]
        if category:
            filters.append("f.category = ?")
            params.append(category)
        where_extra = (" AND " + " AND ".join(filters)) if filters else ""

        hits: dict[int, SearchHit] = {}
        with connect(self.path) as conn:
            exact = conn.execute(
                f"SELECT f.* FROM fixes f WHERE f.error_fingerprint = ?{where_extra}", [fp, *params]
            ).fetchone()
            if exact:
                hits[exact["id"]] = SearchHit(fix=_row_to_fix(exact), score=1000.0, match="exact")
            for near in self._near_candidates(conn, clean_query, where_extra, params, for_search=True):
                if near["id"] not in hits:
                    hits[near["id"]] = SearchHit(fix=_row_to_fix(near), score=900.0, match="near")

            if match_expr:
                rows = conn.execute(
                    f"""SELECT f.*, bm25(fixes_fts, 10.0, 3.0, 2.0, 4.0, 1.0) AS rank
                        FROM fixes_fts JOIN fixes f ON f.id = fixes_fts.rowid
                        WHERE fixes_fts MATCH ?{where_extra}
                        ORDER BY rank LIMIT ?""",
                    [match_expr, *params, limit * 5],
                ).fetchall()
                for r in rows:
                    if r["id"] in hits:
                        continue
                    # bm25() is "lower is better"; negate and floor so tiny corpora
                    # (where IDF clamps near zero) can't flip the sign of the boosts.
                    relevance = max(-float(r["rank"]), 0.0) + 0.01
                    feedback = (1 + r["worked_count"]) / (1 + r["failed_count"] * 2)
                    feedback = min(2.0, max(0.25, feedback))
                    frequency = 1 + 0.15 * math.log(max(1, r["times_seen"]))
                    hits[r["id"]] = SearchHit(fix=_row_to_fix(r), score=round(relevance * feedback * frequency, 4),
                                              match="text")

            if self.embedder is not None:  # optional: same meaning, different words
                self._fuse(hits, self._semantic_ranking(conn, clean_query, where_extra, params))

            ranked = sorted(hits.values(), key=lambda h: h.score, reverse=True)[:limit]
            projects = self._projects_for(conn, [h.fix.id for h in ranked])
            if record:  # the AI's search starts the clock for measuring time-to-fix
                top = ranked[0] if ranked else None
                conn.execute(
                    "INSERT INTO searches (query, query_fp, project, searched_at, top_fix_id, match) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (clean_query[:4000], fp, project, utcnow(),
                     top.fix.id if top else None, top.match if top else None))
        for h in ranked:
            h.projects = projects.get(h.fix.id, [h.fix.project])
        log.info("search q=%r project=%s hits=%d", query[:80], project, len(ranked))
        return ranked

    def list_fixes(self, project: str | None = None, q: str | None = None, category: str | None = None,
                   date_from: str | None = None, date_to: str | None = None,
                   limit: int = 50, offset: int = 0) -> list[Fix]:
        if q:
            hits = self.search(q, project=project, limit=limit + offset, category=category)
            fixes = [h.fix for h in hits]
            if date_from:
                fixes = [f for f in fixes if f.last_seen_at >= date_from]
            if date_to:
                fixes = [f for f in fixes if f.created_at <= date_to]
            return fixes[offset:offset + limit]
        sql, params = "SELECT * FROM fixes f WHERE 1=1", []
        if project:
            sql += " AND (f.project = ? OR f.id IN (SELECT fix_id FROM occurrences WHERE project = ?))"
            params += [project, project]
        if category:
            sql += " AND f.category = ?"
            params.append(category)
        if date_from:
            sql += " AND f.last_seen_at >= ?"
            params.append(date_from)
        if date_to:
            sql += " AND f.created_at <= ?"
            params.append(date_to)
        sql += " ORDER BY f.last_seen_at DESC, f.id DESC LIMIT ? OFFSET ?"
        params += [max(1, min(limit, 500)), max(0, offset)]
        with connect(self.path) as conn:
            return [_row_to_fix(r) for r in conn.execute(sql, params).fetchall()]

    def recent(self, limit: int = 10) -> list[Fix]:
        return self.list_fixes(limit=limit)

    def list_projects(self) -> list[ProjectSummary]:
        with connect(self.path) as conn:
            rows = conn.execute(
                """SELECT o.project,
                          COUNT(DISTINCT o.fix_id) AS fix_count,
                          COUNT(*) AS occurrence_count,
                          COUNT(DISTINCT CASE WHEN f.project <> o.project THEN o.fix_id END) AS repeats_from_elsewhere,
                          MAX(o.seen_at) AS last_activity
                   FROM occurrences o JOIN fixes f ON f.id = o.fix_id
                   GROUP BY o.project ORDER BY last_activity DESC"""
            ).fetchall()
        return [ProjectSummary(**dict(r)) for r in rows]

    def timeline(self, project: str | None = None, limit: int = 500,
                 after_id: int | None = None) -> list[TimelineEvent]:
        sql = """
            WITH ranked AS (
                SELECT o.*, ROW_NUMBER() OVER (PARTITION BY o.fix_id ORDER BY o.seen_at, o.id) AS n
                FROM occurrences o
            )
            SELECT r.id AS occurrence_id, r.seen_at, r.project,
                   CASE WHEN r.n = 1 THEN 'new' ELSE 'repeat' END AS kind,
                   f.id AS fix_id, f.project AS origin_project, f.error_message, f.category,
                   f.cause, f.fix, f.times_seen, r.saved_by
            FROM ranked r JOIN fixes f ON f.id = r.fix_id
        """
        params: list[object] = []
        conds = []
        if project:
            conds.append("r.project = ?")
            params.append(project)
        if after_id is not None:
            conds.append("r.id > ?")
            params.append(after_id)
        if conds:
            sql += " WHERE " + " AND ".join(conds)
        sql += " ORDER BY r.seen_at DESC, r.id DESC LIMIT ?"
        params.append(max(1, min(limit, 2000)))
        with connect(self.path) as conn:
            rows = conn.execute(sql, params).fetchall()
        return [TimelineEvent(**dict(r)) for r in rows]

    def events_after(self, occurrence_id: int, limit: int = 50) -> list[TimelineEvent]:
        """Occurrences newer than occurrence_id, oldest first (for the live feed)."""
        events = self.timeline(limit=limit, after_id=occurrence_id)
        return sorted(events, key=lambda e: e.occurrence_id)

    def latest_occurrence_id(self) -> int:
        with connect(self.path) as conn:
            return int(conn.execute("SELECT COALESCE(MAX(id), 0) FROM occurrences").fetchone()[0])

    def repeat_offenders(self, limit: int = 10) -> list[RepeatOffender]:
        with connect(self.path) as conn:
            rows = conn.execute(
                """SELECT f.id AS fix_id, f.error_message, f.category, f.fix, f.times_seen,
                          MIN(o.seen_at) AS first_seen, MAX(o.seen_at) AS last_seen
                   FROM fixes f JOIN occurrences o ON o.fix_id = f.id
                   WHERE f.times_seen > 1
                   GROUP BY f.id ORDER BY f.times_seen DESC, last_seen DESC LIMIT ?""",
                (max(1, min(limit, 100)),),
            ).fetchall()
            projects = self._projects_for(conn, [r["fix_id"] for r in rows])
        return [RepeatOffender(**dict(r), projects=projects.get(r["fix_id"], [])) for r in rows]

    @staticmethod
    def _measured_savings(conn: sqlite3.Connection, first_occ: set[int],
                          since: str | None = None) -> tuple[int, float]:
        """(repeats with a measured time, minutes saved on them): original time minus reuse time."""
        sql = ("SELECT o.id, o.minutes_to_fix, f.original_minutes FROM occurrences o "
               "JOIN fixes f ON f.id = o.fix_id "
               "WHERE o.minutes_to_fix IS NOT NULL AND f.original_minutes IS NOT NULL")
        params: list[object] = []
        if since:
            sql += " AND o.seen_at >= ?"
            params.append(since)
        n, saved = 0, 0.0
        for r in conn.execute(sql, params).fetchall():
            if r["id"] in first_occ:
                continue
            n += 1
            saved += max(0.0, r["original_minutes"] - r["minutes_to_fix"])
        return n, saved

    def stats(self, now: datetime | None = None) -> Stats:
        now = now or datetime.now(timezone.utc)
        week_ago = (now - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
        with connect(self.path) as conn:
            total_fixes = conn.execute("SELECT COUNT(*) FROM fixes").fetchone()[0]
            total_occ = conn.execute("SELECT COUNT(*) FROM occurrences").fetchone()[0]
            total_projects = conn.execute("SELECT COUNT(DISTINCT project) FROM occurrences").fetchone()[0]
            new_week = conn.execute("SELECT COUNT(*) FROM fixes WHERE created_at >= ?", (week_ago,)).fetchone()[0]
            occ_week = conn.execute("SELECT COUNT(*) FROM occurrences WHERE seen_at >= ?", (week_ago,)).fetchone()[0]
            cats = conn.execute(
                "SELECT category, COUNT(*) AS count FROM fixes GROUP BY category ORDER BY count DESC"
            ).fetchall()
            first_occ = {r[0] for r in conn.execute(
                "SELECT MIN(id) FROM occurrences GROUP BY fix_id").fetchall()}
            occ_rows = conn.execute("SELECT id, seen_at FROM occurrences").fetchall()
            measured = self._measured_savings(conn, first_occ)

        # Weekly buckets for the last 16 weeks (Monday start).
        monday = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        starts = [monday - timedelta(weeks=i) for i in range(15, -1, -1)]
        buckets = {s.strftime("%Y-%m-%d"): [0, 0] for s in starts}
        for r in occ_rows:
            try:
                seen = datetime.fromisoformat(r["seen_at"].replace("Z", "+00:00"))
            except ValueError:
                continue
            ws = (seen - timedelta(days=seen.weekday())).strftime("%Y-%m-%d")
            if ws in buckets:
                buckets[ws][0 if r["id"] in first_occ else 1] += 1

        repeats = total_occ - total_fixes
        mpr = config.minutes_per_repeat()
        n_measured, saved_measured = measured
        return Stats(
            total_fixes=total_fixes,
            total_projects=total_projects,
            total_occurrences=total_occ,
            repeats_caught=repeats,
            fixes_this_week=new_week,
            repeats_this_week=max(0, occ_week - new_week),
            minutes_per_repeat=mpr,
            time_saved_minutes=round(saved_measured + (repeats - n_measured) * mpr),
            measured_repeats=n_measured,
            measured_saved_minutes=round(saved_measured, 1),
            top_categories=[CategoryCount(category=r["category"], count=r["count"]) for r in cats],
            weekly=[WeekBucket(week_start=k, new=v[0], repeats=v[1]) for k, v in buckets.items()],
        )
