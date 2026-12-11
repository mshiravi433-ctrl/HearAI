# CardioAI — Cardiovascular Intelligence Platform

> **Live:** [app](https://cardioai-omega.vercel.app) · [API](https://cardioai-api.vercel.app) · [API docs](https://cardioai-api.vercel.app/api/docs) · [deployment status](https://cardioai-omega.vercel.app/status)

A bilingual (Persian / English) platform that unifies a cardiology knowledge base,
deterministic clinical calculators, a drug-interaction engine, ECG rule analysis,
a multi-agent consult orchestrator, patient records with PDF reports, and an
interactive 3D heart atlas.

> **Clinical disclaimer.** CardioAI is a clinical decision-support and educational
> tool. It does not provide a diagnosis, prescription or treatment. Every output
> must be reviewed by a qualified clinician. In an emergency, call your local
> emergency number.

## What actually works right now

| Capability | Where | Status |
|---|---|---|
| Disease atlas (16 conditions, bilingual, guideline refs) | `/diseases` | ✅ |
| Drug library (81 drugs incl. 10 herbal, brands, pregnancy category) | `/drugs` | ✅ |
| Drug-interaction checker (111 curated pairs, 4 severities) | `/interactions` | ✅ |
| 11 risk calculators incl. ASCVD (validated PCE) | `/calculators` | ✅ |
| **Unified analyser** (symptoms + vitals + labs + ECG + meds) | `/analyser` | ✅ 21 rules + 7 cross-signals |
| **ECG image upload** — quality + grid calibration | `/ecg` | ✅ no rhythm claim (see docs) |
| **Precision prescription draft** (renal/pregnancy/allergy/DDI checks) | `/prescription` | ✅ clinician-signed |
| **Cardiac procedures** (16 surgeries, ICD-9/CPT, risks, follow-up) | `/procedures` | ✅ |
| **Study monographs** (11 guides, 52 sections, exam Q&A) | `/monographs` | ✅ |
| **Medical brain** — cited answers over the curated corpus | `/brain` | ✅ retrieval + citations |
| **Lab reader** — 29 analytes, units, patterns, PDF upload | `/labs` | ✅ real analysis |
| Multi-agent consult (12 agents on deterministic engines) | `/ai-doctor` | ✅ mock (no LLM) |
| ECG interval rule analysis with emergency escalation | `/ecg` | ✅ rules only |
| Patient records + bilingual PDF export | `/patients` | ✅ demo store |
| Interactive 3D heart atlas + 8 pathology overlays | `/anatomy` | ✅ procedural schematic |
| **Disease → 3D anatomy** deep link (`?disease=`) | `/anatomy` | ✅ all 16 mapped |
| Quiz engine (12 guideline questions) | `/education` | ✅ |
| REST API + Swagger (33 paths) | `/api/docs` | ✅ |
| Flutter Android/iOS scaffold | `apps/mobile` | 🧱 scaffold |

## Quick start

```bash
# 1 — API
cd apps/api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 2 — Web (new terminal, repo root)
npm install
npm run dev            # http://localhost:3000
```

The web app proxies `/api/v1/*` and `/api/docs` to the API, so the browser only
ever uses relative URLs.

## Verify

```bash
cd apps/api && source .venv/bin/activate && pytest   # 50 tests
python3 scripts/audit_knowledge.py                    # content gate
npm run typecheck && npm run build
```

## Structure

```
apps/api      FastAPI · deterministic engines · mock orchestrator · 50 tests
apps/web      Next.js 15 App Router · Tailwind · Three.js atlas · RTL/LTR
apps/mobile   Flutter (Riverpod, go_router, Dio) scaffold
data/seed     the knowledge base — reviewed by clinicians via pull requests
packages/shared   TypeScript contracts
infra         PostgreSQL+pgvector schema · Dockerfiles · compose
docs          CARDIOAI_MASTER_SPEC.md ← the single developer specification
```

## Safety principles baked into the code

1. **No LLM computes a clinical number.** Calculators, triage, interactions and
   ECG rules are deterministic and unit-tested (`apps/api/app/engines/`).
2. **Every response carries evidence, confidence *type*, and a disclaimer.**
3. **Triage can only escalate.** It never returns reassurance from a negative.
4. **Unvalidated calculators are labelled** `demo-unvalidated` and rendered amber.
5. **Mock honesty.** The orchestrator reports `engine: "mock"` and `llm_used: false`.
6. **Audit trail.** Clinical endpoints append to an audit log.

### Model providers

The default deployment uses **no language model**: answers are assembled from
the curated knowledge base by a deterministic retrieval engine and labelled
`engine: "deterministic"`. That is a working mode, not a stub.

**MedGemma 2** (Google's open medical model) can be enabled as the synthesis
step — it explains retrieved passages, it is never the source of a fact. It is
open-weights, so nothing is enabled by setting a key alone: you serve the model
yourself and point the API at it.

```bash
vllm serve google/medgemma-2-E4B-it --port 8000 --max-model-len 16384
# then: CARDIOAI_LLM_ENGINE=medgemma  CARDIOAI_LLM_BASE_URL=http://127.0.0.1:8000/v1
```

See [`apps/api/.env.medgemma.example`](apps/api/.env.medgemma.example). Two things
the integration enforces rather than documents:

- **The usage limits travel with the code.** Google's model card states the model
  is not to be used without validation, and that its output is not intended to
  directly inform diagnosis, management, treatment recommendations or clinical
  calculations. Those clauses are constants in `apps/api/app/ai/medgemma.py`,
  they are asserted by tests, and they are shown in the `/brain` provider panel.
- **Vision is off.** MedGemma 2 accepts images; this system has no consent,
  retention or de-identification path for patient images, so it does not send
  any. A capability is not a licence.

`GET /api/v1/ai/providers` reports what is configured; `POST /api/v1/ai/verify`
sends one small request and reports what actually answers. Configuration is not
evidence, and the two endpoints keep the distinction visible.

## Documentation

- [`docs/TRANSFORMATION_REPORT.md`](docs/TRANSFORMATION_REPORT.md) — the move from
  a cardiology platform to a universal chat assistant: what was built, what was
  measured, and what it does **not** claim. Persian summary:
  [`docs/TRANSFORMATION_REPORT_FA.md`](docs/TRANSFORMATION_REPORT_FA.md).
- [`docs/CARDIOAI_MASTER_SPEC.md`](docs/CARDIOAI_MASTER_SPEC.md) — the complete
  implementation specification: architecture, AI contract, clinical engines,
  API, data model, testing gates, compliance, roadmap, anti-patterns, runbook.
- [`apps/api/README.md`](apps/api/README.md) — backend specifics.
- [`apps/mobile/README.md`](apps/mobile/README.md) — mobile conventions.
- [`docs/DEPLOY_VERCEL.md`](docs/DEPLOY_VERCEL.md) — live Vercel deployment
  (web <https://cardioai-omega.vercel.app>, API
  <https://cardioai-api.vercel.app>), project settings, serverless caveats and
  the verification checklist.

## Licence & content

Code in this repository is a scaffold for internal development. Medical content
must be re-verified against current official guidelines before any clinical use,
and third-party drug/monograph data requires a commercial licence before
redistribution (see Master Spec §8).
