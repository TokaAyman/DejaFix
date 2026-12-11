"""Settings read from environment variables (no config files, 12-factor style)."""

from __future__ import annotations

import os
from pathlib import Path


def db_path() -> Path:
    # Default lives in the home folder, NOT the current directory: MCP clients start the
    # server inside each project, and a per-project DB would defeat cross-project memory.
    return Path(os.environ.get("DEJAFIX_DB") or "~/.dejafix/dejafix.db").expanduser()


def minutes_per_repeat() -> int:
    try:
        return int(os.environ.get("DEJAFIX_MINUTES_PER_REPEAT", "15"))
    except ValueError:
        return 15


def embeddings_mode() -> str:
    return os.environ.get("DEJAFIX_EMBEDDINGS", "").strip().lower()


def default_client() -> str | None:
    return os.environ.get("DEJAFIX_CLIENT") or None


def seed_on_start() -> bool:
    return os.environ.get("DEJAFIX_SEED_ON_START", "0").strip() in ("1", "true", "yes")


def allowed_hosts() -> list[str]:
    raw = os.environ.get("DEJAFIX_ALLOWED_HOSTS", "")
    return [h.strip() for h in raw.split(",") if h.strip()]
