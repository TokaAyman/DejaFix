# DejaFix progress

## Done
- **M0** Scaffold, SQLite schema (fixes, occurrences, FTS5 + triggers), fingerprinting,
  secret redaction, categoriser, shared `Store`.
- **M1** MCP server (`dejafix/mcp_server.py`): 6 tools, `dejafix://recent` + `dejafix://fix/{id}`
  resources, `debug_with_memory` prompt, server `instructions` (search-before / save-after).
  Verified in MCP Inspector and registered in Claude Code (`claude mcp add ... --scope user`).
- **M2** REST API (`dejafix/api.py`) incl. SSE live stream + polling fallback, MCP over HTTP at `/mcp`
  (same process), demo seed (35 entries, 6 projects, 18 unique fixes), CLI
  (`dejafix add|search|import|export|seed|stats|serve`). Fuzzy near-duplicate detection added
  after the realistic demo data showed exact hashing alone misses repeats. 61 tests passing.

## Next
- M3: Dashboard (React + Vite + TS + Tailwind) built into `dejafix/static`.

## Blockers / open questions
- Hackathon page is JS-rendered; need the official rules/Wellknown prize text from the user.

## Notes
- mcp SDK 2.x: `FastMCP` was renamed to `MCPServer` (`from mcp.server import MCPServer`).
- Dedupe: exact fingerprint, else near-match (token overlap >= 0.95 & Jaccard >= 0.5, or Jaccard >= 0.85).
- Default DB is `~/.dejafix/dejafix.db` (not `./`): MCP clients start the server in each project
  folder, a per-project DB would break cross-project memory. Demo uses `demo.db` (gitignored).
- Local run: `DEJAFIX_DB=demo.db dejafix serve` -> http://127.0.0.1:8000 (API, /mcp, dashboard).
- `/mcp` only accepts localhost Host headers unless `DEJAFIX_ALLOWED_HOSTS` is set (DNS-rebinding guard).
