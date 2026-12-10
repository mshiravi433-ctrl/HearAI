# Deploying CardioAI to Vercel

Two projects run from this one repo. The browser only ever talks to the web
domain; Next.js proxies every API call.

```
https://cardioai-omega.vercel.app  ──/api/v1/*──▶  https://cardioai-api.vercel.app
            (Next.js)                                       (FastAPI)
```

## Live deployment

| | URL |
|---|---|
| Web app | <https://cardioai-omega.vercel.app> |
| Deployment status | <https://cardioai-omega.vercel.app/status> |
| API landing page | <https://cardioai-api.vercel.app> |
| API docs (Swagger) | <https://cardioai-api.vercel.app/api/docs> |
| Health (JSON) | <https://cardioai-api.vercel.app/api/v1/health> |

Team `shiravi's projects` (`team_IbnGeofh6frlTuPZlAqq81IO`), Hobby plan.

Expected health response:

```json
{"status":"ok","version":"0.1.0","environment":"production",
 "knowledge_base":{"diseases":16,"drugs":57,"interactions":68,"calculators":11}}
```

---

## Project 1 — `cardioai-api` (FastAPI)

| Setting | Value |
|---|---|
| Framework preset | **Python** |
| Root directory | `.` (repo root) |
| Install command | *(default — Vercel reads root `requirements.txt` with uv)* |
| Build command | *(default)* |
| Function memory / duration | 1024 MB / 60 s (`vercel.json`) |

Environment variables:

| Key | Value | Environments |
|---|---|---|
| `CARDIOAI_ENVIRONMENT` | `production` | production, preview |
| `CARDIOAI_DATA_DIR` | `data/seed` | production, preview |

`api/index.py` is the entrypoint: it puts `apps/api` on `sys.path`, imports the
real FastAPI app, and adds `_StripFunctionPrefix` middleware. The app must stay
a genuine `FastAPI` instance — Vercel's Python runtime detects ASGI by type, so
wrapping it in a bare class breaks the function.

`vercel.json` (repo root):

```json
{
  "functions": {
    "api/index.py": {
      "maxDuration": 60,
      "includeFiles": "{apps/api/app,data/seed}/**"
    }
  },
  "rewrites": [{ "source": "/(.*)", "destination": "/api/index/$1" }]
}
```

Two things here are load-bearing:

- **`includeFiles`** — the knowledge base is JSON on disk, so it must be bundled
  with the function. Without it every endpoint returns empty lists. It must be a
  single glob **string**; an array is rejected by the API.
- **`/$1` in the rewrite** — Vercel routes by the rewritten destination path, so
  without the captured group FastAPI receives `/api/index` for every request and
  answers 404 to everything. The middleware then strips the prefix.

### Serverless caveats (handled in code)

- **Read-only filesystem.** `Settings.runtime_var_dir` points the audit log and
  demo patient store at `/tmp/cardioai` when `VERCEL` is set
  (`apps/api/app/core/config.py`).
- **Ephemeral `/tmp`.** Patient records vanish on cold start. Fine for a demo;
  production needs PostgreSQL (`infra/db/schema.sql`).
- **Cold starts.** The first request after idle takes ~1 s. Not acceptable for an
  emergency pathway — use an always-warm container before clinical use.

---

## Project 2 — `cardioai` (Next.js)

| Setting | Value |
|---|---|
| Framework preset | **Next.js** |
| Root directory | `apps/web` |
| Install command | `npm ci` |
| Build command | `next build` |
| Output directory | `.next` |

Environment variables:

| Key | Value | Environments |
|---|---|---|
| `CARDIOAI_API_URL` | `https://cardioai-api.vercel.app` | production, preview |
| `NEXT_TELEMETRY_DISABLED` | `1` | production, preview |

`apps/web/vercel.json` pins these same settings next to the app.

> **Important:** that file must exist. Without it the project inherits the
> repository-root `vercel.json`, registers the FastAPI function and the
> `/api/index/$1` rewrite against the web project, and every `/api/v1/*` request
> on the web domain is swallowed by the Python function instead of the Next.js
> proxy. The symptom is a UI that says "API offline" while the API is healthy.

`CARDIOAI_API_URL` is the **origin only** — `next.config.mjs` appends
`/api/v1/...`. A trailing slash is stripped.

Checking a deployment:

- `/status` is server-rendered and probes both the API directly and through the
  proxy, printing status code, latency, content type and response body.
- The landing page fetches the knowledge-base counts **on the server**, so the
  numbers are in the initial HTML rather than appearing after hydration.

---

## Platform notes

- **Vercel Authentication.** New projects default to Standard Protection
  (`ssoProtection.deploymentType = "all_except_custom_domains"`). Only the
  project's production **domain** (`cardioai-api.vercel.app`) is public; the
  team-scoped hostnames (`cardioai-api-shiravis-projects.vercel.app`) and all
  preview URLs redirect to Vercel login. That is expected — test the domain, not
  the generated deployment URL.
- **Next.js version.** Vercel refuses to build Next.js versions affected by
  CVE-2025-66478 (`VULNERABLE_NEXTJS_VERSION`, CVSS 10.0). The project now pins
  `next@15.5.29` and `react@19.2.9`; the advisory's patched floor for that line
  is 15.5.7.
- **`npm ci` needs a matching lockfile.** `package-lock.json` must contain every
  workspace, including `@cardioai/shared`, or the install fails with
  `Missing: @cardioai/shared@0.1.0 from lock file`. Regenerate with
  `npm install --package-lock-only`.

## Deploying a change

```bash
git push origin arena/82010e90-hearai
```

Vercel's Git integration is disabled for these projects, so trigger a deployment
through the Vercel connector/API with the branch ref, or reconnect the repository
in the dashboard and let pushes deploy automatically.

## Alternative hosts for the API

The API is a plain ASGI app, so any container host works unchanged:

```bash
docker build -f infra/docker/api.Dockerfile -t cardioai-api .
docker run -p 8000:8000 cardioai-api
```

| Host | Notes |
|---|---|
| **Fly.io** | scale-to-zero, persistent volumes available |
| **Render** | Docker service, free tier sleeps after 15 min |
| **Cloud Run** | `--min-instances=1` keeps it warm |
| **Railway** | Docker or buildpack |

Point `CARDIOAI_API_URL` on the web project at the new origin — nothing else
changes.

## Checklist

- [x] `cardioai-api` created, built and promoted to production
- [x] `https://cardioai-api.vercel.app/api/v1/health` returns 16/57/68/11
- [x] `/api/docs` renders Swagger with all endpoints
- [x] `cardioai` created with root `apps/web` and `CARDIOAI_API_URL`
- [x] web homepage shows live counts, no "API offline"
- [x] `/status` reports both probes ok
- [x] pages load with real data (`/diseases` shows 16, `/calculators` all scores)
- [x] Persian is the default language with RTL applied
