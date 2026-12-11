"""Weekly digest: what broke in the last N days, what kept coming back, and what to do about it."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from . import config
from .db import connect
from .models import Digest, DigestItem
from .store import Store

_ISO = "%Y-%m-%dT%H:%M:%SZ"


def _headline(error: str, limit: int = 110) -> str:
    lines = [l.strip() for l in error.splitlines() if l.strip()]
    if not lines:
        return ""
    pick = lines[-1] if lines[0].lower().startswith("traceback") else lines[0]
    return pick if len(pick) <= limit else pick[: limit - 1] + "…"


def build_digest(store: Store, days: int = 7, now: datetime | None = None) -> Digest:
    now = now or datetime.now(timezone.utc)
    start = (now - timedelta(days=days)).strftime(_ISO)
    with connect(store.path) as conn:
        rows = conn.execute(
            """SELECT o.id, o.fix_id, o.project, o.seen_at, f.error_message, f.category, f.fix,
                      f.times_seen, f.created_at,
                      (SELECT MIN(o2.id) FROM occurrences o2 WHERE o2.fix_id = o.fix_id) AS first_occ
               FROM occurrences o JOIN fixes f ON f.id = o.fix_id
               WHERE o.seen_at >= ? ORDER BY o.seen_at""",
            (start,),
        ).fetchall()
        first_occ = {r[0] for r in conn.execute("SELECT MIN(id) FROM occurrences GROUP BY fix_id").fetchall()}
        n_measured, saved_measured = Store._measured_savings(conn, first_occ, since=start)

    per_fix: dict[int, list] = defaultdict(list)
    for r in rows:
        per_fix[r["fix_id"]].append(r)
    projects_of: dict[int, list[str]] = {
        fid: list(dict.fromkeys(r["project"] for r in rs)) for fid, rs in per_fix.items()}

    def item(fid: int) -> DigestItem:
        r = per_fix[fid][0]
        return DigestItem(fix_id=fid, error_headline=_headline(r["error_message"]), category=r["category"],
                          fix=r["fix"][:240], times_in_period=len(per_fix[fid]), times_total=r["times_seen"],
                          projects=projects_of[fid])

    new_ids = [fid for fid, rs in per_fix.items() if any(r["id"] == r["first_occ"] for r in rs)]
    repeat_events = [r for r in rows if r["id"] != r["first_occ"]]
    repeat_counts = Counter(r["fix_id"] for r in repeat_events)
    top_repeats = [item(fid) for fid, _ in repeat_counts.most_common(5)]
    mpr = config.minutes_per_repeat()

    suggestions: list[str] = []
    chronic = sorted((it for it in top_repeats if it.times_total >= 3), key=lambda it: -it.times_total)
    for it in chronic[:2]:
        if it.times_total >= 3:
            suggestions.append(
                f"'{it.error_headline[:60]}' has now happened {it.times_total} times. Fix the root cause once "
                f"(setup script, onboarding doc or template) instead of re-applying the fix.")
    cats = Counter(per_fix[fid][0]["category"] for fid in per_fix)
    if cats:
        cat, n = cats.most_common(1)[0]
        if n >= 2:
            suggestions.append(f"Most errors this period were '{cat}' ({n}). Worth a checklist for new projects.")
    if not rows:
        suggestions.append("Quiet period: no errors logged.")

    d = Digest(
        days=days, period_start=start, period_end=now.strftime(_ISO),
        errors_logged=len(rows), new_fixes=len(new_ids), repeats_caught=len(repeat_events),
        time_saved_minutes=round(saved_measured + (len(repeat_events) - n_measured) * mpr), minutes_per_repeat=mpr,
        active_projects=list(dict.fromkeys(r["project"] for r in rows)),
        top_repeats=top_repeats, new_this_period=[item(fid) for fid in new_ids][:5],
        suggestions=suggestions[:4], markdown="",
    )
    d.markdown = to_markdown(d)
    return d


def to_markdown(d: Digest) -> str:
    saved = f"{d.time_saved_minutes / 60:.1f} h" if d.time_saved_minutes >= 60 else f"{d.time_saved_minutes} min"
    out = [
        f"## DejaFix digest: last {d.days} days ({d.period_start[:10]} → {d.period_end[:10]})",
        "",
        f"- **{d.errors_logged}** errors logged in **{len(d.active_projects)}** project(s)"
        + (f": {', '.join(d.active_projects)}" if d.active_projects else ""),
        f"- **{d.new_fixes}** new fixes, **{d.repeats_caught}** repeats caught "
        f"(≈ {saved} saved: measured where timed, {d.minutes_per_repeat} min assumed otherwise)",
    ]
    if d.top_repeats:
        out += ["", "### Kept coming back"]
        out += [f"- `{i.error_headline}` ({i.times_in_period}× this period, {i.times_total}× total; "
                f"{', '.join(i.projects)}): {i.fix[:140]}" for i in d.top_repeats]
    if d.new_this_period:
        out += ["", "### Newly solved"]
        out += [f"- `{i.error_headline}` ({i.projects[0]}): {i.fix[:140]}" for i in d.new_this_period]
    if d.suggestions:
        out += ["", "### Suggestions"] + [f"- {s}" for s in d.suggestions]
    return "\n".join(out) + "\n"
