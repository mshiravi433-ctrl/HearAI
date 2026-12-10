# Deploying CardioAI to Vercel

Two Vercel projects run from this one repo. The web app proxies every API call,
so the browser only ever talks to the web domain.

```
https://cardioai.vercel.app  ──/api/v1/*──▶  https://cardioai-api.vercel.app
        (Next.js)                                    (FastAPI)
```

## Blocked right now: Vercel fair-use limit

The Vercel team `mshiravi433-ctrls-projects` (Hobby plan) is soft-blocked:

| Field | Value |
|---|---|
| `softBlock.reason` | `FAIR_USE_LIMITS_EXCEEDED` |
| `blockedDueToOverageType` | `fluidCpuDuration` |
| `blockedAt` | 2026-12-04 20:59 UTC |
| `unpauseAt` | **2026-12-25 20:59 UTC** (auto-lift) |

Every mutating call returns `402 Payment Required` while this is set —
project creation, deployment and env-var writes all fail. Nothing in this
repo can work around it; it is an account-level meter.

To unblock sooner:
1. Go to **Vercel → team → Settings → Billing** and upgrade to Pro (removes the
   fair-use CPU cap), **or**
2. Remove/archive the project that is consuming Fluid CPU
   (`fbtcryp-kkxi` was the active production project when the block landed), **or**
3. Wait for the automatic unpause on 2026-12-25.

Confirm the current state:

```bash
curl -s -H "Authorization: Bearer $VERCEL_TOKEN" \
  https://api.vercel.com/v2/teams/team_JOxkUjvZFH0lRzniTW5VR5do \
  | jq '.softBlock, .billing.plan'
```

---

## Project 1 — `cardioai-api` (FastAPI)

The Python service is exposed as one serverless function through
`api/index.py`, which imports the real app from `apps/api/app`.

| Setting | Value |
|---|---|
| Framework preset | **Other** (no framework) |
| Root directory | `.` (repo root) |
| Install command | `pip install -r apps/api/requirements.txt` |
| Build command | `bash scripts/vercel-build.sh` |
| Output directory | *(empty)* |
| Function memory / duration | 1024 MB / 60 s (`vercel.json`) |

Environment variables:

| Key | Value | Environments |
|---|---|---|
| `CARDIOAI_ENVIRONMENT` | `production` | production, preview |
| `CARDIOAI_DATA_DIR` | `data/seed` | production, preview |
| `CARDIOAI_AUDIT_LOG_ENABLED` | `true` | production, preview |

What `vercel.json` does:

```json
{
  "functions": {
    "api/index.py": {
      "maxDuration": 60,
      "memory": 1024,
      "includeFiles": "data/seed/**"
    }
  },
  "rewrites": [{ "source": "/(.*)", "destination": "/api/index" }]
}
```

`includeFiles` is the important line: the knowledge base is JSON on disk, so it
must be bundled with the Lambda. Without it every endpoint returns an empty
list.

Verify after deploy:

```bash
curl https://cardioai-api.vercel.app/api/v1/health
# {"status":"ok","version":"0.1.0","environment":"production",
#  "knowledge_base":{"diseases":16,"drugs":57,"interactions":68,"calculators":11}}

curl https://cardioai-api.vercel.app/api/docs          # Swagger UI
```

### Serverless caveats (already handled in code)

- **Read-only filesystem.** `Settings.runtime_var_dir` switches the audit log and
  the demo patient store to `/tmp/cardioai` when `VERCEL` is set
  (`apps/api/app/core/config.py`).
- **Ephemeral `/tmp`.** Patient records written to `/tmp` vanish on cold start.
  The demo store is fine for a preview; production needs PostgreSQL
  (`infra/db/schema.sql`).
- **Cold starts.** First request can take 1–3 s while Python imports. Fine for a
  demo, not for an emergency pathway — move to a always-warm container
  (Fly/Render/Cloud Run) before clinical use.

---

## Project 2 — `cardioai` (Next.js)

| Setting | Value |
|---|---|
| Framework preset | **Next.js** |
| Root directory | **`apps/web`** |
| Install command | *(default: `npm install`)* |
| Build command | *(default: `next build`)* |
| Node version | 22.x |

The monorepo root `package.json` and `apps/web/package.json` are both present, so
Vercel's npm workspace detection installs the right tree.

Environment variables:

| Key | Value | Environments |
|---|---|---|
| `CARDIOAI_API_URL` | `https://cardioai-api.vercel.app` | production, preview |

That value is the **origin only** — `next.config.mjs` appends `/api/v1/...`.
A trailing slash is stripped automatically.

Verify after deploy:

```bash
curl https://cardioai.vercel.app/api/v1/health     # proxied — must return the same JSON
curl -o /dev/null -w '%{http_code}\n' https://cardioai.vercel.app/          # 200
curl -o /dev/null -w '%{http_code}\n' https://cardioai.vercel.app/anatomy   # 200
```

If the homepage renders but every panel shows "API offline", the proxy env var
is wrong. Check `CARDIOAI_API_URL`, then **Redeploy** — Vercel bakes env vars at
build time, so changing them requires a new deployment.

---

## Deploying from the CLI (once unblocked)

```bash
# API
vercel link --project cardioai-api
vercel env add CARDIOAI_ENVIRONMENT production
vercel env add CARDIOAI_DATA_DIR production      # data/seed
vercel deploy --prod

# Web
cd apps/web
vercel link --project cardioai
vercel env add CARDIOAI_API_URL production       # https://cardioai-api.vercel.app
vercel deploy --prod
```

## Alternative hosts for the API (not blocked, cheaper cold starts)

The API is a plain ASGI app, so any container host works unchanged:

```bash
docker build -f infra/docker/api.Dockerfile -t cardioai-api .
docker run -p 8000:8000 cardioai-api
```

| Host | Notes |
|---|---|
| **Fly.io** | `fly launch --dockerfile infra/docker/api.Dockerfile`; scale-to-zero |
| **Render** | Docker service, free tier sleeps after 15 min |
| **Cloud Run** | `gcloud run deploy --source apps/api`; min-instances=1 for warm |
| **Railway** | Docker or buildpack, persistent volume optional |

If you host the API elsewhere, point `CARDIOAI_API_URL` on the Vercel web
project at that origin — the Next.js project does not need to change.

## Checklist

- [ ] Vercel team unblocked (billing page shows no soft block)
- [ ] `cardioai-api` created with root `.` and the three env vars
- [ ] `https://cardioai-api.vercel.app/api/v1/health` returns 16/57/68/11
- [ ] `/api/docs` renders Swagger
- [ ] `cardioai` created with root `apps/web` and `CARDIOAI_API_URL`
- [ ] web homepage loads with live counts (not "API offline")
- [ ] `/interactions` returns a contraindicated pair for warfarin + ibuprofen
- [ ] `/calculators` returns 5.4% for the ASCVD reference case
- [ ] Persian is the default language and RTL is applied
