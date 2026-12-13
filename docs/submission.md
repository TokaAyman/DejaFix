# Submission kit (lablab.ai Agent Stack 48)

Track: **Tools & Toolkits for AI Agents**. Internal deadline: **Sun Dec 13, 4 PM Cairo**.

## Files to upload

- Video: `demo_dejafix_FINAL_my_voice.mp4` (2:37; the form accepts MP4 or MOV, under 5 minutes, up to 300 MB)
- Slides: `DejaFix-slides.pdf`
- Cover image: `docs/cover.png` (16:9)

## Links

- Repo: https://github.com/TokaAyman/DejaFix
- Demo: https://dejafix.onrender.com (MCP endpoint: https://dejafix.onrender.com/mcp)
- Server card: https://dejafix.onrender.com/mcp/server-card
- Wellknown listing: https://wellknown.network/agents/dejafix (live, **verified owner**)
- Cover image: `docs/cover.png`

## Project page fields

**Title:** DejaFix

**Short description:** Never fix the same error twice. DejaFix is an MCP server that gives your AI coding assistant a memory of every error you have already fixed, in all your projects. It finds the old fix first and saves new ones by itself.

**Long description:**

Developers fix the same setup errors again and again: SSH keys, CORS, busy ports, missing environment variables. Months later, in another project, the same error comes back and nobody remembers the fix. AI assistants don't remember it either.

DejaFix is an MCP server with a live dashboard. Your AI assistant searches your past fixes before it starts debugging, and saves the cause, the fix and the exact commands after you confirm it worked. You don't write anything down.

Features:
- Smart matching: the same error is recognised even if the project, path or port is different.
- Learns what works: fixes that failed go lower in the results.
- One memory for all your chatbots on the same computer, across all projects.
- Automatic sync: choose your projects once, and new fixes appear on your online dashboard.
- Use it from claude.ai on the web or phone with a connector.
- Secret protection: common passwords, tokens and keys are removed before saving.
- Live dashboard: repeated errors, project history, search, time saved, dark and light mode.
- Weekly digest: what kept breaking, ready to share.
- Claude Code history import: start with fixes you already made.
- Team mode: each member has a named key, and the dashboard shows who saved each fix.
- Local or online: keep everything on your computer, or run it on a server.

Tested with Claude Code and claude.ai. It uses the MCP standard, so other MCP clients can connect too.

Built with Python, the MCP SDK, FastAPI, SQLite full-text search, React, TypeScript and Docker. Open source (MIT), 129 automated tests, listed on Wellknown with a verified owner. The demo uses fictional data.

Next: personal and team accounts with login, private dashboards, and automatic sync in both directions.

**Use case:** A developer starts a new project, `git push` fails with
`Permission denied (publickey)`. Instead of 40 minutes of searching, the assistant finds the fix they
used three months earlier in another project, applies it, and logs the repeat. Over time the dashboard
shows which errors keep costing time, and the team can fix the root cause (e.g. onboarding docs).

**Technical architecture:**
Python MCP server (official MCP SDK 2.x, `MCPServer`) exposing 7 typed tools (incl. a weekly digest), resources and a prompt,
over stdio (local) and streamable HTTP (`/mcp`, remote). A shared Store module redacts secrets,
normalises and fingerprints errors (SHA-256 of normalised text plus a measured token-overlap
near-duplicate fallback), dedupes into `fixes` + `occurrences` tables in SQLite, and ranks search
with FTS5/BM25 boosted by recurrence and fix feedback. FastAPI serves the REST API, a Server-Sent
Events live stream, an MCP Server Card (SEP-2127) and the React/Vite/TypeScript/Tailwind dashboard
from one Docker container on Render. Time-to-fix is measured from search to save; sync is idempotent
via occurrence ids; team tokens attribute saves; an optional local embedding model (fastembed) is fused
with BM25 by Reciprocal Rank Fusion (local only). 129 pytest tests.

**Integrations:** Model Context Protocol (stdio + streamable HTTP), Claude Code,
claude.ai custom connectors, Wellknown (listed, verified owner), MCP Server
Card (SEP-2127), SQLite FTS5, FastAPI, React, Docker, Render.

**Tags:** MCP, AI agents, developer tools, memory, Claude, Claude Code, debugging, Wellknown, FastAPI,
SQLite, React, developer productivity.

## 5-bullet pitch

1. **Problem:** developers re-debug the same errors (SSH keys, CORS, ports, env vars) in every new
   project; chat memory can't search a structured, cross-project fix history.
2. **Solution:** DejaFix, an MCP server your AI assistant uses by itself: search past fixes before
   debugging, save the fix after solving. No manual logging.
3. **Smart repeats:** errors are normalised, fingerprinted and fuzzy-matched, so the same error from a
   different project, path or port is caught as a repeat and the proven fix is reused first.
4. **Safe and open:** secrets are redacted before storage, local-first SQLite you own, works with any
   MCP client over stdio or HTTP (tested with Claude Code and claude.ai).
5. **Visible, measured value:** a live dashboard with repeats caught, time saved (timed per fix; demo example:
   "45 min → 3 min"), repeat offenders and a weekly digest. Deployed, tested (129 tests), verified on Wellknown.
