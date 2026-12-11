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
    if config.api_token():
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
    host = urlparse(base_url).hostname or "localhost"
    return {
        "specVersion": "1.0",
        "entries": [{
            "identifier": f"urn:air:{host}:mcp:dejafix",
            "type": "application/mcp-server-card+json",
            "url": f"{base_url}/mcp/server-card",
        }],
    }


def encode(doc: dict[str, Any]) -> tuple[bytes, str]:
    """JSON body plus a strong ETag."""
    body = json.dumps(doc, indent=2).encode()
    return body, '"' + hashlib.sha256(body).hexdigest()[:20] + '"'
