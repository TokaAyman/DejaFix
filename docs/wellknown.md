# Listing and claiming DejaFix on Wellknown

[Wellknown](https://wellknown.network/) is a live, machine-queryable index of AI agents, MCP servers
and tools. It mostly discovers entries by crawling registries and domain catalogs, probes every MCP
endpoint (`initialize` + read-only `tools/list`), and lets owners **claim** a record to get the
**verified owner** mark (small ranking boost, 15-minute health checks, owner-edited metadata).

Facts below come from wellknown.network/docs (claim, submit, ard, status, records, api), read on
Dec 11, 2026. A search for "dejafix" on that date found no existing record, so we submitted it:
**https://wellknown.network/agents/dejafix** (id `ag_kpsxqn7wv9v7`, first probe: live). **Claimed: verified
owner** (Dec 11, 2026), via GitHub sign-in as the repository owner; no proof file was needed.

## What DejaFix already serves for Wellknown

| URL | Purpose |
|---|---|
| `https://dejafix.onrender.com/mcp` | Public MCP endpoint (streamable HTTP, no auth): what Wellknown probes |
| `https://dejafix.onrender.com/.well-known/ard.json` | ARD catalog (Agentic Resource Discovery): `identifier`, `displayName`, `type`, `url` |
| `https://dejafix.onrender.com/.well-known/ai-catalog.json` | Same catalog (MCP AI Catalog path) |
| `https://dejafix.onrender.com/mcp/server-card` | MCP Server Card (SEP-2127) with `remotes`, repository, version |
| `https://dejafix.onrender.com/.well-known/wellknown-verify.txt` | Claim proof, only when `DEJAFIX_WELLKNOWN_VERIFY` is set |
| [`integrations/wellknown/submit.json`](../integrations/wellknown/submit.json) | Ready-made submit manifest (kind `mcp_server`, endpoint, 7 tools as skills, tags, free) |

## Step 1: check the live server (1 minute)

Open these in a browser (the first may take ~50 s if the server was asleep):

- https://dejafix.onrender.com/health → `{"status":"ok",...}`
- https://dejafix.onrender.com/.well-known/ard.json → one entry, `displayName: "DejaFix"`

## Step 2: submit DejaFix (1 command)

From the repo folder (PowerShell: use `curl.exe`, not `curl`):

```bash
curl.exe -X POST https://wellknown.network/api/v1/submit -H "content-type: application/json" --data-binary "@integrations/wellknown/submit.json"
```

The response contains the new record (an `ag_…` id and a `handle`) and a **`claimUrl`**. Keep them.
Anonymous submissions are limited to 5 per hour, so do not repeat it needlessly. If it says
`duplicate`, the record already exists: use the id it returns.

Check the record: `https://wellknown.network/api/v1/agents/<handle-or-id>`. After the first probe its
`observed.status` should become `live`.

## Step 3: claim it (verified owner)

1. Open the `claimUrl` from step 2 (or https://wellknown.network/login → **Sign in with GitHub**,
   using the `TokaAyman` account, then open the record and choose **Claim**).
2. Pick a proof method. Wellknown only accepts domains/repos that already appear on the record
   (endpoint, homepage, repository). The easiest two:

   **A. Repository file (recommended, no redeploy):** choose GitHub repository proof. Wellknown
   shows a line like `wellknown-verify=<token>`. Create a file named `.wellknown-verify` in the repo
   root containing exactly that line, commit to `main`, push. (Or send Claude the line; the token is a
   public proof, not a secret.)

   **B. Well-known file on the site:** choose the web-origin proof, then in Render → DejaFix →
   **Environment** add `DEJAFIX_WELLKNOWN_VERIFY` = the token (or the whole `wellknown-verify=…`
   line), save, wait for the redeploy, and check
   `https://dejafix.onrender.com/.well-known/wellknown-verify.txt` shows the line.

3. Click **Verify** on Wellknown. Tokens expire after 7 days.
4. The record now shows **verified owner**. If the claim was made over the API, it returns an owner
   API key (`wk_live_…`) **once**: store it in a password manager, never in the repo or in chat.

## Step 4: put the link in the submission

Add the Wellknown record URL to the hackathon project page and to the README links.

## Troubleshooting

- **Status not `live`:** the free Render instance may have been asleep during the probe (8-second
  timeout). Wellknown retries (6 h / 24 h; every 15 min once claimed). Open the site to wake it.
- **Probe shows `authRequired`:** only if you set `DEJAFIX_API_TOKEN`; the public demo is open on purpose.
- **Wrong metadata:** after claiming, edit it on Wellknown (owner edits win over crawled data).
