# Submission kit (lablab.ai Agent Stack 48)

Track: **Tools & Toolkits for AI Agents**. Internal deadline: **Sun Dec 13, 4 PM Cairo**.

## Files to upload

- Video: MP4 or MOV, under 5 minutes, up to 300 MB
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

**Short description (one line):** DejaFix gives your AI coding assistant a memory of every error you have
already fixed, so you never solve the same problem twice.

**Long description:**
Developers re-debug the same setup errors (SSH keys, protected branches, CORS, port conflicts, missing
env vars) in project after project, because nothing remembers the fix. DejaFix is an MCP server plus a
live dashboard. Any MCP-capable assistant (Claude Code, Claude Desktop, claude.ai, Antigravity, Cursor)
automatically searches your fix history before debugging and saves the root cause, fix and exact
commands once an error is solved. Errors are normalised and fingerprinted, so the same error from a
different project, path or port is recognised as a repeat and the old fix is reused. Secrets are
redacted before anything is stored. The dashboard shows repeat offenders, project timelines, ranked
search and a live feed of fixes as the AI saves them.

Beyond the core: DejaFix measures time saved (the AI's search starts a clock, the save stops it:
in the demo example, "first fix 45 min, with DejaFix 3 min"), produces a weekly "what kept breaking" digest, can start full by
importing fixed errors from your Claude Code history, supports small teams with named tokens ("fixed by
Alice") and automatically syncs the projects you choose from local memory to a dashboard. It is listed and owner-verified on Wellknown. An
experimental, local-only semantic search finds fixes described in different words without any API key.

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

**Integrations:** Model Context Protocol (stdio + streamable HTTP), Claude Code, Claude Desktop,
claude.ai custom connectors, Google Antigravity, Cursor, Wellknown (listed, verified owner), MCP Server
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
   MCP client (Claude Code, Desktop, claude.ai, Antigravity, Cursor) over stdio or HTTP.
5. **Visible, measured value:** a live dashboard with repeats caught, time saved (timed per fix; demo example:
   "45 min → 3 min"), repeat offenders and a weekly digest. Deployed, tested (129 tests), verified on Wellknown.

## 3-minute demo video script

| Time | Screen | Say |
|---|---|---|
| 0:00-0:20 | Terminal: the SSH error | "This is `Permission denied (publickey)`. I've fixed it in three projects, months apart, and re-debugged it from scratch every time. My AI assistant doesn't remember either." |
| 0:20-0:40 | Dashboard top | "DejaFix gives your AI assistant a memory of every error you've already fixed. This is demo data, a fictional developer across five projects: 17 repeats caught, and about 6 hours saved. These are example numbers. With real use, DejaFix times each fix by itself." |
| 0:40-0:55 | Repeat offenders → SSH 4× | "The same GitLab SSH error, four projects. That's the pattern DejaFix is built for." |
| 0:55-1:35 | Claude Code in a new project | Paste the error. "I didn't ask it to: Claude calls `search_past_errors` first, finds my fix from shop-api, with the exact commands." Say "that worked". "Now it calls `save_fix` on its own." |
| 1:35-1:55 | Dashboard, no refresh | "And the dashboard updates live: 'Déjà vu! Repeat caught', count goes to five, time saved goes up." |
| 1:55-2:15 | Fix drawer | "Every fix keeps the root cause, the commands to copy, and every project where it happened. It also shows the time for each fix. In this example, the first fix took 45 minutes, and reusing it took 3." |
| 2:15-2:30 | Digest card + search | "The weekly digest tells me what keeps breaking, ready to paste in a standup. Search ranks exact repeats first, and secrets like tokens are redacted before anything is stored." |
| 2:30-2:50 | Architecture diagram (README) | "It's an MCP server, so it works in Claude Code, Claude Desktop, claude.ai, Antigravity and Cursor, locally over stdio or remotely over HTTP, with a SQLite database you own." |
| 2:50-3:00 | Logo + URL | "DejaFix: never solve the same problem twice. Live at dejafix.onrender.com." |
