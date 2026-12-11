# Deploying DejaFix (free) on Render

One Docker container serves the dashboard (`/`), the REST API (`/api/*`, docs at `/docs`) and
the MCP endpoint (`/mcp`).

## Free-tier facts (checked Dec 11, 2026; re-check before relying on them)

| | Render Free (chosen) | Railway Free | Fly.io | Hugging Face Spaces |
|---|---|---|---|---|
| Card needed | No | No | Yes beyond $1 starter credit | Not stated |
| Sleeps when idle | After **15 min** without inbound traffic | After 5-10 min | Optional auto-stop | Not stated |
| Wake-up time | **~1 minute** | Not stated | - | - |
| Disk | **Ephemeral**: wiped on restart, redeploy and spin-down | 500 MB volume | Paid volumes | Ephemeral |
| Hours | 750 instance-hours / month | $5 credit / month | - | - |
| RAM | 512 MB, 0.1 CPU | 0.5 GB | 256-512 MB | 16 GB |

Sources: render.com/docs/free, railway.com/pricing, docs.fly.io/about/pricing,
huggingface.co/docs/hub/spaces-sdks-docker.

**What "ephemeral disk" means for DejaFix:** the SQLite file lives in `/tmp` and disappears on
every restart. At startup the app sees an empty database and re-seeds the fictional demo
data (`DEJAFIX_SEED_ON_START=1`, dates relative to "now", so it never looks stale). Anything
visitors save on the public demo is temporary. For a personal, permanent cloud memory use a
paid persistent disk (Render $0.25/GB/month) or keep DejaFix local.

**Cold starts:** the first visit after 15 idle minutes waits ~1 minute. Before a live demo or
judging window, open the URL once to wake it.

## Steps (you, ~10 minutes)

1. Log in at https://dashboard.render.com with **GitHub** (no card needed).
2. **New > Blueprint**, pick the `TokaAyman/DejaFix` repository, branch `main`.
   Render reads `render.yaml` and proposes one free web service named `dejafix`. Click **Apply**.
   (If the name is taken Render adds a suffix; your URL is shown on the service page.)
3. Wait for the Docker build (~3-5 min). The **Logs** tab should end with
   `seeded demo database with 35 entries` and `Uvicorn running on http://0.0.0.0:...`.
4. Open `https://<your-service>.onrender.com`: the dashboard with demo data.
5. Check `https://<your-service>.onrender.com/health` and `/mcp/server-card`.

No manual hostname setup is needed: Render provides `RENDER_EXTERNAL_HOSTNAME` /
`RENDER_EXTERNAL_URL`, which DejaFix uses for the MCP host check and the discovery docs.

## Optional: protect writes with a token

In the service's **Environment** tab add `DEJAFIX_API_TOKEN` (use **Generate**), save, and
let it redeploy. Then the dashboard stays public, but `POST /api/*` and `/mcp` need
`Authorization: Bearer <token>`. Never paste the token into chat or commit it.

Connect with the token:

```bash
claude mcp add --transport http dejafix https://<host>/mcp --header "Authorization: Bearer <token>"
```

On claude.ai: Settings > Connectors > Add custom connector > URL `https://<host>/mcp`,
auth "API key", send as "Authorization: Bearer".

## Run the same container locally

```bash
docker build -t dejafix .
docker run --rm -p 8000:8000 dejafix
# http://localhost:8000
```
