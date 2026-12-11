"""Public discovery documents (MCP Server Card, SEP-2127) so registries/indexes can find DejaFix.

- Server Card:  GET /mcp/server-card              (application/mcp-server-card+json)
- AI Catalog:   GET /.well-known/ai-catalog.json  (application/ai-catalog+json)

Schema: https://static.modelcontextprotocol.io/schemas/v1/server-card.schema.json
Both documents are public by design and never contain credentials.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any
from urllib.parse import urlparse

from . import __version__, config

SERVER_NAME = "io.github.TokaAyman/dejafix"
REPO_URL = "https://github.com/TokaAyman/DejaFix"
DESCRIPTION = "Memory of every error you have fixed: search past fixes before debugging, save new ones after."
SUPPORTED_PROTOCOLS = ["2025-06-18", "2025-11-25"]

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET",
    "Access-Control-Allow-Headers": "Content-Type, If-None-Match",
    "Access-Control-Expose-Headers": "ETag",
    "Cache-Control": "public, max-age=3600",
}

assert len(DESCRIPTION) <= 100  # schema limit


def server_card(base_url: str) -> dict[str, Any]:
    remote: dict[str, Any] = {
        "type": "streamable-http",
        "url": f"{base_url}/mcp",
        "supportedProtocolVersions": SUPPORTED_PROTOCOLS,
    }
    if config.accepted_tokens():
        remote["headers"] = [{
            "name": "Authorization",
            "description": "Bearer token set by the server owner (DEJAFIX_API_TOKEN).",
            "isRequired": True,
            "isSecret": True,
            "value": "Bearer {token}",
            "variables": {"token": {"description": "DejaFix API token", "isRequired": True, "isSecret": True}},
        }]
    return {
        "$schema": "https://static.modelcontextprotocol.io/schemas/v1/server-card.schema.json",
        "name": SERVER_NAME,
        "title": "DejaFix",
        "version": __version__,
        "description": DESCRIPTION,
        "websiteUrl": base_url,
        "repository": {"url": REPO_URL, "source": "github"},
        "icons": [{"src": f"{base_url}/favicon.svg", "mimeType": "image/svg+xml", "sizes": ["any"]}],
        "remotes": [remote],
    }


def ai_catalog(base_url: str) -> dict[str, Any]:
    """Domain catalog, served at /.well-known/ard.json and /.well-known/ai-catalog.json.

    ARD (Agentic Resource Discovery, read by the Wellknown index) needs identifier,
    displayName, type and url per entry; the MCP AI Catalog needs identifier, type, url.
    One document satisfies both.
    """
    host = urlparse(base_url).hostname or "localhost"
    return {
        "specVersion": "1.0",
        "entries": [{
            "identifier": f"urn:air:{host}:server:dejafix",
            "displayName": "DejaFix",
            "description": DESCRIPTION,
            "type": "application/mcp-server-card+json",
            "url": f"{base_url}/mcp/server-card",
        }],
    }


def wellknown_manifest(base_url: str) -> dict[str, Any]:
    """Manifest for `POST https://wellknown.network/api/v1/submit` (see docs/wellknown.md)."""
    return {
        "manifest": {
            "name": "DejaFix",
            "kind": "mcp_server",
            "summary": DESCRIPTION,
            "repository": REPO_URL,
            "homepage": base_url,
            "protocols": ["mcp"],
            "endpoints": [{"url": f"{base_url}/mcp", "type": "mcp_streamable_http",
                           "auth": "api_key" if config.accepted_tokens() else "none"}],
            "tags": ["developer-tools", "debugging", "memory", "errors", "claude-code", "mcp"],
            "pricing": {"model": "free"},
            "skills": [
                {"name": "search_past_errors", "description": "Ranked past fixes for an error (exact repeats first)."},
                {"name": "save_fix", "description": "Save a confirmed fix; repeats are detected and counted."},
                {"name": "list_projects", "description": "Projects with fix counts."},
                {"name": "get_project_timeline", "description": "Chronological fixes and repeats for a project."},
                {"name": "get_repeat_offenders", "description": "Errors that keep coming back."},
                {"name": "mark_fix_result", "description": "Feedback so failed fixes rank lower."},
                {"name": "get_weekly_digest", "description": "What broke recently, what kept coming back, suggestions."},
            ],
        }
    }


def encode(doc: dict[str, Any]) -> tuple[bytes, str]:
    """JSON body plus a strong ETag."""
    body = json.dumps(doc, indent=2).encode()
    return body, '"' + hashlib.sha256(body).hexdigest()[:20] + '"'
