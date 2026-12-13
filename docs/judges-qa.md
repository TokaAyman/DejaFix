# Likely judge questions, short honest answers

**Why MCP instead of a plugin for one editor?**
MCP is the one interface Claude Code, Claude Desktop, claude.ai, Antigravity and Cursor all speak (tested with Claude Code and claude.ai). One
server gives every assistant the same memory, and the memory follows you across tools, not just across
projects. It also lets the AI call it by itself, which is the whole point: no manual logging.

**How is this different from built-in chatbot memory?**
Chat memory stores loose facts about you, per product, and is not searchable as data. DejaFix stores
*structured* records (error, root cause, fix, exact commands, project, dates, how often it recurred,
whether the fix worked) across every project and every AI tool, ranks them, counts repeats and shows
them on a dashboard. It is your data in a SQLite file you own, not a vendor's memory.

**How does fingerprinting work?**
The error text is lowercased and normalised: absolute paths, line numbers, git SHAs/hex hashes, UUIDs,
timestamps, IPs and ports, usernames, emails and repo URLs (`gitlab.com:team/app.git`) are replaced with
placeholders; whitespace is collapsed; the result is SHA-256 hashed. Same hash = same error.
Real repeats also differ by an extra line or a container name, so if there is no exact match we compare
word sets against the closest candidates (found with the FTS5 index): token overlap ≥ 0.95 with Jaccard
≥ 0.5, or Jaccard ≥ 0.85. These thresholds were measured on the demo corpus: true repeats scored ≥ 0.95
overlap, the closest *different* pair 0.77. On that data exact hashing alone grouped 5 of 35 entries;
with the fallback all designed repeats group and no different errors merge. There are tests for both directions.

**How is search ranked?**
Exact fingerprint match first, then near-duplicates, then SQLite FTS5 BM25 relevance (error text weighted
highest), multiplied by a frequency boost (recurring fixes are proven) and a feedback factor (fixes
reported as failing via `mark_fix_result` drop, working ones rise).

**How is privacy handled?**
- Local-first: by default everything is one SQLite file in your home folder; nothing leaves the machine.
- Secrets are redacted *before* storage: GitHub/GitLab/OpenAI-style/AWS/Slack/Google/Stripe/npm tokens,
  JWTs, private keys, Authorization headers, password/api_key assignments, credentials in URLs and long
  high-entropy strings. `save_fix` reports how many it removed. Unit-tested, including false positives.
- The deployed server can require a bearer token (`DEJAFIX_API_TOKEN`) for writes and MCP; MCP also
  enforces DNS-rebinding protection (only known hostnames).
- The public demo uses fictional data only.

**How does the AI know to use it, "automatically"?**
Three layers: the MCP server's `instructions` (sent to every client on connect) say "search before
debugging, save after a confirmed fix"; each tool description repeats when to call it; a `CLAUDE.md` /
`AGENTS.md` snippet and an optional Claude Code `Stop` hook remind the agent if it fixed an error but did
not save it.

**How would it scale to a team?**
Today: one shared deployment with **named team tokens** (`DEJAFIX_TEAM_TOKENS`) already works for a
small team: one memory, every save attributed ("by alice"), and `dejafix sync` merges local memories into it.
Next: accounts and project-level permissions, Postgres instead of SQLite (the store
is one module, the SQL is standard apart from FTS5, which maps to Postgres full-text search), and
optional embeddings for cross-wording matches. Fingerprints make team-wide dedupe cheap: "this error
was fixed by Sam in another repo last month".

**What happens with stale or wrong fixes?**
The latest confirmed fix wins on a repeat; `mark_fix_result` lowers fixes that stopped working; the
dashboard shows worked/failed counts per fix.

**Is the time-saved number real?**
Partly measured. When the AI calls `search_past_errors` before debugging, DejaFix starts a clock; the
matching `save_fix` stops it. That gives the time the first fix took and the time each reuse took, and
saved time = original − reuse. Repeats without a measurement count as a stated, configurable 15 minutes,
and hovering over the Time saved card shows how many repeats were measured. The demo data (and its timings) is fictional.

**What did AI tools do in this project?**
Claude Code was used as an AI coding assistant for writing and testing code. The idea, scope, product
and design decisions, real-world testing, deployment and Wellknown listing are the author's. See the
README section "Author and tools".

**What was the hardest part?**
Making "same error" robust. Realistic repeats are never byte-identical, and the first version (exact
hash only) missed most of them; the fuzzy fallback had to merge true repeats without merging different
errors that share boilerplate (e.g. two Python tracebacks).

**Does it need an LLM or an API key?**
No. Fingerprinting, dedupe, ranking (SQLite FTS5/BM25), redaction, timing and the digest are plain code.
The AI assistant you already use does the reasoning; DejaFix is its memory. The only model involved is
the optional local embedding model for semantic search, which runs inside DejaFix without any key.

**What is experimental?**
Semantic search (finding a fix by meaning, e.g. "my ssh key gets refused" → `Permission denied
(publickey)`). It works and is tested with a real local model (5/5 vs 4/5 on a small sample), but it is
off by default and not enabled on the free hosted demo, which has too little memory. It runs on a laptop.
