# DejaFix progress

## Done
- **M0** Scaffold, venv, SQLite schema (fixes, occurrences, FTS5 + triggers), fingerprinting,
  secret redaction, categoriser, shared `Store` (save/dedupe/search/timeline/stats).
- **M1** MCP server (`dejafix/mcp_server.py`): 6 tools, `dejafix://recent` + `dejafix://fix/{id}`
  resources, `debug_with_memory` prompt, server `instructions` telling the AI to search-before /
  save-after. Verified over real stdio subprocess. 42 tests passing.

## Next
- User: verify with MCP Inspector + real Claude Code session (commands in chat / README).
- M2: REST API (FastAPI), seed script, CLI (`dejafix add|search|import`).

## Blockers / open questions
- Hackathon page is JS-rendered; need the official rules/Wellknown prize text from the user.

## Notes
- mcp SDK 2.x: `FastMCP` was renamed to `MCPServer` (`from mcp.server import MCPServer`).
- Dedupe is global by fingerprint (cross-project); each save adds an `occurrences` row.
- Default DB is `~/.dejafix/dejafix.db` (not `./`), because MCP clients start the server in each
  project folder and a per-project DB would break cross-project memory.
