<h1 align="center"><img src="docs/banner.svg" width="100%" alt="DejaFix"></h1>

<p align="center"><b>Give your AI coding assistant a memory of every error you have already fixed,<br>so you never solve the same problem twice.</b></p>

<p align="center">
  <a href="https://wellknown.network/agents/dejafix"><img src="https://wellknown.network/agents/dejafix/badge.svg" alt="Wellknown: live"></a>
  <img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license">
  <img src="https://img.shields.io/badge/tests-129%20passing-brightgreen" alt="129 tests passing">
</p>

<p align="center">
  <a href="https://dejafix.onrender.com"><b>Live demo</b></a> ·
  <a href="https://dejafix.onrender.com/mcp/server-card">MCP server card</a> ·
  <a href="#connect-your-ai">Connect your AI</a> ·
  <a href="https://wellknown.network/agents/dejafix">Wellknown listing</a> ·
  <a href="docs/judges-qa.md">Q&amp;A</a>
</p>

![DejaFix dashboard](docs/screenshots/dashboard-dark.png)

> **Live demo:** https://dejafix.onrender.com
> (free hosting: the first visit after 15 idle minutes takes ~50 s to wake up). Demo data is fictional.

## The problem

You hit `git@gitlab.com: Permission denied (publickey)` in one project, spend 40 minutes fixing it,
and forget. Three months later, a new project, same error, same 40 minutes. Chat memory in Claude or
ChatGPT does not keep a **structured, searchable, cross-project** history of fixes, and nobody keeps a
spreadsheet of errors by hand.

## The solution

DejaFix is an **MCP server + dashboard** sharing one SQLite database. Your AI assistant uses it
**automatically**:

1. **Before debugging**, the assistant calls `search_past_errors`. A match? It reuses your old fix
   and tells you which project it came from.
2. **After a fix is confirmed** (you say it worked, or the command succeeds), it calls `save_fix` with the
   project, error, root cause, fix and commands. If you just move on, it asks once: *"Did this solve your
   error?"* and saves only if you agree.
3. The same error coming back (even with different paths, ports, repo names or extra lines) is
   recognised as a **repeat**, not a duplicate, which powers the "repeat offenders" view.

You never type errors in by hand. The rules ship inside the MCP server's `instructions`, with a
`CLAUDE.md` / `AGENTS.md` snippet and an optional Claude Code hook as backup.

| | |
|---|---|
| ![search](docs/screenshots/search.png) | ![fix detail](docs/screenshots/fix-drawer.png) |
| Paste an error, get the fix you already found | Full error, cause, fix, copyable commands, every occurrence |

## Highlights

### Core

- **Built on the MCP standard**: used and tested with **Claude Code** and **claude.ai** (custom connector). Setup for
  Claude Desktop, Antigravity and Cursor is included below; they use the same standard but were not tested one by one.
  Local **stdio** *and* remote **streamable HTTP** at `/mcp`. 7 tools, a resource and a prompt.
- **One memory for all your chatbots**: every assistant on your computer uses the same local database, so a fix saved
  from one is found by the others. On a phone or tablet, the claude.ai connector saves to the server and shows on its
  dashboard.
- **Automatic capture**: the server's instructions tell the AI to search before debugging and save after
  fixing, backed by a `CLAUDE.md` / `AGENTS.md` snippet and an optional Claude Code hook. No manual logging.
- **Repeat detection**: errors are normalised (paths, line numbers, hashes, UUIDs, timestamps, ports,
  usernames, repo URLs stripped) and fingerprinted, with a **fuzzy near-duplicate** fallback
  (token overlap) measured on realistic data.
- **Ranked search**: exact repeat → same error → SQLite **FTS5 / BM25** relevance, boosted by how
  often a fix recurs and **down-ranked when it failed** last time (`mark_fix_result`).
- **Secret redaction before anything is stored**: GitHub/GitLab tokens (`ghp_`, `glpat-`), `sk-` keys,
  AWS `AKIA…`, Slack, Google, Stripe, npm, JWTs, private-key blocks, `Authorization` headers,
  `password=` / `api_key:` values, credentials inside URLs (`https://oauth2:TOKEN@gitlab.com`), long
  high-entropy strings. Unit-tested, including "normal error text is left alone".
- **Live dashboard**: new fixes appear instantly (Server-Sent Events, polling fallback) with stats,
  weekly activity, repeat offenders, project timeline, search with highlighted matches, fix detail with
  copyable commands, dark and light mode, mobile.

### Extras

- **Measured time saved**: `search_past_errors` starts a clock and `save_fix` stops it, so DejaFix
  records how long the first fix took and how long each reuse took (or the AI passes `minutes_spent`).
  Unmeasured repeats count as a stated 15 min. The timings in the demo (e.g. "first fix 45 min, with
  DejaFix 3 min") are fictional examples, like the rest of the demo data.
- **Weekly digest**: "what kept breaking" for the last 7/30 days with root-cause suggestions, as an MCP
  tool (`get_weekly_digest`), API, CLI and a dashboard card with *Copy as Markdown* for standups.
- **Starts full, not empty**: `dejafix import-claude` scans your local Claude Code session logs for
  errors that were fixed later in the same session (a failed command, then the same kind of command
  succeeding) and imports error, cause, fix and commands, redacted, after a review step.
- **Team mode**: give each teammate a named token (`DEJAFIX_TEAM_TOKENS`); every fix records who saved it,
  and the dashboard shows it ("by Sam") in the live feed and the fix history. It is set up on the server; there is no
  sign-up page yet (see [Future work](#future-work)).
- **Automatic dashboard sync**: `dejafix --api <server> sync --auto --projects shop-api,blog` once, and every
  fix any local chatbot saves in those projects appears on that dashboard by itself. It keeps working offline
  (saved locally first, sent later). Projects you did not list
  are never sent, and neither is an error that also happened in one of them.
- **Local ↔ cloud sync**: `dejafix --api <server> sync` pushes your local memory to a DejaFix server and
  pulls back what is there; every occurrence has a stable id, so syncing twice never double-counts.
- **Discoverable**: listed and owner-verified on [Wellknown](https://wellknown.network/agents/dejafix);
  serves an **MCP Server Card** (SEP-2127) and an ARD catalog; [`server.json`](server.json) ready for the
  official MCP Registry.
- **One service to deploy**: FastAPI serves the dashboard, REST API and MCP endpoint from one
  container (62 MB RAM).
- **129 tests** (pytest): fingerprinting, dedupe, ranking, redaction, every MCP tool over a real MCP
  client, every API route, timing, sync, team mode, importer, deployment config, the hook.

### Experimental: semantic search (local only)

Keyword search can miss an error described in other words ("my ssh key gets refused" vs
`Permission denied (publickey)`). With `DEJAFIX_EMBEDDINGS=local` and `pip install -e ".[embeddings]"`,
a small embedding model **running inside DejaFix** (fastembed `bge-small-en-v1.5`, or
sentence-transformers) adds a "by meaning" ranking, fused with the keyword ranking by Reciprocal Rank
Fusion. No API key, no data leaves the machine.

- Tested with the real model on the demo data: on 5 plain-English questions the right fix ranked first
  **5/5** vs **4/5** with keywords only (a small sample, not a benchmark).
- **Off by default**, and it falls back to full-text search if the library is missing.
- **Not enabled on the free hosted demo**: the model needs roughly 200-300 MB of memory and the free
  instance has 512 MB and 0.1 CPU. It runs on a laptop or any larger server.

## Architecture

```mermaid
flowchart LR
    subgraph clients["AI assistants (MCP clients)"]
        CC["Claude Code"]
        CD["Claude Desktop"]
        AG["Antigravity / Cursor"]
        CAI["claude.ai connector<br/>(web + mobile)"]
    end

    subgraph dejafix["DejaFix (one Python service)"]
        STDIO["MCP server · stdio<br/>dejafix-mcp"]
        HTTP["MCP · streamable HTTP<br/>/mcp"]
        API["REST API + SSE<br/>/api/*"]
        UI["Dashboard (React)<br/>/"]
        CARD["Server Card<br/>/mcp/server-card"]
        STORE["Store<br/>redact → fingerprint → dedupe → rank"]
    end

    DB[("SQLite<br/>fixes · occurrences · FTS5")]
    CLI["CLI<br/>dejafix add · search · import"]

    CC -- stdio --> STDIO
    CD -- stdio --> STDIO
    AG -- stdio / http --> STDIO
    CAI -- HTTPS --> HTTP
    CC -. http .-> HTTP
    STDIO --> STORE
    HTTP --> STORE
    API --> STORE
    CLI --> STORE
    UI -- fetch + SSE --> API
    STORE --> DB
```

**Write path:** `save_fix` → redact secrets → normalise + fingerprint → exact match or near-duplicate?
→ increment `times_seen` + add an occurrence, else insert → FTS5 index updated by triggers → SSE
pushes the event to open dashboards.

## Quick start

**Use it with your AI (local, private, 3 commands):**

```bash
git clone https://github.com/TokaAyman/DejaFix && cd DejaFix
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e .                                  # installs `dejafix-mcp` and `dejafix`
```

Then [connect your AI](#connect-your-ai). Your memory lives in `~/.dejafix/dejafix.db`, shared by all
projects (override with `DEJAFIX_DB`).

**Run the dashboard with demo data (Docker, 1 command):**

```bash
docker build -t dejafix . && docker run --rm -p 8000:8000 dejafix   # → http://localhost:8000
```

**Or without Docker:** `cd dashboard && npm ci && npm run build && cd ..`, then
`DEJAFIX_DB=demo.db dejafix seed && DEJAFIX_DB=demo.db dejafix serve`.

## Connect your AI

### Claude Code

```bash
# local, private (stdio)
claude mcp add dejafix --scope user -- /path/to/DejaFix/.venv/bin/dejafix-mcp
#   Windows: use forward slashes, e.g. D:/code/DejaFix/.venv/Scripts/dejafix-mcp.exe

# remote (streamable HTTP), e.g. the live demo
claude mcp add --transport http --scope user dejafix https://dejafix.onrender.com/mcp
#   if the server has DEJAFIX_API_TOKEN set:  --header "Authorization: Bearer <token>"
```

Check with `/mcp` inside Claude Code: `dejafix` should be connected.

### Claude Desktop (local, stdio)

`claude_desktop_config.json` (Windows `%APPDATA%\Claude\`, macOS `~/Library/Application Support/Claude/`):

```json
{
  "mcpServers": {
    "dejafix": {
      "command": "/path/to/DejaFix/.venv/bin/dejafix-mcp",
      "env": { "DEJAFIX_DB": "/path/to/home/.dejafix/dejafix.db" }
    }
  }
}
```

### claude.ai, Claude Desktop, mobile (remote)

**Settings → Connectors → Add custom connector**, URL `https://<your-host>/mcp`, authentication
**None** (or API key → `Authorization: Bearer` if you set a token). Available on every plan (Free: one
custom connector); connectors also work in the mobile apps.

**One more step, so DejaFix is used in your chats:** claude.ai loads connectors only when it thinks it needs
them, and for a common error it may just answer. In the chat, open **+ → Connectors**, switch **DejaFix** on,
then **Tool access → Always available** (also shown as *Tools already loaded*). Each user chooses this
themselves; a connector cannot turn it on.

### Antigravity

`~/.gemini/config/mcp_config.json` (global) or `<workspace>/.agents/mcp_config.json`:

```json
{
  "mcpServers": {
    "dejafix": { "command": "/path/to/DejaFix/.venv/bin/dejafix-mcp" },
    "dejafix-remote": { "serverUrl": "https://dejafix.onrender.com/mcp" }
  }
}
```

### Other MCP clients (Cursor, …)

Use your client's standard `mcpServers` config: command `dejafix-mcp` for stdio, or the URL
`https://<host>/mcp` for streamable HTTP.

## Make the AI use it automatically

**Claude Code, one command:**

```bash
dejafix setup claude-code          # undo: dejafix setup claude-code --remove
```

This connects the MCP server and adds a small hook that runs on every message. If the message contains an
error, DejaFix is searched immediately and the result is given to Claude with your message, so the search
does not depend on the model remembering to do it. Other messages are untouched, your existing settings are
kept (with a backup), and everything stays on your machine. For a shared server:
`dejafix --api https://<your-host> setup claude-code`.

**Other clients:** the MCP server already sends these rules as its `instructions`. For extra reliability, paste this into
your project's or global `CLAUDE.md` (or `AGENTS.md` for other agents). File:
[`integrations/CLAUDE.md`](integrations/CLAUDE.md).

```markdown
## DejaFix (error memory)
- Whenever I mention an error, first call `search_past_errors` with the key error lines. If a past fix
  matches, try it first and say which project and date it came from.
- When the fix is confirmed, call `save_fix` with project, error_message, cause, fix and commands,
  without being asked. If I move on without saying, ask once if it worked; save only if I agree.
- If you reused a fix from DejaFix, call `mark_fix_result` with worked true/false.
- Never put secrets in these fields (DejaFix also redacts them).
```

**Optional Claude Code hook (`Stop` event):** if a session had an error but no `save_fix` call, it
asks Claude once to save the fix (never loops, never breaks the session). Copy
[`integrations/claude-code/settings.example.json`](integrations/claude-code/settings.example.json)
into `~/.claude/settings.json` and fix the path to
[`dejafix_stop_hook.py`](integrations/claude-code/dejafix_stop_hook.py).

## MCP tools

| Tool | What it does |
|---|---|
| `save_fix(project, error_message, cause, fix, commands?, tags?, category?, minutes_spent?, repeat_of?)` | Save a confirmed fix. Returns id, whether it was **new or a repeat**, `times_seen`, secrets redacted |
| `search_past_errors(query, project?, limit=5)` | Ranked past fixes: readable summary for the model + structured data |
| `list_projects()` | Projects with fix counts |
| `get_project_timeline(project)` | Chronological fixes and repeats for one project |
| `get_repeat_offenders(limit=10)` | Errors that keep coming back, with the projects they hit |
| `mark_fix_result(id, worked)` | Feedback; failed fixes rank lower |
| `get_weekly_digest(days=7)` | What broke in the period, what kept coming back, suggestions; Markdown + structured |

Also: resource `dejafix://recent` (last 10 fixes), resource template `dejafix://fix/{id}`, prompt
`debug_with_memory`.

## CLI

```bash
dejafix add                                   # prompts for project, error, cause, fix
dejafix search "permission denied publickey"  # ranked past fixes with commands
dejafix import fixes.json                     # bulk import ([{project, error, cause, fix, ...}])
dejafix import-claude                         # find fixed errors in ~/.claude/projects → review file
dejafix import-claude --since 2026-08-01 --apply   # import them directly
dejafix export > backup.json                  # everything, importable (stable ids)
dejafix --api https://my-dejafix.example sync # push local history, pull the server's (idempotent)
dejafix --api https://my-dejafix.example sync --auto --projects shop-api,blog  # from now on, sync every save
dejafix sync --status                         # is automatic sync on, and for which projects (--off stops it)
dejafix digest --days 7                       # what broke this week, as Markdown
dejafix seed --reset                          # fictional demo data
dejafix serve --port 8000                     # dashboard + API + /mcp
dejafix --api https://dejafix.onrender.com stats   # any command against a remote server
```

## REST API

Interactive docs at `/docs`. `GET /api/fixes` (filters `project`, `q`, `category`, `date_from`,
`date_to`), `GET /api/fixes/{id}`, `GET /api/search`, `GET /api/projects`, `GET /api/timeline`,
`GET /api/repeat-offenders`, `GET /api/stats`, `GET /api/digest`, `GET /api/export` (needs the token when one is set), `GET /api/stream` (SSE), `GET /api/events` (polling),
`POST /api/fixes`, `GET /health`, `GET /mcp/server-card`, `GET /.well-known/ai-catalog.json`,
`GET /.well-known/ard.json` (discovery catalog read by [Wellknown](https://wellknown.network/)).

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `DEJAFIX_DB` | `~/.dejafix/dejafix.db` | SQLite file (home folder so every project shares one memory) |
| `DEJAFIX_EMBEDDINGS` | unset | `local` turns on optional semantic search (needs the `embeddings` extra) |
| `DEJAFIX_MINUTES_PER_REPEAT` | `15` | Assumption behind "estimated time saved" |
| `DEJAFIX_API_TOKEN` | unset | If set, writes and `/mcp` require `Authorization: Bearer <token>` |
| `DEJAFIX_ALLOWED_HOSTS` | unset | Extra public hostnames for `/mcp` (Render/Railway hosts are detected automatically) |
| `DEJAFIX_SEED_ON_START` | `0` (`1` in Docker) | Seed fictional demo data when the DB is empty |
| `DEJAFIX_MAX_FIXES` | `0` (`500` in Docker) | Safety cap for public demos |
| `DEJAFIX_TEAM_TOKENS` | unset | Team mode: `alice:token1,bob:token2`; each save records who made it |
| `DEJAFIX_REMOTE_TOKEN` | unset | Bearer token sent to the server by `--api` calls and by (automatic) sync |
| `DEJAFIX_WELLKNOWN_VERIFY` | unset | Claim token served at `/.well-known/wellknown-verify.txt` ([Wellknown](docs/wellknown.md)) |

Deployment guide (free hosting, findings, steps): [`docs/deploy.md`](docs/deploy.md).

## Tech stack

Python 3.11+ · official MCP Python SDK 2.x (`MCPServer`) · FastAPI + Uvicorn · SQLite + FTS5 ·
React 19 + Vite + TypeScript + Tailwind CSS 4 (hand-built charts, colour pair checked for colour-blind
safety) · pytest · Docker · Render.

## Honest limitations

- **"Time saved" is partly measured, partly estimated**: when the AI searches DejaFix before debugging,
  the time until `save_fix` is measured (first fix vs. reuse). Repeats without a measurement count as
  15 minutes (configurable). Hover over the *Time saved* card to see how many repeats were measured.
- **How automatic it is depends on the client.** In Claude Code the hook searches on every message it
  recognises as an error (word-based, so unusual wording can be missed). Saving, and searching in every other client, is still the assistant's
  decision: claude.ai in particular can skip DejaFix unless *Tool access* is set to *Always available*.
- **Repeat detection is lexical**: two errors worded completely differently but with the same cause are
  not merged as repeats (optional semantic search helps *finding* them, not deduplicating them). Thresholds were measured on ~35 realistic errors, not a large benchmark.
- **The public demo is shared and temporary**: free hosting wipes the disk on restart, and the demo
  re-seeds fictional data. Do not save real work there. For private use run it locally, or on a server only you
  can reach, with `DEJAFIX_API_TOKEN` and a persistent disk.
- **A token protects writing, not reading**: anyone who can open a dashboard can read what is on it. That is why
  automatic sync only sends the projects you name; keep private projects local or on a server only you can reach.
- **Automatic sync only sends**: new fixes go from your computer to the server by themselves; to bring fixes from the
  server back (for example, saved from a phone) run `dejafix sync`.
- **Lightweight team mode**: named tokens attribute saves ("by alice"), but there are no accounts,
  roles or per-project permissions yet; anyone with a token can write.
- **The Claude Code importer is heuristic**: it only finds errors that were fixed by re-running the
  same kind of command in the same session; explanations are taken from the assistant's text, so the
  review file is worth a quick look before importing.
- **Redaction is pattern-based**: it covers common token formats and key=value secrets, but cannot
  guarantee catching every secret format.

## Future work

Not built yet, in this order:

- **Accounts and login**: sign up with a username and password, and get a private dashboard that only you can see.
- **Team accounts**: register as a team, invite members, see who fixed what, and set permissions per project.
- **Automatic sync in both directions**: fixes saved from a phone or claude.ai reach your computer without running a command.
- **Semantic search on the hosted version**: move from experimental (local only) to on-by-default once
  hosted on an instance with enough memory; use it for repeat detection too, not only for search.
- Publish to the official MCP Registry (listing file ready: [`server.json`](server.json), steps in
  [docs/mcp-registry.md](docs/mcp-registry.md)).
- Editor integration (VS Code panel) showing the matching past fix next to the error.

## Author and tools

Created by **Toka Ayman Rashed** (sole author) for the **lablab.ai Agent Stack 48** hackathon (Tools &
Toolkits for AI Agents track). The idea comes from re-debugging the same GitLab SSH and push errors in
project after project. Toka defined the product and its scope, made the product and design decisions,
tested it on real setups, deployed it and listed it on Wellknown.

**AI tools used:** Claude Code as an AI coding assistant for writing and testing code under the author's
direction. Two real errors hit while building it (a Windows path issue and a missing PATH entry) are in
the demo data.

## License

[MIT](LICENSE) © 2026 Toka Ayman Rashed
