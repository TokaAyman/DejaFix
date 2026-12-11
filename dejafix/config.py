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
    hosts = [h.strip() for h in raw.split(",") if h.strip()]
    # Hosts inject the service's public hostname; accept it automatically.
    for var in ("RENDER_EXTERNAL_HOSTNAME", "RAILWAY_PUBLIC_DOMAIN"):
        platform_host = os.environ.get(var, "").strip()
        if platform_host and platform_host not in hosts and hosts != ["*"]:
            hosts.append(platform_host)
    return hosts


def public_url() -> str | None:
    """Public base URL (no trailing slash) for discovery documents, if known."""
    url = os.environ.get("DEJAFIX_PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL") or ""
    if not url and os.environ.get("RAILWAY_PUBLIC_DOMAIN"):
        url = f"https://{os.environ['RAILWAY_PUBLIC_DOMAIN']}"
    return url.rstrip("/") or None


def api_token() -> str | None:
    """Optional shared secret. When set, writes and /mcp require `Authorization: Bearer <token>`."""
    return os.environ.get("DEJAFIX_API_TOKEN") or None


def team_tokens() -> dict[str, str]:
    """Named tokens for team mode: DEJAFIX_TEAM_TOKENS="alice:tok1,bob:tok2" -> {token: name}."""
    out: dict[str, str] = {}
    for part in os.environ.get("DEJAFIX_TEAM_TOKENS", "").split(","):
        name, sep, token = part.strip().partition(":")
        if sep and name.strip() and token.strip():
            out[token.strip()] = name.strip()
    return out


def accepted_tokens() -> dict[str, str | None]:
    """Every token the server accepts -> the user name it identifies (None for the shared token)."""
    tokens: dict[str, str | None] = dict(team_tokens())
    if api_token():
        tokens.setdefault(api_token() or "", None)
    return tokens


def wellknown_verify() -> str | None:
    """Public claim token for wellknown.network (served at /.well-known/wellknown-verify.txt)."""
    return (os.environ.get("DEJAFIX_WELLKNOWN_VERIFY") or "").strip() or None


def max_fixes() -> int:
    """Safety cap for public demos (0 = unlimited)."""
    try:
        return int(os.environ.get("DEJAFIX_MAX_FIXES", "0"))
    except ValueError:
        return 0
