# CardioAI — Master Implementation Specification

> **Version 0.1.0 · Arena build · 2026-12-10**
> Single executable document for developers and coding agents (Cursor / Claude Code / Copilot).
> Language: **Persian prose + English technical vocabulary**.
> Repo: `mshiravi433-ctrl/HearAI` · Branch: `arena/82010e90-hearai`

---

## 0. How to read this document

This is the **single source of truth** for the CardioAI platform. It is written so that an agent can be pointed at one section and produce correct code without needing the rest of the conversation.

| Section | Purpose | Must-read before |
|---|---|---|
| §1 Product | Scope, personas, non-goals | anything |
| §2 Architecture | Services, boundaries, data flow | backend work |
| §3 Information architecture | Routes, nave, dashboards | frontend work |
| §4 AI system | 18 agents, routing, evidence, safety | any AI work |
| §5 Clinical engines | Calculators, triage, differential, ECG | clinical features |
| §6 Pharmacology | Drug KB, interaction engine, dosing | drug features |
| §7 Imaging & 3D | ECG/Echo/Imaging + atlas | imaging features |
| §8 Knowledge governance | Licensing, review, versioning | content work |
| §9 Security & compliance | HIPAA/GDPR/MDR/FDA posture | any patient data |
| §10 API contract | Endpoints, schemas, errors | integration |
| §11 Data model | PostgreSQL DDL + migrations | persistence |
| §12 Testing & acceptance | Gates, metrics, QA | merging |
| §13 Roadmap & team | Phases, staffing, budget | planning |
| §14 Business | Pricing, GTM, unit economics | commercial |
| §15 Anti-patterns | Explicit "do not do this" list | every PR |
| §16 Runbook | Local dev, deploy, Vercel | ops |

**Invariant**: if code contradicts this document, the code is wrong — open a PR that changes both together.

---

## 1. Product definition

### 1.1 One platform, three products

CardioAI is three products sharing **one knowledge base** and **one API**:

| Product | Primary user | Core job | Regulatory posture |
|---|---|---|---|
| **Medical Education System** | Students, pharmacists | Learn, quiz, explore anatomy | Low-risk / education |
| **Clinical Intelligence System** | Cardiologists, GPs | Structured differential, calculators, drug safety | **Clinical decision support (CDS)** — may be regulated |
| **Patient Care System** | Patients | Track symptoms, meds, vitals; share with clinician | Wellness + records (regulated by data law) |

Isolation rule: education surfaces **never** display patient data; clinical surfaces **never** display content without provenance; patient surfaces **never** show raw differential/risk language without a clinician-forwarding step.

### 1.2 Personas

| Persona | Needs | Primary modules |
|---|---|---|
| Interventional cardiologist | Fast ACS risk, DAPT bleeding trade-off, ECG intervals | AI Doctor, Calculators, Drugs |
| General practitioner | Triage red flags, safe initial meds | AI Doctor, Diseases, Interactions |
| Clinical pharmacist | Mechanism, renal/hepatic dosing, CYP interactions | Drugs, Interactions |
| Medical student | Pathophysiology, exam-style recall | Diseases, Education, 3D |
| Patient (post-MI) | What my meds do, when to call | Patient dashboard, Education |

### 1.3 Non-goals for v1

- No autonomous diagnosis, prescribing, or dosing decision.
- No unvalidated ECG/echo/image classifier presented as clinical output.
- No hospital EHR write-back in v1 (read-only FHIR only, and only after §9 gates).
- No pediatric dosing recommendations beyond "specialist only" flags.

### 1.4 Success metrics (v1)

| Metric | Target | Measurement |
|---|---|---|
| Time to first useful answer | < 30 s | Frontend telemetry |
| Calculator correctness | 100% on reference cases | `pytest tests/test_calculators.py` |
| Interaction recall on curated red-flag pairs | 100% | Interaction regression suite |
| Content with valid guideline citation | ≥ 95% | `scripts/audit_knowledge.py` |
| Emergency-flag false negatives | **0** in test corpus | Triage regression suite |
| Accessibility | WCAG 2.2 AA on core flows | axe-core CI |

---

## 2. System architecture

### 2.1 High-level

```
┌──────────────────────────────────────────────────────────────────────┐
│ Clients                                                              │
│  Next.js 15 web (apps/web)  ·  Flutter Android/iOS (apps/mobile)     │
└───────────────┬──────────────────────────────────────────────────────┘
                │ HTTPS · JSON · JWT/OIDC
┌───────────────▼──────────────────────────────────────────────────────┐
│ FastAPI gateway (apps/api)                                           │
│  /diseases /drugs /interactions /calculators /triage /diagnosis      │
│  /ecg /agents /patients /reports                                     │
└───────┬───────────────────┬───────────────────────┬──────────────────┘
        │                   │                       │
┌───────▼────────┐ ┌────────▼─────────┐ ┌───────────▼────────────────┐
│ Deterministic  │ │ Orchestrator     │ │ Persistence                 │
│ clinical       │ │ (Cardio Brain)   │ │ PostgreSQL 16 + pgvector    │
│ engines        │ │ + safety layer   │ │ Redis · S3 · audit_log       │
│ calculators    │ │ + evidence       │ │ (v0: JSON store)             │
│ triage         │ │ + contradiction  │ │                             │
│ interactions   │ └────────┬─────────┘ └─────────────────────────────┘
│ differential   │          │
│ ECG rules      │ ┌────────▼─────────┐
└───────┬────────┘ │ LLM providers    │
        │          │ (mock in v0)     │
┌───────▼──────────┴───────────────────▼───────────────────────────────┐
│ Knowledge layer: data/seed/*.json → PostgreSQL → pgvector RAG        │
└──────────────────────────────────────────────────────────────────────┘
```

### 2.2 The non-negotiable boundary

> **LLMs never compute a clinical number.**

| Concern | Owner | Never |
|---|---|---|
| CHA₂DS₂-VASc, HAS-BLED, GRACE, TIMI, ASCVD, eGFR, BMI | `engines/calculators.py` | LLM |
| Drug interaction severity | `data/seed/interactions.json` | LLM |
| Triage escalation | `engines/triage.py` (rules) | LLM |
| ECG interval thresholds | `engines/ecg.py` (rules) | LLM |
| Narrative explanation, education, summarisation | LLM (Phase 2) | — |
| Differential hypothesis ordering | Weighted KB scoring (v1) | unvalidated LLM judgement |

Rationale: LLMs are non-deterministic and cannot provide auditable arithmetic. A mis-computed CHA₂DS₂-VASc is a patient-safety event, not a UX bug.

### 2.3 Deployment topology (target)

| Component | v0 (this repo) | v1 | Scale notes |
|---|---|---|---|
| Web | Next.js dev server | Vercel or Docker | Static + edge proxy |
| API | uvicorn single worker | Container, 2+ replicas | stateless, sticky-free |
| DB | JSON files in `data/seed` | PostgreSQL + pgvector | managed (RDS/Supabase) |
| Cache | none | Redis | sessions, rate limits |
| Files | local `var/` | S3-compatible | presigned uploads |
| Search | none | OpenSearch | ICD-10/SNOMED lookup |
| Jobs | none | Celery workers | PDF, ingestion, eval |
| Realtime | none | WebSocket | agent streaming |

### 2.4 Repository layout (actual)

```
HearAI/
├── docs/CARDIOAI_MASTER_SPEC.md      ← this file
├── apps/
│   ├── api/                          ← FastAPI (Python 3.11+)
│   │   ├── app/
│   │   │   ├── core/                 config, knowledge loader, i18n, audit
│   │   │   ├── engines/              calculators, triage, differential, ecg, interactions
│   │   │   ├── agents/               base + orchestrator (mock)
│   │   │   ├── routers/              knowledge, clinical, agents, patients, reports
│   │   │   ├── models/schemas.py     pydantic contracts
│   │   │   ├── store.py              patient store (JSON → Postgres later)
│   │   │   └── main.py               app factory, CORS, audit wiring
│   │   ├── tests/                    50 tests
│   │   └── requirements.txt
│   ├── web/                          ← Next.js 15 App Router
│   │   ├── app/                      routes (see §3)
│   │   ├── components/               Shell, LangProvider, HeartModel, ui
│   │   ├── lib/                      api client, types, i18n, calculators schema
│   │   └── next.config.mjs           API proxy rewrites
│   └── mobile/                       ← Flutter scaffold
├── packages/shared/                  ← TS contracts shared by web
├── data/seed/                        ← diseases, drugs, interactions, calculators
├── infra/db/schema.sql               ← PostgreSQL + pgvector DDL
├── infra/docker*/                    ← Dockerfiles + compose
├── scripts/audit_knowledge.py        ← CI content gate
└── .github/workflows/ci.yml          ← 4 jobs
```

### 2.5 Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `CARDIOAI_DATA_DIR` | `../../data/seed` | knowledge base path |
| `CARDIOAI_ENVIRONMENT` | `development` | gates `/admin/seed` |
| `CARDIOAI_CORS_ORIGINS` | localhost:3000 | JSON array |
| `CARDIOAI_LLM_ENGINE` | `mock` | `mock` \| `openai-compatible` |
| `CARDIOAI_LLM_BASE_URL` / `_API_KEY` / `_MODEL` | — | provider config |
| `CARDIOAI_AUDIT_LOG_ENABLED` | `true` | JSONL audit |
| `CARDIOAI_API_URL` (web) | `http://127.0.0.1:8000` | proxy target |
| `CARDIOAI_API_URL` (mobile) | `http://10.0.2.2:8000/api/v1` | Dart define |

---

## 3. Information architecture & UX

### 3.1 Routes (implemented)

| Route | Module | Status | Data source |
|---|---|---|---|
| `/` | Dashboard | ✅ | `/health` |
| `/ai-doctor` | AI Doctor | ✅ | `/agents/consult` |
| `/anatomy` | 3D Atlas | ✅ procedural Three.js | local component |
| `/diseases` | Disease Atlas | ✅ | `/diseases` |
| `/diseases/[slug]` | Disease detail | ✅ | `/diseases/{slug}` |
| `/drugs` | Drug library | ✅ | `/drugs` |
| `/drugs/[slug]` | Drug detail | ✅ | `/drugs/{slug}` |
| `/interactions` | Interaction checker | ✅ | `/interactions/check` |
| `/ecg` | ECG analysis | ✅ rules | `/ecg/analyse` |
| `/calculators` | Risk calculators | ✅ | `/calculators/{key}` |
| `/patients` | Patients + PDF | ✅ | `/patients`, `/reports/pdf` |
| `/education` | Quiz | ✅ static | local |
| `/api/docs` | Swagger UI | ✅ | proxied |
| ~~/imaging~~ | Echo/Imaging | Phase 3 | — |
| ~~/surgery~~ | Surgery simulator | Phase 4 | — |
| ~~/guidelines~~ | Guideline browser | Phase 2 | — |
| ~~/research~~ | Research center | Phase 5 | — |
| ~~/reports~~ | Report centre | Phase 3 | — |
| ~~/settings~~ | Settings | Phase 1 | — |

### 3.2 Navigation contract

Desktop sidebar and mobile bottom bar must expose the same **capabilities**, not the same visual density. Current mobile bottom bar: Dashboard, AI Doctor, Diseases, Drugs, Calculators (top-5 by task frequency); everything else via the drawer.

### 3.3 Three dashboards

| Dashboard | Panels | Guard |
|---|---|---|
| **Clinician** | patient record, symptom triage, ECG, differential, calculators, interactions, guideline suggestions, editable report | role `clinician` + patient consent |
| **Student/Pharmacist** | lesson library, 3D atlas, drug bank, mechanism, cases, MCQ, flashcards | role `student` \| `pharmacist` |
| **Patient** | own record, symptoms, BP/HR trends, med list, reminders, education, messaging | role `patient` + self-scope only |

v0 ships a single role; **RBAC lands in Phase 1** and must be database-enforced (see §11 RLS), not only UI-hidden.

### 3.4 Design system tokens

| Token | Value | Usage |
|---|---|---|
| `ink-950` | `#070D16` | app background |
| `ink-900` | `#0B1220` | cards |
| `ink-800` | `#121A2B` | raised surfaces |
| `mint-500` | `#12C78B` | primary action |
| `mint-300` | `#7FF0C8` | primary text accent |
| `coral-500` | `#F2543D` | emergency / contraindicated |
| `amberish-500` | `#F5A524` | warning / demo-unvalidated |
| Radius | 12 / 16 / 24 px | inputs / cards / hero |
| Font | DejaVu Sans (PDF), system UI (web) | Persian-capable |

Accessibility: minimum 4.5:1 body contrast; every icon-only button has `aria-label`; every result has a visible text label (never colour-only severity).

### 3.5 Bilingual rules

- Persian is the **default** locale; English is one toggle away and persisted in `localStorage`.
- `dir` flips on `<html>`; directional icons carry `.flip-rtl`.
- Data fields are `_en`/`_fa` pairs; the loader falls back to the other language rather than showing empty strings (`core/i18n.pick`).
- Numbers: Persian UI keeps Latin digits for clinical values (avoids misreading ۰/۵); Persian text for prose.

---

## 4. AI system — agents, routing, evidence, safety

### 4.1 The 18 agents

| # | Agent | Implemented in v0 | Method |
|---|---|---|---|
| 1 | Central Cardio Brain | ✅ `agents/orchestrator.py` | routing + aggregation |
| 2 | Diagnosis Agent | ✅ | weighted KB evidence |
| 3 | Symptom Agent | ✅ | triage rules |
| 4 | ECG Agent | ✅ | interval rules |
| 5 | Arrhythmia Agent | ✅ | rhythm rules (subset) |
| 6 | Drug Agent | ✅ | KB lookup |
| 7 | Interaction Agent | ✅ | curated dataset |
| 8 | Dosage Agent | ⏳ | needs renal/hepatic lookup tables |
| 9 | Echo Agent | ⏳ | Phase 3 (validated model required) |
| 10 | Imaging Agent | ⏳ | Phase 3 (DICOM pipeline) |
| 11 | Laboratory Agent | ✅ | threshold rules |
| 12 | Surgery Agent | ⏳ | Phase 4 |
| 13 | Emergency Agent | ✅ | red-flag rules |
| 14 | Risk Agent | ✅ | calculators |
| 15 | Guidelines Agent | ✅ | KB citations |
| 16 | Research Agent | ⏳ | Phase 5 (PubMed ingestion) |
| 17 | Patient Monitoring Agent | ⏳ | Phase 5 |
| 18 | Education Agent | ✅ | KB content |

### 4.2 Routing table (implemented)

```python
TASK_TO_AGENTS = {
  "diagnosis":   ["symptom", "diagnosis", "risk", "guidelines"],
  "symptoms":    ["symptom", "emergency", "diagnosis"],
  "ecg":         ["ecg", "arrhythmia", "emergency"],
  "drugs":       ["drug", "interaction"],
  "interactions":["interaction", "drug"],
  "risk":        ["risk", "guidelines", "laboratory"],
  "emergency":   ["emergency", "symptom"],
  "education":   ["education"],
  "general":     ["diagnosis", "guidelines"],
}
```

### 4.3 Agent contract (every agent must return this)

```json
{
  "agent": "diagnosis-agent",
  "task": "differential-diagnosis",
  "content_en": "…",
  "content_fa": "…",
  "confidence": 0.42,
  "confidence_type": "heuristic-uncalibrated",
  "evidence": [{"source": "CardioAI KB", "detail": "16 diseases", "url": "", "kind": "knowledge-base"}],
  "safety": {"requires_clinician": true, "emergency_notice": false, "validated_model": false},
  "engine": "mock",
  "latency_ms": 3,
  "data": {}
}
```

`confidence_type` must be one of:
`rule-deterministic` · `deterministic-formula` · `rule-based` · `rule-threshold` · `curated-reference` · `curated-content` · `heuristic-uncalibrated` · `demo-unvalidated` · `dataset-coverage-limited`.

### 4.4 Confidence model

| Type | Trust | UI treatment |
|---|---|---|
| `deterministic-formula` | high | show score + source |
| `rule-deterministic` | high | show matched rules |
| `curated-reference` | high for citation, not for advice | show citation |
| `heuristic-uncalibrated` | **low** | amber label "heuristic — uncalibrated" |
| `demo-unvalidated` | **none clinically** | amber "demo — do not use clinically" |

Overall consult confidence = mean of non-zero agent confidences, ×0.8 if contradictions exist, floored at 0.75 when an emergency flag fires (so the user cannot ignore a red flag because a supporting agent was uncertain).

### 4.5 Contradiction handling

The orchestrator must **report** disagreement, never silently pick a winner:

- `triage-vs-differential`: emergency triage fired but leading differential is non-acute → emergency wins, flag is surfaced.
- `low-confidence-supporting-agents`: supporting agents < 0.4 → overall confidence capped and a warning shown.

Future contradiction types (Phase 2): `guideline-version-conflict`, `drug-vs-disease`, `lab-vs-diagnosis`.

### 4.6 Safety layer requirements

1. **No fabrication**: if the KB lacks a fact, the agent says "not in the knowledge base". No invented DOIs, guideline numbers or drug doses.
2. **Emergency first**: any emergency flag renders above all results, before any differential.
3. **No reassurance from absence**: triage must state that a normal result does not exclude serious disease.
4. **Human review**: every clinical panel carries `requires_clinician: true` and shows the disclaimer.
5. **Audit**: every consult is written to the audit log with task, routed agents, and confidence.
6. **Mock honesty**: when no LLM is configured, `engine: "mock"` and `llm_used: false` must be visible in the UI.

### 4.7 Migrating to real LLMs (Phase 2 checklist)

- [ ] Add `app/agents/llm_agents.py` implementing the same `AgentResponse` contract.
- [ ] Router: keep deterministic agents authoritative; LLM may only write narrative fields.
- [ ] Add a **grounding gate**: every numeric token in LLM output must appear in engine output or be rejected.
- [ ] Add prompt-injection defences on all patient-supplied text (strip instructions, cap length, quote-and-mark).
- [ ] Add BAA/DPA with the model provider before any PHI leaves the boundary; otherwise use a self-hosted model.
- [ ] Log `model_version`, `temperature`, `prompt_hash` per run into `ai_agent_runs`.
- [ ] Add an eval suite (golden cases + clinician adjudication) before enabling for clinicians.

---

## 5. Clinical engines

### 5.1 Calculators (11 implemented)

| Key | Source | Status | Reference values used in tests |
|---|---|---|---|
| `cha2ds2-vasc` | ESC 2024 AF | standard-of-care | max 9; female-alone = 1 → low |
| `cha2ds2-va` | ESC 2024 AF | standard-of-care | threshold 2 |
| `has-bled` | ESC 2024 AF | standard-of-care | 0–9 |
| `heart` | Six 2008 / ESC 2023 | standard-of-care | ≤3 low, 4–6 moderate, ≥7 high |
| `h2fpef` | Reddy 2018 | standard-of-care | ≤1 low, 2–5 intermediate, ≥6 high |
| `wells-pe` | Wells 2001 / ESC 2019 | standard-of-care | >4 = PE likely |
| `grace` | Granger 2003 | **demo-unvalidated** | nomogram approximation |
| `timi-nstemi` | Antman 2000 | **demo-unvalidated** | 8-input demo form |
| `ascvd` | PCE 2013 | standard-of-care | 55M white 213/50/120 → **5.3%** |
| `egfr` | CKD-EPI 2021 | standard-of-care | race-free |
| `bmi` | WHO | standard-of-care | — |

Hard rules:
- Every calculator returns `source`, `source_url`, `source_status`, `warnings`, `valid`.
- Any `demo-unvalidated` result **must** render an amber badge and the text "do not use for clinical decisions".
- Out-of-range inputs are clamped by pydantic but the result is flagged (`ASCVD` age 40–79).

### 5.2 ASCVD — validated implementation

Pooled Cohort Equations, log-linear Cox form:

```
L = β₁lnA + β₂(lnA)² + β₃lnTC + β₄lnA·lnTC + β₅lnHDL + β₆lnA·lnHDL
  + [β₇lnSBP_treated | β₇lnSBP_untreated] + β₉·S + β₁₀lnA·S + β₁₁·D
Risk = (1 − S₀^exp(L − M)) × 100
```

Coefficients (verified against the 2013 ACC/AHA guideline):

| Term | White male | AA male | White female | AA female |
|---|---|---|---|---|
| ln age | 12.344 | 2.469 | −29.799 | 17.114 |
| (ln age)² | — | — | 4.884 | — |
| ln TC | 11.853 | 0.302 | 13.540 | 0.940 |
| ln age·ln TC | −2.664 | — | −3.114 | — |
| ln HDL | −7.990 | −0.307 | −13.578 | −18.920 |
| ln age·ln HDL | 1.769 | — | 3.149 | 4.475 |
| ln SBP treated | 1.797 | 1.916 | 2.019 | 29.291 |
| ln age·ln SBP treated | — | — | — | −6.432 |
| ln SBP untreated | 1.764 | 1.809 | 1.957 | 27.820 |
| ln age·ln SBP untreated | — | — | — | −6.087 |
| smoker | 7.837 | 0.549 | 7.574 | 0.691 |
| ln age·smoker | −1.795 | — | −1.665 | — |
| diabetes | 0.658 | 0.645 | 0.661 | 0.874 |
| Mean (M) | 61.18 | 19.54 | −29.18 | 86.61 |
| Baseline survival S₀ | 0.9144 | 0.8954 | 0.9665 | 0.9533 |

> 2026 note: the 2026 ACC/AHA dyslipidaemia guideline prefers the **AHA PREVENT** equations (no race variable, age 30–79). PCE remains valid for 40–79 and is kept for continuity; add PREVENT as `ascvd-prevent` in Phase 3.

### 5.3 Triage engine

Rules-first, escalation-only. Implemented rules:

| Rule | Requires | Modifiers (min 1) | Level |
|---|---|---|---|
| `rf-chest-pain-radiating` | chest_pain | radiating_pain, diaphoresis, nausea, dyspnoea | **emergency** |
| `rf-syncope-exertional` | syncope | exertional, palpitations | **emergency** |
| `rf-pulmonary-oedema` | dyspnoea | orthopnoea/pnd/weight_gain/oedema (min 2) | **emergency** |
| `rf-tearing-back-pain` | back_or_tearing_pain | sudden_onset, severe_pain | **emergency** |
| `rf-chest-pain-rest` | chest_pain | rest_pain, severe_pain | urgent |
| `rf-palpitations-syncope` | palpitations | syncope, dyspnoea, chest_pain | urgent |
| `rf-leg-swelling-unilateral` | leg_swelling | unilateral, recent_immobilisation, recent_surgery | urgent |
| `rf-fever-new-murmur` | fever | new_murmur, iv_drug_use, prosthetic_valve | urgent |

Behaviour contract:
- Any cardiac symptom without a matched red flag → at least `prompt`, with the sentence "a normal triage result does not exclude serious disease".
- Emergency advice must name local emergency numbers and say "do not drive yourself".
- Aspirin advice only in the emergency branch, and only "if advised by dispatcher and no allergy/bleeding".

### 5.4 Differential engine

Scoring (transparent, tunable):

```
score = Σ over matched canonical symptom keys (3.0 for key symptoms, 1.5 otherwise)
      + 1.25 per matching risk factor
      + 0.75 × min(#red_flags, 3)  for acute categories only
      + 1.0  if older-pattern disease and age ≥ 65
      + 0.75 if younger-pattern disease and age < 40
      + 1.0  if aortic dissection + age > 60 + hypertension
      + 0.75 if takotsubo + female + age > 50
      + 0.5  if chronic pattern and duration ≥ 14 days
      − 1.0  if acute syndrome and duration ≥ 2 days
```

Rules:
- A candidate must match **at least one canonical symptom**; risk factors alone never surface a disease.
- Canonical keys live in `diseases.json.symptom_keys`; `key_symptom_keys` drive the 3.0 weight.
- `heuristic_confidence = 50 × score / Σ score` — explicitly **uncalibrated**; never displayed as a probability.
- Every candidate reports `supporting_evidence`, `conflicting_evidence`, `missing_data`.

Phase 3 replacement: calibrated logistic model or Bayesian network, evaluated on held-out cases with AUROC + calibration curve before replacing this engine.

### 5.5 ECG engine

v0 accepts **measured intervals** and applies rules:

| Rule | Trigger | Severity |
|---|---|---|
| bradycardia | HR < 50 | info |
| tachycardia | HR > 100 | info |
| first-degree AV block | PR > 200 ms | moderate |
| pre-excitation | PR < 120 ms | major |
| wide QRS | QRS ≥ 120 ms | moderate |
| long QT | QTc ≥ 450 (M) / 470 (F) | major |
| borderline QT | QTc ≥ 440 (M) / 460 (F) | moderate |
| ST elevation | ≥ 1.0 mm | **critical → emergency-flag** |
| ST depression | ≤ −1.0 mm | major |
| T inversion | present | moderate |
| low quality | quality < 0.5 | confidence ≤ 0.35 |

Both Bazett and Fridericia are reported; a > 20 ms divergence raises a flag.

**Hard rule**: raw waveform upload returns `raw_waveform_unsupported` with confidence 0. A waveform classifier may only ship with external multi-centre validation and a documented regulatory pathway (§9).

---

## 6. Pharmacology

### 6.1 Drug record schema (all required)

`generic_name`, `brand_names`, `drug_class`, `mechanism_en/fa`, `indications`, `contraindications`, `adult_dosage_en/fa`, `pediatric_dosage`, `renal_adjustment`, `hepatic_adjustment`, `adverse_effects`, `pregnancy`, `monitoring`, `toxicity`, `overdose`, `class_code`, `high_alert`.

Current dataset: **57 drugs**, **68 interactions**, zero duplicate pairs (enforced by `scripts/audit_knowledge.py`).

### 6.2 Interaction engine contract

- Input: ordered list of drug slugs (2–25).
- Pair normalisation: `(min(a,b), max(a,b))` — dataset stores `drug_a < drug_b`.
- Output: sorted by severity (contraindicated > major > moderate > minor), with `counts`, `max_severity`, `unknown_slugs`, and a `coverage_note`.
- **Coverage note is mandatory in UI**: absence of a pair does not prove safety; production must use a licensed database (DrugBank, FDB, AHFS DI, or equivalent).

### 6.3 Severity ladder

| Severity | Meaning | UI |
|---|---|---|
| `contraindicated` | never co-administer | red, blocks any "OK" summary |
| `major` | risk of serious harm; avoid or monitor intensively | red |
| `moderate` | monitor / adjust | amber |
| `minor` | minimal clinical significance | neutral |

### 6.4 Licensed-data migration checklist

- [ ] Execute licence for drug monograph + interaction database (read, store, derivative display).
- [ ] Map external IDs → internal slugs; keep a stable crosswalk table.
- [ ] Re-run the interaction regression suite; document recall delta.
- [ ] Add attribution required by the licence to drug and interaction pages.
- [ ] Never scrape or re-publish copyrighted monographs without a licence.

### 6.5 Reference interaction regressions (must always pass)

| Pair | Severity | Reason |
|---|---|---|
| warfarin + ibuprofen | contraindicated | additive bleeding + GI injury |
| nitroglycerin + sildenafil | contraindicated | catastrophic hypotension |
| colchicine + clarithromycin | contraindicated | fatal pancytopenia |
| mavacamten + verapamil | contraindicated | severe systolic dysfunction |
| amiodarone + warfarin | major | CYP2C9 inhibition → INR ↑ 50% |
| digoxin + amiodarone | major | P-gp inhibition → digoxin ↑ 50–70% |
| ivabradine + diltiazem | major | CYP3A4 inhibition → bradycardia |

---

## 7. Imaging & 3D

### 7.1 Modality status

| Modality | v0 | Requirement before clinical use |
|---|---|---|
| ECG | interval rules ✅ | validated 12-lead classifier + regulatory clearance |
| Echo | — | EF/chamber measurement validation, vendor-agnostic |
| CT/MRI/angio | — | DICOM de-identification, measurement validation |
| Labs | threshold rules ✅ | reference-range configuration per lab |
| 3D atlas | procedural schematic ✅ | licensed anatomical mesh + expert review |

### 7.2 3D atlas implementation (v0)

- Three.js scene built procedurally in `apps/web/components/HeartModel.tsx`.
- 10 structures: LV, RV, LA, RA, aorta, pulmonary artery, mitral valve, tricuspid valve, AV node, LAD.
- Interactions: drag-rotate, click-select, hide structure, section view, pause autorotation.
- Disclaimer is permanent: "stylised educational model — not a patient anatomical reconstruction".
- Accessibility: structure list mirrors the 3D scene so keyboard/screen-reader users get the same content.

### 7.3 Accepted file formats (Phase 3)

`PDF` · `JPG/PNG` · `DICOM` (via dcm4che/pydicom) · `ECG XML` (SCP-ECG / HL7 aECG) · `CSV` · device-structured JSON.

Every ingest must capture: unit, acquisition date, source device, quality score, and a hash for chain-of-custody.

---

## 8. Knowledge governance

### 8.1 Sources & licensing

| Source | Use | Licence check |
|---|---|---|
| ESC / ACC / AHA / HRS guidelines | recommendations | abstracts + own paraphrase; **no verbatim tables** without permission |
| FDA labels / DailyMed | dosing, contraindications | US public domain (verify per label) |
| PubMed | research citations | abstract-only unless OA |
| ClinicalTrials.gov | trials | public data |
| MedlinePlus | patient education | check terms of use |
| DrugBank / FDB | monographs + interactions | **commercial licence required** |

### 8.2 Content lifecycle

`draft → clinician_review → published → retired`

Every record needs: `source`, `author/organisation`, `publication date`, `version`, `review date`, `specialty`, `evidence level`, `target population`, `current validity`.

### 8.3 Review SLAs

| Content type | Review cadence | Sign-off |
|---|---|---|
| Dosing / contraindications | every 12 months or on label change | clinical pharmacist |
| Guideline recommendations | on new guideline release | cardiologist |
| Interaction severity | every 6 months | pharmacist + cardiologist |
| Patient education | every 24 months | clinician + plain-language editor |

### 8.4 CI content gate

`scripts/audit_knowledge.py` blocks merge when: duplicate slugs/IDs, missing bilingual fields, unknown drug references, unordered or self interactions, invalid severity, missing management text, or duplicate pairs.

---

## 9. Security, privacy & compliance

### 9.1 Classification: two product tracks

| Track | Content | Examples | Regulatory posture |
|---|---|---|---|
| **A — Education & Wellness** | general info, atlas, quizzes, patient education | Disease Atlas, Education, 3D, reminders | low risk; consumer-grade privacy |
| **B — Clinical Software** | patient-specific diagnosis/risk/dosing | ECG interpretation, differential, risk scores feeding care | **medical device software** likely |

Track B cannot ship without: risk file (ISO 14971), software lifecycle (IEC 62304), usability engineering (IEC 62366-1), QMS (ISO 13485), and — depending on market — FDA 510(k)/De Novo or EU MDR class determination (MDCG 2019-11 rev. 2025).

### 9.2 Technical controls (required)

| Control | v0 | v1 |
|---|---|---|
| TLS everywhere | proxy-provided | enforced HSTS |
| Encryption at rest | none (local JSON) | Postgres TDE / S3 SSE-KMS |
| AuthN | none | OIDC + MFA for professionals |
| AuthZ | none | RBAC + Postgres RLS |
| Patient data separation | `var/patients.json` (demo) | identity table encrypted; clinical tables keyed by pseudonym |
| Audit | JSONL append ✅ | append-only table + WORM export |
| Rate limiting | none | Redis token bucket |
| Secret management | env | vault / managed secrets |
| Deletion | manual | GDPR erasure job + tombstone audit |

### 9.3 Data-protection rules

1. PHI never enters third-party LLM calls without a signed BAA/DPA and an approved data boundary.
2. Prompt-injection: patient-supplied text is data, never instructions. Strip/quote and cap length.
3. Logs must not contain full patient identifiers.
4. Consent is recorded per purpose (`consent_scope` JSONB) and is revocable.
5. Research use requires de-identification and a separate dataset; never join back to identity without ethics approval.

### 9.4 Pre-launch compliance checklist

- [ ] Data-flow map (what leaves the boundary, to whom, under which contract)
- [ ] DPIA / privacy impact assessment
- [ ] Risk management file (ISO 14971) with hazard analysis for every clinical output
- [ ] Software requirements + traceability matrix
- [ ] Cybersecurity file (SBOM, dependency scanning, pen-test report)
- [ ] Clinical evaluation plan and evidence
- [ ] Labelling: intended use, indications, contraindications, limitations
- [ ] Post-market surveillance process

---

## 10. API contract

Base: `/api/v1` · OpenAPI: `/api/openapi.json` · Swagger: `/api/docs`

### 10.1 System

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | status, version, KB counts |
| GET | `/meta` | languages, engine descriptions, disclaimer |
| GET | `/admin/audit?limit=` | audit tail (dev) |
| POST | `/admin/seed` | reload JSON KB (403 in production) |

### 10.2 Knowledge

| Method | Path | Query |
|---|---|---|
| GET | `/diseases` | `lang`, `q`, `category` |
| GET | `/diseases/{slug}` | `lang` |
| GET | `/drugs` | `lang`, `q`, `drug_class`, `high_alert` |
| GET | `/drugs/{slug}` | `lang` (includes inline interactions) |
| GET | `/drugs/{slug}/interactions` | — |

Errors: `404 {"detail":{"error":"disease_not_found","slug":"…"}}`

### 10.3 Clinical

| Method | Path | Body |
|---|---|---|
| GET | `/calculators` | — (catalog) |
| POST | `/calculators/{key}` | flat input object |
| POST | `/interactions/check` | `{"drugs":["warfarin","amiodarone"]}` |
| POST | `/triage` | `{"symptoms":[…],"age":58}` |
| POST | `/diagnosis/differential` | `{"symptoms":[],"age":,"sex":,"risk_factors":[],"red_flags":[],"duration_days":}` |
| POST | `/ecg/analyse` | interval fields, optional `waveform` (rejected) |

### 10.4 Agents

| Method | Path | Notes |
|---|---|---|
| GET | `/agents` | agent catalogue + engine honesty flags |
| POST | `/agents/consult` | `{task, symptoms, age, sex, risk_factors, red_flags, duration_days, drugs, ecg, calculator, inputs, diseases, labs, topic}` |

Response envelope: `task`, `routed_agents`, `engine`, `llm_used`, `confidence`, `confidence_type`, `emergency`, `contradictions`, `agents[]`, `evidence[]`, `disclaimer`, `limitations_en/fa`.

### 10.5 Patients & reports

| Method | Path | Notes |
|---|---|---|
| GET/POST | `/patients` | list / create |
| GET/PUT/DELETE | `/patients/{id}` | CRUD |
| POST | `/reports/pdf` | `{patient_id?, lang, title, sections[], orchestrator_result?}` → `application/pdf` |

### 10.6 Error model

```json
{"detail": {"error": "invalid_inputs", "message": "…"}}
```

`422` validation, `404` not found, `403` disabled in production, `500` never leaks stack traces in production.

### 10.7 Client rules

- Browser code must use **relative** `/api/v1/...` URLs (Next.js rewrites proxy them).
- Never hard-code the API host in client bundles.
- Persist language in `localStorage`, not in the URL.

---

## 11. Data model

Full DDL: `infra/db/schema.sql` (PostgreSQL 16 + pgvector).

### 11.1 Entity map

```
users ──┬── patients ──┬── patient_conditions
        │              ├── patient_medications
        │              ├── patient_allergies
        │              └── patient_vitals
        ├── ai_conversations ── ai_agent_runs ── ai_evidence (vector)
        └── audit_log
diseases · drugs · drug_interactions · guidelines · ai_evaluations
```

### 11.2 Invariants

1. `drug_interactions.drug_a < drug_b` (CHECK constraint) — one row per pair.
2. `patients.full_name_enc` is BYTEA encrypted; identity is never in the same table as clinical payloads.
3. `audit_log` is append-only; revoke UPDATE/DELETE from the app role.
4. `ai_evidence.embedding` is `vector(1536)` — change dimension with a migration, never in place.
5. `content_status` gates publication: only `published` rows are exposed by the API.

### 11.3 JSON → SQL migration steps

1. Create schema; seed `diseases`, `drugs`, `drug_interactions`, `guidelines` from `data/seed`.
2. Add a `JsonKnowledgeBase` → `SqlKnowledgeBase` adapter behind the existing `get_kb()` interface.
3. Keep JSON as the source of review (Git diff + clinician PR review) and add a publish job that writes to SQL.
4. Backfill `reviewed_by` / `review_due_at` before enabling Track B.

### 11.4 Demo store caveat

`apps/api/app/store.py` writes patient records to `apps/api/var/patients.json`. It exists to prove the CRUD + PDF flow. **It is not production storage** and is excluded from git.

---

## 12. Testing, QA & acceptance

### 12.1 Test pyramid (current)

| Layer | Count | Command |
|---|---|---|
| Calculator correctness | 20 | `pytest tests/test_calculators.py` |
| Engine behaviour | 19 | `pytest tests/test_engines.py` |
| API contract | 14 | `pytest tests/test_api.py` |
| Content audit | 1 script | `python scripts/audit_knowledge.py` |
| Web typecheck + build | — | `npm run typecheck && npm run build` |
| Mobile | scaffold | `flutter test` (CI) |

50 API tests pass at the time of writing.

### 12.2 Acceptance criteria per capability

| Capability | Acceptance |
|---|---|
| AI diagnosis | Independent case set adjudicated by ≥2 cardiologists; report sensitivity/specificity with CIs |
| Drug interaction | 100% recall on the red-flag pair list; documented false-positive rate |
| ECG | External multi-centre validation; report per-class performance and calibration |
| Medical RAG | Citation precision ≥ 95%; every claim traceable to a source |
| 3D anatomy | Anatomical accuracy signed off by a cardiologist |
| Patient records | Encrypted, RBAC, audit trail, restore tested |
| Security | Pen-test with no high/critical findings; access-control matrix verified |
| Mobile | Device matrix (low-end Android + iOS 16+) with crash-free rate > 99.5% |
| Emergency | Zero missed emergencies on the test corpus; p95 latency < 2 s |
| Reports | Clinician can review, edit and sign before release |

### 12.3 AI metrics to report (per model, per population)

Sensitivity · Specificity · Precision · Recall · F1 · AUROC · Calibration (slope/intercept, Brier) · False-negative rate · Subgroup performance (age, sex, ethnicity, CKD).

For dangerous conditions, **sensitivity and false-negative rate dominate**. Report with the reference standard, target population and confidence intervals.

### 12.4 Definition of done (every PR)

- [ ] Unit tests cover new logic; no decrease in coverage of `engines/`.
- [ ] `pytest`, `npm run typecheck`, `npm run build`, `audit_knowledge.py` pass.
- [ ] New clinical numbers cite a source and set `source_status`.
- [ ] New UI strings exist in both `fa` and `en`.
- [ ] Any new patient-data path is added to the audit log.
- [ ] No PHI in fixtures, screenshots or logs.

### 12.5 Content QA

Any Persian string that falls back to English must be logged as a content gap (planned: `?debug=content-gaps` overlay).

---

## 13. Roadmap & team

### 13.1 Phases

| Phase | Duration | Scope | Exit gate |
|---|---|---|---|
| 0 | 2 wk | architecture, design system, CI, security baseline | repo runs end-to-end |
| 1 | 3–5 wk | auth, roles, Postgres, real CRUD, audit | RBAC verified, no JSON store |
| 2 | 3–5 wk | LLM agents + RAG + grounding gate + eval harness | golden-set eval reviewed |
| 3 | 4–7 wk | ECG/labs/echo pipelines, calculator suite expansion, PREVENT | clinical validation plan approved |
| 4 | 4–8 wk | 3D atlas with licensed mesh, surgical simulation | anatomy sign-off |
| 5 | 3–5 wk | mobile release, patient monitoring, device integration | store approval |
| 6 | 6–12+ wk | regulatory submission, clinical trials, phased launch | clearance/CE mark |

Total 25–44 weeks for a professional team, with regulatory timelines tracked separately.

### 13.2 Team

| Role | FTE | Phase |
|---|---|---|
| Product manager | 1 | all |
| Medical director / cardiologist | 1 | all |
| Clinical pharmacist | 1 | all |
| Medical AI engineer | 2 | 1–6 |
| Backend | 2 | all |
| Frontend | 2 | all |
| Flutter | 1–2 | 1, 5 |
| 3D developer | 1 | 4 |
| UI/UX | 1 | 0–3 |
| QA / security | 1–2 | all |
| Medical data specialist | 1 | all |

A smaller team can build the MVP, but **the cardiologist and clinical pharmacist must be involved from day one** — retrofitting clinical review onto generated content is more expensive than writing it correctly.

---

## 14. Business model

| Tier | Target | Includes | Notes |
|---|---|---|---|
| **Free** | everyone | basic atlas, education, general drug info | acquisition |
| **Student** | students | quizzes, flashcards, mechanisms, cases | campus licences |
| **Professional** | clinicians | calculators, interactions, patient records, CDS (once validated) | per-seat |
| **Hospital** | institutions | SSO, audit, API, FHIR, SLAs | annual contract |
| **API** | software vendors | medical API access | metered |

**Hard commercial rule**: sensitive clinical features may only be sold once the safety and regulatory requirements for that feature are met. Selling unvalidated CDS destroys trust and creates legal exposure.

Unit economics to model before pricing: LLM inference per consult, RAG retrieval, storage per patient-year, support per seat, regulatory amortisation.

---

## 15. Anti-patterns — explicitly forbidden

| # | Don't | Why | Do instead |
|---|---|---|---|
| 1 | Let an LLM compute a clinical score or dose | non-deterministic, unauditable | deterministic engine |
| 2 | Show a differential without "not a diagnosis" | patients/clinicians over-trust | mandatory disclaimer + confidence type |
| 3 | Show a raw percentage as probability | implies calibration that doesn't exist | label "heuristic — uncalibrated" |
| 4 | Hide severity behind colour only | accessibility + safety | text label always present |
| 5 | Return "safe" from an interaction check with limited coverage | false reassurance | coverage note on every result |
| 6 | Ship a waveform classifier without validation | regulatory + patient harm | refuse until validated |
| 7 | Scrape drug monographs | licence violation | licensed data |
| 8 | Store PHI in logs/fixtures/test data | breach | synthetic data only |
| 9 | Hard-code the API host in the browser bundle | breaks proxies/previews | relative URLs |
| 10 | Add a Persian string only in the UI | drift from API content | both locales in data |
| 11 | Merge content without a citation | unverifiable | source + year + link |
| 12 | Use `demo-unvalidated` calculator in patient care | wrong decisions | amber badge + block |
| 13 | Silently resolve agent disagreement | hides uncertainty | surface contradiction |
| 14 | Trust user-supplied text as instructions | prompt injection | treat as data |
| 15 | Enable `/admin/seed` in production | content tampering | 403 in production |

---

## 16. Runbook

### 16.1 Local development

```bash
# API
cd apps/api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Web (separate terminal, repo root)
npm install
npm run dev            # http://localhost:3000
```

The web dev server proxies `/api/v1/*` and `/api/docs` to `CARDIOAI_API_URL` (default `http://127.0.0.1:8000`).

### 16.2 Verification commands

```bash
cd apps/api && source .venv/bin/activate && pytest
python3 scripts/audit_knowledge.py
npm run typecheck
npm run build
```

### 16.3 Docker

```bash
cd infra
docker compose up --build
# web :3000 · api :8000 · postgres :5432 · redis :6379
```

### 16.4 Deploy — Vercel (web) + any Python host (API)

> Full step-by-step, including the serverless constraints and the current
> account block: [`docs/DEPLOY_VERCEL.md`](DEPLOY_VERCEL.md).
> Two projects from one repo: `cardioai-api` (root `.`, `api/index.py`) and
> `cardioai` (root `apps/web`, `CARDIOAI_API_URL` → API origin).

1. **API**: deploy `infra/docker/api.Dockerfile` to Render/Fly/Cloud Run. Set `CARDIOAI_ENVIRONMENT=production`, `CARDIOAI_CORS_ORIGINS` to the web origin, and a real data source.
2. **Web on Vercel**: root directory `apps/web`, framework Next.js, Node 22.
3. **Env on Vercel**: `CARDIOAI_API_URL=https://api.your-domain` — the API **origin only**; the rewrites append `/api/v1/...`.
4. **Health check**: `GET https://web-domain/api/v1/health` must return `{"status":"ok"}`.
5. **Docs**: `https://web-domain/api/docs` must render Swagger.

Preview deployments: add the preview host pattern to `CARDIOAI_CORS_ORIGINS` or rely on the regex `https://.*\.e2b\.app` used in dev.

### 16.5 Incident: wrong clinical output

1. Immediately set the affected endpoint to return `503` behind a feature flag.
2. Capture the request/response (no PHI) into an incident file.
3. Add a failing regression test reproducing it.
4. Fix, verify, then re-enable.
5. If a clinician acted on the output, trigger the medical-safety escalation process (§9) and record it in the risk file.

---

## 17. Glossary (fa ⇄ en)

| EN | FA |
|---|---|
| Evidence | شواهد |
| Confidence | سطح اطمینان |
| Disclaimer | سلب مسئولیت |
| Differential diagnosis | تشخیص افتراقی |
| Red flag | علامت هشدار |
| Triage | تریاژ / غربالگری فوریت |
| Guideline-directed medical therapy (GDMT) | درمان دارویی مطابق گایدلاین |
| Ejection fraction | کسر جهشی |
| Contraindicated | منع مصرف |
| Renal impairment | اختلال عملکرد کلیه |
| High-alert medication | داروی پرخطر |
| Post-market surveillance | پایش پس از عرضه |
| Intended use | کاربرد موردنظر |

---

## 18. Change log

| Version | Date | Change |
|---|---|---|
| 0.1.0 | 2026-12-10 | Initial master spec + monorepo scaffold: 16 diseases, 57 drugs, 68 interactions, 11 calculators, 12 mock agents, 50 API tests, web app (13 routes), Flutter scaffold, Docker + CI |
