# Deploying DejaFix (free)

One Docker container serves the dashboard (`/`), the REST API (`/api/*`, docs at `/docs`) and
the MCP endpoint (`/mcp`). The same image runs on Railway (`railway.json`) or Render (`render.yaml`).

## Free-tier facts (checked Dec 11, 2026; re-check before relying on them)

In practice (Dec 2026): **Render asked for a credit card** to verify identity, both for
Blueprints and plain Web Services, and Hugging Face docs now say **Docker Spaces require a paid
plan**. Railway's pricing page says the Free plan needs **no credit card**, so it is the default.

| | Railway Free (chosen) | Render Free | Fly.io | Hugging Face Spaces |
|---|---|---|---|---|
| Card needed | No (per pricing page) | Asked for one in practice | Yes beyond $1 starter credit | Docker Spaces need a paid plan |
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

## Railway steps (you, ~10 minutes)

1. Go to https://railway.com, **Login with GitHub**, choose the **Free** plan if asked.
2. **New Project > Deploy from GitHub repo**, authorise Railway for `TokaAyman/DejaFix`, pick it.
   Railway reads `railway.json` and builds the `Dockerfile` (~3-5 min). No variables are
   required: the Dockerfile already sets `DEJAFIX_SEED_ON_START=1`, `DEJAFIX_MAX_FIXES=500`
   and the DB path; Railway injects `PORT`.
3. Open the service > **Settings > Networking > Generate Domain**. If it asks for a port, enter
   the port shown in the **Deploy Logs** line `Uvicorn running on http://0.0.0.0:<port>`.
4. **Redeploy once** (Deployments > ⋮ > Redeploy) so the app sees `RAILWAY_PUBLIC_DOMAIN`,
   which it uses to accept MCP requests for that host and to fill the discovery docs.
5. Open `https://<name>.up.railway.app`: dashboard with demo data. Check `/health`,
   `/mcp/server-card` and `/.well-known/ai-catalog.json`.

Railway Free sleeps services after 5-10 minutes without outbound traffic and wakes them on the
next request; the disk is not persistent here either, so the demo is re-seeded on each start.

## Render steps (only if you add a card)

1. Log in at https://dashboard.render.com with **GitHub**.
2. **New > Blueprint**, pick the `TokaAyman/DejaFix` repository, branch `main`.
   Render reads `render.yaml` and proposes one free web service named `dejafix`. Click **Apply**.
   (If the name is taken Render adds a suffix; your URL is shown on the service page.)
3. Wait for the Docker build (~3-5 min). The **Logs** tab should end with
   `seeded demo database with 34 entries` and `Uvicorn running on http://0.0.0.0:...`.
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
