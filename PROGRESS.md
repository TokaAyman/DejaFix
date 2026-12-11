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

- **M3** Dashboard (`dashboard/`, React 19 + Vite 8 + TS + Tailwind 4) built into `dejafix/static`:
  stat tiles, weekly activity chart, live feed (SSE + polling fallback + toast), explorer
  (search with highlights / project timeline), repeat offenders, categories, fix drawer
  (copy buttons, occurrences, worked/failed feedback), connect card, dark mode, mobile layout.
  Verified in headless Edge (desktop light/dark, 390px mobile, search -> drawer -> live save).

- **M4** **Live: https://dejafix.onrender.com** (Render free; card added for verification only). Verified remotely: dashboard, /health, server card, MCP tools over HTTPS, SSE through the proxy. Dockerfile (multi-stage, 62 MB RAM at runtime), render.yaml
  (Render free, Docker), seed-on-start for the ephemeral disk, optional `DEJAFIX_API_TOKEN`
  (writes + /mcp), `DEJAFIX_MAX_FIXES` demo cap, Render hostname auto-allowed, MCP Server Card
  (SEP-2127) at `/mcp/server-card` + `/.well-known/ai-catalog.json`. docs/deploy.md, docs/wellknown.md.
  Container verified locally. 68 tests passing.

- **M5** README (problem, Mermaid architecture, quick start, connect configs for Claude Code /
  Desktop / claude.ai / Antigravity, CLAUDE.md snippet, tools, CLI, API, config, limitations,
  future work, built-with-AI), `integrations/` (CLAUDE.md, AGENTS.md, optional Stop hook + tests),
  docs/judges-qa.md, docs/submission.md (project page fields, 5-bullet pitch, 3-min video script),
  scripts/demo_flow.md, screenshots from the live site, docs/cover.png. 74 tests passing.
  claude.ai custom connector to the live /mcp verified by the author.

- **M6** (future work, Dec 11-12): `dejafix import-claude` (backfill from Claude Code logs, review step),
  weekly digest (MCP tool, API, CLI, dashboard card), measured time saved (search starts the clock,
  save_fix stops it; schema migration), `dejafix sync` (idempotent via occurrence uids), team mode
  (`DEJAFIX_TEAM_TOKENS`, attribution), optional semantic search (local embeddings + RRF, verified with
  fastembed bge-small: 5/5 vs 4/5 on a 5-question sample), MCP Registry `server.json`. 109 tests.

## Next
- User: publish to the MCP Registry (docs/mcp-registry.md).
- User: record the 3-minute video (docs/submission.md), submit on lablab before Sun Dec 13, 4 PM Cairo.
- Wellknown: DONE. https://wellknown.network/agents/dejafix, live, verified owner (Dec 11).
- M6 (optional): Claude Code session-log importer, local embeddings, weekly digest.

## Hackathon constraints (Agent Stack 48, track: Tools & Toolkits for AI Agents)
- **Internal deadline: Sun Dec 13, 4 PM Cairo** (site says 5 PM / 6 PM in different places).
- Submit: public GitHub repo, working demo URL, recorded demo video, cover image, project page
  (description, technical architecture, use case, integrations, tags).
- Demo + committed data must be fictional (no author personal data). Demo dev persona: "sam".
- No secrets in git (.env ignored, .env.example shipped). Nothing that games the community vote.

## Blockers / open questions
- Wellknown: ARD catalog `/.well-known/ard.json`, claim proof route, submit manifest added; no DejaFix
  record existed on Dec 11 (search). Prize criteria not published on their docs.

## Notes
- mcp SDK 2.x: `FastMCP` was renamed to `MCPServer` (`from mcp.server import MCPServer`).
- Dedupe: exact fingerprint, else near-match (token overlap >= 0.95 & Jaccard >= 0.5, or Jaccard >= 0.85).
- Default DB is `~/.dejafix/dejafix.db` (not `./`): MCP clients start the server in each project
  folder, a per-project DB would break cross-project memory. Demo uses `demo.db` (gitignored).
- Local run: `DEJAFIX_DB=demo.db dejafix serve` -> http://127.0.0.1:8000 (API, /mcp, dashboard).
- `/mcp` only accepts localhost Host headers unless `DEJAFIX_ALLOWED_HOSTS` is set (DNS-rebinding guard).
