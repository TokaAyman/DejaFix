# Listing DejaFix on Wellknown (and other MCP indexes)

## Status (Dec 11, 2026)

We could not find Wellknown's public documentation: `wellknown.ai` and `getwellknown.com` are
parked domains, `wellknown.dev` was down, and the hackathon page does not link it. **Before
following the steps below, get the real Wellknown URL from the hackathon Discord / partner page.**

What we *can* verify is the official MCP discovery standard, **SEP-2127 "MCP Server Cards"**
(status: Final). An index that crawls or imports MCP servers can read everything it needs from
these two public documents, which DejaFix already serves:

| Document | URL on the deployed server | Media type |
|---|---|---|
| Server Card | `https://<your-host>/mcp/server-card` | `application/mcp-server-card+json` |
| AI Catalog (domain discovery) | `https://<your-host>/.well-known/ai-catalog.json` | `application/ai-catalog+json` |

Both are public by design, CORS-open (`Access-Control-Allow-Origin: *`), cacheable (ETag +
`Cache-Control: public, max-age=3600`) and never contain secrets. If `DEJAFIX_API_TOKEN` is set,
the card *describes* the required `Authorization` header (marked `isSecret`) without its value.

Example card (abridged):

```json
{
  "$schema": "https://static.modelcontextprotocol.io/schemas/v1/server-card.schema.json",
  "name": "io.github.TokaAyman/dejafix",
  "title": "DejaFix",
  "version": "0.1.0",
  "description": "Memory of every error you have fixed: search past fixes before debugging, save new ones after.",
  "websiteUrl": "https://<your-host>",
  "repository": { "url": "https://github.com/TokaAyman/DejaFix", "source": "github" },
  "remotes": [{ "type": "streamable-http", "url": "https://<your-host>/mcp",
                "supportedProtocolVersions": ["2025-06-18", "2025-11-25"] }]
}
```

The tool list is deliberately not in the card (per the spec, clients list tools at runtime):
`save_fix`, `search_past_errors`, `list_projects`, `get_project_timeline`,
`get_repeat_offenders`, `mark_fix_result`, plus resource `dejafix://recent` and prompt
`debug_with_memory`.

## Steps you do yourself

1. **Deploy first** (see `docs/deploy.md`) and note the public URL, e.g. `https://dejafix.onrender.com`.
2. **Check the discovery docs work** in a browser:
   - `https://<host>/mcp/server-card` shows the JSON card with your real host in `remotes[0].url`.
   - `https://<host>/.well-known/ai-catalog.json` lists one entry pointing at that card.
   - `https://<host>/health` returns `{"status":"ok", ...}`.
3. **Check the MCP endpoint is reachable from the internet** (what any index will do):
   ```bash
   npx @modelcontextprotocol/inspector
   ```
   In the Inspector choose transport **Streamable HTTP**, URL `https://<host>/mcp`, Connect, List Tools (6 tools).
4. **Open the Wellknown site** (URL from the organisers), sign in, and use its "add / submit /
   claim server" flow. When it asks for:
   - *Server / endpoint URL*: `https://<host>/mcp`
   - *Server card / manifest URL* (if asked): `https://<host>/mcp/server-card`
   - *Repository*: `https://github.com/TokaAyman/DejaFix`
   - *Name / description*: from the card above; category "Developer tools / memory".
   - *Auth*: "None" for the public demo (or "Bearer token" if you enabled `DEJAFIX_API_TOKEN`).
5. **Claiming / ownership proof**: if Wellknown asks you to prove you own the server, the usual
   options are a GitHub login on the repo owner account, a DNS TXT record, or a file under
   `/.well-known/`. Tell Claude the exact token/file they ask for; adding a static file under
   `/.well-known/` is a two-line change in `dejafix/api.py`. Never paste secrets into chat.
6. Paste the resulting listing URL into the hackathon submission and the README.

## Also worth doing (same files, more reach)

- **Official MCP Registry** (`registry.modelcontextprotocol.io`): publishing uses the
  `mcp-publisher` CLI with GitHub login and a `server.json`. Our server name
  `io.github.TokaAyman/dejafix` already follows its GitHub namespace rule.
