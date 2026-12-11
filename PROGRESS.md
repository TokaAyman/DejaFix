# DejaFix progress

## Done
- **M0** Scaffold, venv, SQLite schema (fixes, occurrences, FTS5 + triggers), fingerprinting,
  secret redaction, categoriser, shared `Store` (save/dedupe/search/timeline/stats). 33 tests passing.

## Next
- M1: MCP server (`MCPServer` from mcp v2), 6 tools + `dejafix://recent` resource, stdio, Inspector check.

## Blockers / open questions
- Hackathon page is JS-rendered; need the official rules/Wellknown prize text from the user.

## Notes
- mcp SDK 2.x: `FastMCP` was renamed to `MCPServer` (`from mcp.server import MCPServer`).
- Dedupe is global by fingerprint (cross-project); each save adds an `occurrences` row.
