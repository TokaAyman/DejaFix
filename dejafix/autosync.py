"""Automatic sync: after every save, send the new entries of chosen projects to a DejaFix dashboard.

Turned on once with `dejafix --api <url> sync --auto --projects a,b`. The choice is stored in `sync.json`
next to the database, so every local client (Claude Code, an editor, the CLI) follows it without extra setup.
The local memory stays the source of truth: if the server is asleep or was wiped, the next run catches up.
Only the projects the user picked are sent, because a dashboard can usually be read by anyone with its link.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from .store import Store

log = logging.getLogger("dejafix.autosync")

RETRY_SECONDS = (5, 15, 30, 60)  # a free host needs about a minute to wake up


@dataclass
class SyncConfig:
    url: str
    projects: list[str] | None  # None = every project (explicit choice)

    def includes(self, project: str) -> bool:
        return self.projects is None or project.strip().lower() in {p.lower() for p in self.projects}


def config_path(store: Store) -> Path:
    return Path(store.path).parent / "sync.json"


def load(store: Store) -> SyncConfig | None:
    try:
        data = json.loads(config_path(store).read_text(encoding="utf-8"))
        projects = data["projects"]
        if projects is not None and not isinstance(projects, list):
            raise ValueError("projects must be a list or null")
        return SyncConfig(str(data["url"]), projects)
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError) as e:
        log.warning("auto-sync is off: cannot read %s (%s)", config_path(store), e)
        return None


def enable(store: Store, url: str, projects: list[str] | None) -> SyncConfig:
    cfg = SyncConfig(url.rstrip("/"), projects)
    config_path(store).write_text(json.dumps(asdict(cfg), indent=2) + "\n", encoding="utf-8")
    return cfg


def disable(store: Store) -> bool:
    path = config_path(store)
    existed = path.exists()
    path.unlink(missing_ok=True)
    return existed


def shareable(store: Store, cfg: SyncConfig) -> list[dict[str, object]]:
    """Entries that may be sent. Repeats share one text (error, cause, fix), so an error that also happened
    in a project the user did not choose stays local: its text may come from that private project."""
    shared_by = store.fix_projects_by_uid()
    return [r for r in store.export_records() if all(cfg.includes(p) for p in shared_by[str(r["uid"])])]


def push(store: Store, cfg: SyncConfig) -> int:
    """Send the shareable entries the server does not have yet. Returns how many were sent."""
    from . import cli  # late import: the CLI imports this module

    wanted = shareable(store, cfg)
    if not wanted:
        return 0
    there = {r["uid"] for r in cli._http(cfg.url, "GET", "/api/export")["records"]}
    missing = [r for r in wanted if r["uid"] not in there]
    for rec in missing:
        cli._http(cfg.url, "POST", "/api/fixes", rec)
    return len(missing)


class _Worker:
    """One background thread per database; saves that arrive while it is busy trigger one more round."""

    def __init__(self, store: Store) -> None:
        self.store = store
        self.wake = threading.Event()
        threading.Thread(target=self._loop, name="dejafix-autosync", daemon=True).start()

    def _loop(self) -> None:
        while True:
            self.wake.wait()
            self.wake.clear()
            for delay in (*RETRY_SECONDS, None):
                cfg = load(self.store)  # re-read: the user may have turned it off meanwhile
                if cfg is None:
                    break
                try:
                    n = push(self.store, cfg)
                    log.info("auto-sync: sent %d entr%s to %s", n, "y" if n == 1 else "ies", cfg.url)
                    break
                except (Exception, SystemExit) as e:  # noqa: BLE001 - SystemExit: the CLI's HTTP helper
                    log.warning("auto-sync failed (%s)%s", e, f", retry in {delay}s" if delay else "; will catch up later")
                    if delay is not None:
                        time.sleep(delay)


_workers: dict[str, _Worker] = {}
_lock = threading.Lock()


def trigger(store: Store, project: str | None = None, fix_id: int | None = None) -> str | None:
    """Sync in the background. Returns the dashboard URL, or None when there is nothing to send.

    Never blocks or raises: saving locally must work without a network."""
    cfg = load(store)
    if cfg is None or (project is not None and not cfg.includes(project)):
        return None
    if fix_id is not None and not all(cfg.includes(p) for p in store.get_fix(fix_id).projects):
        log.info("auto-sync: fix #%s stays local, it was also seen in a project that is not synced", fix_id)
        return None
    with _lock:
        worker = _workers.get(str(store.path))
        if worker is None:
            worker = _workers[str(store.path)] = _Worker(store)
    worker.wake.set()
    return cfg.url
