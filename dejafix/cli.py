"""`dejafix` command-line tool for manual use and seeding.

    dejafix add                       # interactive prompts
    dejafix add -p shop-api -e "..." -f "..."
    dejafix search "permission denied publickey"
    dejafix import fixes.json
    dejafix seed --reset              # demo data
    dejafix serve --port 8000         # API + dashboard + /mcp
Add `--api https://your-host` to talk to a remote DejaFix instead of the local DB.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from . import config


def _http(api: str, method: str, path: str, body: Any = None) -> Any:
    headers = {"Content-Type": "application/json", "User-Agent": "dejafix-cli"}
    token = os.environ.get("DEJAFIX_REMOTE_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(
        api.rstrip("/") + path, method=method,
        data=json.dumps(body).encode() if body is not None else None, headers=headers,
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        raise SystemExit(f"API error {e.code}: {e.read().decode(errors='replace')[:300]}") from e
    except urllib.error.URLError as e:
        raise SystemExit(f"Cannot reach {api}: {e.reason}") from e
    except TimeoutError as e:
        raise SystemExit(f"Cannot reach {api}: timed out") from e


def _ask(label: str, required: bool = True, multiline: bool = False) -> str:
    if multiline:
        print(f"{label} (finish with an empty line):")
        lines: list[str] = []
        while (line := input()) != "":
            lines.append(line)
        value = "\n".join(lines)
    else:
        value = input(f"{label}: ").strip()
    if required and not value:
        raise SystemExit(f"{label} is required")
    return value


def _save(args: argparse.Namespace, payload: dict[str, Any]) -> dict[str, Any]:
    if args.api:
        return _http(args.api, "POST", "/api/fixes", payload)
    from .store import Store
    return Store().save_fix(**{**payload, "tool_context": payload.get("tool_context") or "cli"}).model_dump()


def _auto_sync(args: argparse.Namespace) -> None:
    """After a local save: send it to the dashboard now (the command is about to exit)."""
    if args.api:
        return
    from . import autosync
    from .store import Store
    store = Store()
    if (cfg := autosync.load(store)) is None:
        return
    try:
        if n := autosync.push(store, cfg):
            print(f"Synced {n} to {cfg.url}")
    except SystemExit as e:
        print(f"Saved locally. Not synced yet ({e}); DejaFix tries again after the next save.", file=sys.stderr)


def _configure_auto_sync(args: argparse.Namespace) -> None:
    from . import autosync
    from .store import Store
    store = Store()
    if args.off:
        print("Automatic sync is now off." if autosync.disable(store) else "Automatic sync was not on.")
        return
    if args.status:
        cfg = autosync.load(store)
        if cfg is None:
            print("Automatic sync is off.")
        else:
            print(f"Automatic sync is on: {cfg.url}\nProjects: "
                  + ("ALL" if cfg.projects is None else ", ".join(cfg.projects)))
        return
    if not args.api:
        raise SystemExit("sync needs a server: dejafix --api https://your-dejafix sync --auto --projects a,b")
    projects = [p.strip() for p in (args.projects or "").split(",") if p.strip()]
    if bool(projects) == args.all_projects:
        raise SystemExit("Choose what to send: --projects shop-api,blog  or  --all-projects\n"
                         "Careful: anyone who can open that dashboard can read what you sync "
                         "(a token protects writing, not reading).")
    cfg = autosync.enable(store, args.api, None if args.all_projects else projects)
    print(f"Automatic sync is on: every save in {'ALL projects' if args.all_projects else ', '.join(projects)} "
          f"goes to {cfg.url}\nAnyone who can open that dashboard can read those entries. "
          "Turn off: dejafix sync --off\nRestart open AI chats so they pick it up.")
    _auto_sync(argparse.Namespace(api=None))


def cmd_add(args: argparse.Namespace) -> None:
    payload = {
        "project": args.project or _ask("Project"),
        "error_message": args.error or _ask("Error message", multiline=True),
        "cause": args.cause if args.cause is not None else _ask("Cause", required=False),
        "fix": args.fix or _ask("Fix"),
        "commands": args.commands,
        "tags": args.tags,
        "category": args.category,
    }
    r = _save(args, payload)
    print(r["message"])
    _auto_sync(args)


def cmd_search(args: argparse.Namespace) -> None:
    if args.api:
        qs = urllib.parse.urlencode({k: v for k, v in
                                     {"q": args.query, "project": args.project, "limit": args.limit}.items() if v})
        hits = _http(args.api, "GET", f"/api/search?{qs}")
    else:
        from .store import Store
        hits = [h.model_dump() for h in Store().search(args.query, project=args.project, limit=args.limit)]
    if args.json:
        print(json.dumps(hits, indent=2))
        return
    if not hits:
        print("No past fixes found.")
        return
    for h in hits:
        f = h["fix"]
        print(f"#{f['id']}  [{h['match']}] {f['category']}  seen {f['times_seen']}x  "
              f"in {', '.join(h.get('projects') or [f['project']])}  last {f['last_seen_at'][:10]}")
        print(f"   error: {f['error_message'].splitlines()[0][:110]}")
        if f["cause"]:
            print(f"   cause: {f['cause'][:110]}")
        print(f"   fix:   {f['fix'][:200]}")
        if f.get("commands"):
            for line in f["commands"].splitlines():
                print(f"     $ {line}")
        print()


def _load_import(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("fixes", [])
    if not isinstance(data, list):
        raise SystemExit("Import file must be a JSON list of fixes (or {\"fixes\": [...]})")
    out = []
    for i, item in enumerate(data):
        try:
            out.append({
                "project": item["project"],
                "error_message": item.get("error_message") or item["error"],
                "fix": item["fix"],
                "cause": item.get("cause", ""),
                "commands": item.get("commands"),
                "tags": item.get("tags"),
                "category": item.get("category"),
                "tool_context": item.get("tool_context") or "import",
                "seen_at": item.get("seen_at") or item.get("created_at"),
                "minutes_spent": item.get("minutes_spent"),
                "uid": item.get("uid"),
            })
        except KeyError as e:
            raise SystemExit(f"Item {i}: missing field {e}") from e
    return sorted(out, key=lambda x: x["seen_at"] or "")


def cmd_import(args: argparse.Namespace) -> None:
    items = _load_import(Path(args.file))
    new = repeats = 0
    for item in items:
        r = _save(args, item)
        new += r["is_new"]
        repeats += not r["is_new"]
    print(f"Imported {len(items)} entries: {new} new fixes, {repeats} repeats.")
    _auto_sync(args)


def cmd_import_claude(args: argparse.Namespace) -> None:
    from .importers import claude_code as cc
    projects_dir = Path(args.dir).expanduser() if args.dir else cc.default_projects_dir()
    if not projects_dir.is_dir():
        raise SystemExit(f"No Claude Code history found at {projects_dir}")
    found = cc.scan(projects_dir, since=args.since)
    print(f"Scanned {projects_dir}: {len(found)} fixed error(s) found.")
    for c in found:
        head = cc.headline(c.error_message)[:90]
        print(f"  {c.seen_at[:10]}  {c.project:<20} {head}")
    if not found:
        return
    if args.apply:
        new = repeats = 0
        for c in found:
            r = _save(args, c.to_import())
            new += r["is_new"]
            repeats += not r["is_new"]
        print(f"Imported: {new} new fixes, {repeats} repeats.")
        _auto_sync(args)
    else:
        out = Path(args.out).expanduser()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(cc.to_json(found), encoding="utf-8")
        print(f"\nReview file (already redacted): {out}\n"
              f"Edit or delete entries, then run:  dejafix import \"{out}\"\n"
              f"(or re-run with --apply to import everything directly)")


def cmd_export(args: argparse.Namespace) -> None:
    from .store import Store
    print(json.dumps(Store().export_records(), indent=2))


def cmd_sync(args: argparse.Namespace) -> None:
    """Push local history to a DejaFix server and pull back what is there. Idempotent (uids)."""
    from .store import Store
    if args.auto or args.off or args.status:
        _configure_auto_sync(args)
        return
    if not args.api:
        raise SystemExit("sync needs a server: dejafix --api https://your-dejafix sync")
    store = Store()
    pushed = pulled = 0
    if args.direction in ("push", "both"):
        for rec in store.export_records():
            r = _http(args.api, "POST", "/api/fixes", rec)
            pushed += not r["message"].startswith("Already synced")
    if args.direction in ("pull", "both"):
        for rec in _http(args.api, "GET", "/api/export")["records"]:
            r = store.import_record(rec)
            pulled += not r.message.startswith("Already synced")
    print(f"Sync with {args.api}: pushed {pushed} new occurrence(s), pulled {pulled}.")


def cmd_seed(args: argparse.Namespace) -> None:
    from .demo import seed
    from .store import Store
    store = Store()
    if store.count() and not args.reset:
        raise SystemExit(f"{store.path} already has data. Use --reset to replace it with demo data.")
    n = seed(store, reset=args.reset)
    print(f"Seeded {n} demo entries into {store.path}")


def cmd_stats(args: argparse.Namespace) -> None:
    if args.api:
        s = _http(args.api, "GET", "/api/stats")
    else:
        from .store import Store
        s = Store().stats().model_dump()
    print(f"fixes: {s['total_fixes']}  projects: {s['total_projects']}  repeats caught: {s['repeats_caught']}  "
          f"time saved: ~{s['time_saved_minutes']} min ({s['minutes_per_repeat']} min/repeat assumed)")


def cmd_hook(args: argparse.Namespace) -> None:
    """Claude Code UserPromptSubmit hook: search when the message contains an error (see claude_code.py)."""
    from .claude_code import run_prompt_hook

    def search(text: str) -> list[dict[str, Any]]:
        if args.api:
            return _http(args.api, "GET", "/api/search?" + urllib.parse.urlencode({"q": text[:1500], "limit": 3}))
        from .store import Store
        return [h.model_dump() for h in Store().search(text, limit=3, record=True)]
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    out = run_prompt_hook(sys.stdin.read(), search)
    if out:
        print(out)


def cmd_setup(args: argparse.Namespace) -> None:
    from . import claude_code as cc
    settings = Path(args.settings).expanduser()
    if args.remove:
        print("Automatic search removed." if cc.remove_hook(settings) else "Automatic search was not installed.")
        return
    _, message = cc.connect_mcp(args.api)
    print(message)
    changed = cc.install_hook(settings, args.api)
    print(f"Automatic search {'installed' if changed else 'already installed'} in {settings}")
    print("Restart Claude Code. Every message with an error is now checked in DejaFix first.")


def cmd_digest(args: argparse.Namespace) -> None:
    if args.api:
        d = _http(args.api, "GET", f"/api/digest?days={args.days}")
    else:
        from .digest import build_digest
        from .store import Store
        d = build_digest(Store(), args.days).model_dump()
    print(json.dumps(d, indent=2) if args.json else d["markdown"])


def cmd_serve(args: argparse.Namespace) -> None:
    import uvicorn
    uvicorn.run("dejafix.api:app", host=args.host, port=args.port, reload=args.reload)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="dejafix", description="Memory of every error you have already fixed.")
    p.add_argument("--api", help="Use a remote DejaFix server (e.g. https://dejafix.onrender.com)")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("add", help="Save a fix (prompts for missing fields)")
    a.add_argument("-p", "--project")
    a.add_argument("-e", "--error")
    a.add_argument("-c", "--cause")
    a.add_argument("-f", "--fix")
    a.add_argument("--commands")
    a.add_argument("-t", "--tags", help="comma separated")
    a.add_argument("--category")
    a.set_defaults(func=cmd_add)

    s = sub.add_parser("search", help="Search past fixes")
    s.add_argument("query")
    s.add_argument("-p", "--project")
    s.add_argument("-n", "--limit", type=int, default=5)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_search)

    i = sub.add_parser("import", help="Import fixes from a JSON file")
    i.add_argument("file")
    i.set_defaults(func=cmd_import)

    ic = sub.add_parser("import-claude", help="Backfill fixes from Claude Code session logs (local)")
    ic.add_argument("--dir", help="Claude Code projects folder (default: ~/.claude/projects)")
    ic.add_argument("--since", help="Only errors on/after this ISO date, e.g. 2026-08-01")
    ic.add_argument("--out", default="~/.dejafix/claude-import.json", help="Review file (dry run)")
    ic.add_argument("--apply", action="store_true", help="Import directly instead of writing a review file")
    ic.set_defaults(func=cmd_import_claude)

    sub.add_parser("export", help="Print all history as importable JSON").set_defaults(func=cmd_export)

    sy = sub.add_parser("sync", help="Sync local memory with a DejaFix server (use with --api)")
    sy.add_argument("--direction", choices=["push", "pull", "both"], default="both")
    sy.add_argument("--auto", action="store_true", help="From now on, send every new save to this server")
    sy.add_argument("--projects", help="With --auto: only these projects, comma separated")
    sy.add_argument("--all-projects", action="store_true", help="With --auto: send every project")
    sy.add_argument("--off", action="store_true", help="Turn automatic sync off")
    sy.add_argument("--status", action="store_true", help="Show whether automatic sync is on")
    sy.set_defaults(func=cmd_sync)

    sd = sub.add_parser("seed", help="Fill the DB with demo data")
    sd.add_argument("--reset", action="store_true", help="Delete existing data first")
    sd.set_defaults(func=cmd_seed)

    sub.add_parser("stats", help="Show totals").set_defaults(func=cmd_stats)

    dg = sub.add_parser("digest", help="What broke recently and what kept coming back (Markdown)")
    dg.add_argument("-d", "--days", type=int, default=7)
    dg.add_argument("--json", action="store_true")
    dg.set_defaults(func=cmd_digest)

    st = sub.add_parser("setup", help="Connect an AI client: `dejafix setup claude-code`")
    st.add_argument("client", choices=["claude-code"])
    st.add_argument("--settings", default="~/.claude/settings.json", help="Claude Code settings file")
    st.add_argument("--remove", action="store_true", help="Remove the automatic search")
    st.set_defaults(func=cmd_setup)

    sub.add_parser("hook", help="Internal: used by Claude Code on every message").set_defaults(func=cmd_hook)

    sv = sub.add_parser("serve", help="Run API + dashboard + MCP-over-HTTP")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8000)
    sv.add_argument("--reload", action="store_true")
    sv.set_defaults(func=cmd_serve)
    return p


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles
    args = build_parser().parse_args(argv)
    _ = config  # env is read lazily by Store
    args.func(args)


if __name__ == "__main__":
    main()
