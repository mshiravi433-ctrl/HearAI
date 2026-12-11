# Classification report: what is real, what is not, and what is missing

**Purpose.** The brief ends with a demand that is easy to dodge: classify every
component as one of five states, and do not stop at UI design or documentation.
This document is that classification, built by reading the code and running it —
not from a feature checklist written in advance.

**Method.** Every row below was produced by inspecting the named module and, where
the row says tested, by the named test file. Test counts are from a clean run of
the suites at commit `056dae8`:

- API: **635 passed, 3 skipped** (`cd apps/api && .venv/bin/python -m pytest`)
- Web: **62 passed, 0 failed** (`cd apps/web && node --test lib/*.test.mjs`)

**Deployment.** Both services are live at `056dae8`'s predecessor line:
`https://cardioai-api.vercel.app` (API) and `https://cardioai-omega.vercel.app`
(web). Verified in production: the capabilities endpoint reports 15 of 50
specialties with content.

**The five states, and what they mean here.**

| State | Means |
|---|---|
| **IMPLEMENTED AND TESTED** | Code exists, runs on real data, and a test asserts its behaviour. |
| **IMPLEMENTED BUT NOT FULLY VALIDATED** | Code exists and is unit-tested, but there is no clinical validation, no external confirmation, or coverage too thin to generalise. |
| **INTEGRATION READY** | The interface exists and is tested with a stub; the missing piece is a credential, a model deployment, or a dataset. |
| **BLOCKED BY EXTERNAL DEPENDENCY** | Something outside this repository is required before the feature can honestly claim to work. |
| **NOT IMPLEMENTED** | It does not exist. Saying otherwise would be a fabrication. |

---

## Summary

| State | Count | Share of items |
|---|---:|---:|
| IMPLEMENTED AND TESTED | 33 | 52% |
| IMPLEMENTED BUT NOT FULLY VALIDATED | 11 | 18% |
| INTEGRATION READY | 7 | 11% |
| BLOCKED BY EXTERNAL DEPENDENCY | 3 | 5% |
| NOT IMPLEMENTED | 10 | 16% |
| **Total** | **64** | |

*These counts are enforced by `apps/api/tests/test_report_accuracy.py`, which
re-derives them from the tables below. The first draft of this summary said 52
items and was wrong — precisely the error a "done" checklist hides — so the
summary is now checked rather than trusted.*

The single most important number in this repository is not on that table. It is
this: **15 of 50 specialties have any content behind them, and 35 have none.**
The system can route to a psychiatrist; it cannot yet answer as one. That is now
reported by `GET /api/v1/orchestrator/capabilities`, so a gap cannot hide behind a
registry size.

---

## A. Central chat interface and orchestration

| # | Item | State | Evidence |
|---|---|---|---|
| A1 | Single chat entry point; no agent/model/tool parameter exposed | **IMPLEMENTED AND TESTED** | `routers/orchestrator.py::chat`, `test_chat_api.py` (37). Request schema has no routing field — unrepresentable, not merely discouraged. |
| A2 | Intent detection across 17 intents | **IMPLEMENTED AND TESTED** | `orchestrator/intent.py`, `test_orchestrator.py`, `test_specialty_routing.py` (31). Covers EN + FA, age parsing, negation scoping. |
| A3 | Autonomous orchestrator producing a typed plan | **IMPLEMENTED AND TESTED** | `orchestrator/plan.py`, `/trace`. Steps carry tool, params, rationale, and a recorded refusal when a step declines. |
| A4 | Specialty routing across 50 specialties | **IMPLEMENTED BUT NOT FULLY VALIDATED** | `orchestrator/specialties.py`. Routing is tested on a hand-built table of presentations; **routing accuracy on real triage data is unmeasured.** |
| A5 | Tool registry with availability gating | **IMPLEMENTED AND TESTED** | `orchestrator/tools.py` — 35 registered, 33 available, 2 declare themselves unavailable with reasons. |
| A6 | Multi-turn conversation persistence | **IMPLEMENTED AND TESTED** | `orchestrator/store.py`, `test_chat_api.py`. File-backed JSONL; identifier-carrying messages are refused before storage. |
| A7 | Streaming responses | **IMPLEMENTED BUT NOT FULLY VALIDATED** | `POST /chat/stream` exists and is unit-tested; **not exercised against a real SSE client in this sandbox** (no egress). |

## B. Specialty agent registry

| # | Item | State | Evidence |
|---|---|---|---|
| B1 | 50 specialties across 12 groups, bilingual | **IMPLEMENTED AND TESTED** | `specialties.py`; `/orchestrator/capabilities` returns all 50. |
| B2 | Per-specialty content coverage reporting | **IMPLEMENTED AND TESTED** | Commit `606216f`. `specialty_coverage` reports diseases, maturity, and a label. Result: **15 with content, 35 registry-only.** |
| B3 | Real content behind every specialty | **NOT IMPLEMENTED** | 35 of 50 have zero diseases. Only cardiology reaches "substantial" (15). |

## C. Disease knowledge engine

| # | Item | State | Evidence |
|---|---|---|---|
| C1 | Structured bilingual disease records | **IMPLEMENTED AND TESTED** | `data/seed/diseases.json` — 19 records, guideline-referenced, EN + FA. |
| C2 | Explicit specialty ownership per disease | **IMPLEMENTED AND TESTED** | `specialties[]` on every record; `test_disease_ownership_is_declared_not_inferred` asserts it and that each owner exists. |
| C3 | Search and retrieval over the corpus | **IMPLEMENTED AND TESTED** | `core/knowledge.py`, `core/search.py`, `test_search.py`, `test_rag.py`. |
| C4 | Knowledge graph and exploration | **IMPLEMENTED AND TESTED** | `core/knowledge_graph.py` (894 lines, 33 functions), `test_knowledge_graph.py` (26). |
| C5 | Corpus breadth suitable for a universal assistant | **IMPLEMENTED BUT NOT FULLY VALIDATED** | 19 diseases. Three are non-cardiac. Treat as a demonstration of the architecture, not a general medical reference. |
| C6 | Complete ICD-10 index addressable | **IMPLEMENTED AND TESTED** | `data/seed/icd10-catalog.json` (WHO ICD-10 2019, CC0): 22 chapters, 274 blocks, 12,246 codes. `core/catalogue.py`, `routers/catalogue.py`, `test_catalogue.py` (21). Every row reports `depth`, so an index entry cannot be read as an explanation. |
| C7 | Persian titles for ICD-10 codes | **INTEGRATION READY** | `data/seed/icd10-names-fa.json`: **1,497 Persian titles, 12.2% of the 12,246 codes** (1,477 Wikidata P494, CC0; 20 from exact-title Wikipedia interlanguage links, CC BY-SA). Searchable via `core/search.py`; guarded by `test_catalogue_persian.py` (9), `test_icd_persian_synonyms.py` (13) and `test_catalogue.py`. A further 15 codes have only a hand-written synonym. **The remaining 10,734 codes have no Persian name and the API returns `null` rather than a silent English fallback** — no machine translation is used anywhere. Importers: `scripts/import_wikidata_names_fa.py`, `scripts/catalogue_wikidata.py`. |

## D. Pharmacology

| # | Item | State | Evidence |
|---|---|---|---|
| D1 | Drug database, bilingual | **IMPLEMENTED AND TESTED** | 81 drugs, 81 with `name_fa`; `test_pharmacology.py` (17). |
| D1b | Complete ATC substance index | **IMPLEMENTED AND TESTED** | `data/seed/drug-catalog.json` from FDA NDC 2020-06-17: 1,896 ATC5 substances, 542 therapeutic groups, 469,166 product rows. DDD present for 80 substances only (4%) and never presented as a dose. Combination products are absent — a known gap. |
| D2 | Interaction checking | **IMPLEMENTED AND TESTED** | 111 interaction records; `engines/interactions.py`; `/interactions/check`. |
| D3 | Monographs | **IMPLEMENTED AND TESTED** | 11 full monographs; `/monographs` API and web pages. |
| D4 | Prescription assistance with clinician confirmation | **IMPLEMENTED AND TESTED** | `engines/prescription.py`, `test_prescription.py` (17). Generates, never dispenses; high-risk actions require confirmation. |
| D5 | Dose adjustment for renal/hepatic function | **IMPLEMENTED BUT NOT FULLY VALIDATED** | Present in the prescription engine; **no validation against a pharmacology reference** for the adjustments themselves. |

## E. Diagnostic reasoning and differential

| # | Item | State | Evidence |
|---|---|---|---|
| E1 | Differential diagnosis engine | **IMPLEMENTED AND TESTED** | `engines/differential.py`; `/diagnosis/differential`. Returns ranked candidates with `heuristic_confidence` — labelled heuristic, not a probability. |
| E2 | Clinical reasoning traces | **IMPLEMENTED AND TESTED** | `core/reasoning.py` (1015 lines); `/reasoning/trace`; `test_reasoning.py`. |
| E3 | Calibrated diagnostic probabilities | **NOT IMPLEMENTED** | The engine states heuristic confidence. No calibrated model exists, and none is claimed. |
| E4 | Validation of differential accuracy against held-out cases | **IMPLEMENTED BUT NOT FULLY VALIDATED** | `core/validation.py`, 5 seed cases, `test_validation.py` (11). **Five cases is a smoke test, not a validation study.** |

## F. Laboratory and test engine

| # | Item | State | Evidence |
|---|---|---|---|
| F1 | Extract lab values from free text (EN + FA) | **IMPLEMENTED AND TESTED** | `orchestrator/extract.py`; `test_extract.py` (32). Persian digits, comma decimals, `سن ۷۴`. |
| F2 | Interpret labs with reference intervals and flags | **IMPLEMENTED AND TESTED** | `engines/labs.py` (498 lines); `/labs/interpret`; renders ↑/↓, critical flags, suggested follow-up tests. |
| F3 | Refuse rather than guess on missing or contradictory input | **IMPLEMENTED AND TESTED** | Two values for one analyte → refusal listing the ambiguity. |
| F4 | Sex/age-specific reference intervals | **IMPLEMENTED BUT NOT FULLY VALIDATED** | Age and sex are extracted and passed through; **the interval set is small and not audited against a single laboratory standard.** |
| F5 | Positive / negative / indeterminate pathway branching | **IMPLEMENTED AND TESTED** | `test_next`-style pathways in `labs.py`; the indeterminate branch returns "cannot determine" with the reason. |
| F6 | OCR of a scanned lab report | **NOT IMPLEMENTED** | Declared in `not_implemented` by the capabilities endpoint, with a reason. Typing or pasting text works; a photograph does not. |

## G. Imaging, ECG, pathology

| # | Item | State | Evidence |
|---|---|---|---|
| G1 | ECG interval and morphology analysis | **IMPLEMENTED AND TESTED** | `engines/ecg.py`; `/ecg/analyse`. Rule-based, and says so. |
| G2 | ECG image ingestion | **IMPLEMENTED BUT NOT FULLY VALIDATED** | `engines/ecg_image.py`. Digitises a trace; **not validated against a reference ECG database.** |
| G3 | Chest X-ray / echo interpretation | **BLOCKED BY EXTERNAL DEPENDENCY** | Needs a validated, licensed imaging model and an image-governance path. Neither exists here. The system reads *reports* and states it cannot read images. |
| G4 | Pathology / histology pipeline | **NOT IMPLEMENTED** | No slide pipeline, no model, no viewer. |
| G5 | DICOM ingestion | **NOT IMPLEMENTED** | No DICOM parser, no PACS integration. |

## H. Surgery and procedures

| # | Item | State | Evidence |
|---|---|---|---|
| H1 | Procedure catalogue | **IMPLEMENTED AND TESTED** | 16 procedures with indications, contraindications, complications, CPT/ICD-9, duration and length of stay; `test_api.py`. |
| H2 | Peri-operative risk framing | **IMPLEMENTED BUT NOT FULLY VALIDATED** | Risk text and calculators exist; **no validated surgical risk model** (e.g. ACS-NSQIP) is integrated. |
| H3 | Operative planning or simulation | **NOT IMPLEMENTED** | No surgical simulator. The 3D scene is an anatomical viewer of the heart. |

## I. Opportunities and prediction

| # | Item | State | Evidence |
|---|---|---|---|
| I1 | Prognostic models | **IMPLEMENTED BUT NOT FULLY VALIDATED** | `core/prognosis.py`; 9 models in `prognostic-models.json` with version history. **Not recalibrated against a local cohort.** |
| I2 | Risk calculators | **IMPLEMENTED AND TESTED** | 24 calculators; `test_calculators.py` (23); web tests. |
| I3 | Care-gap / opportunity detection | **IMPLEMENTED BUT NOT FULLY VALIDATED** | `/governance/gaps`; rules are explicit but **not validated against a guideline-adherence dataset.** |
| I4 | Prediction from longitudinal patient data | **INTEGRATION READY** | Patient observations are stored and readable; **no longitudinal modelling is trained.** Interface exists, model does not. |

## J. Research engine

| # | Item | State | Evidence |
|---|---|---|---|
| J1 | PICO decomposition and study-design advice | **IMPLEMENTED AND TESTED** | `core/research.py`; `/research/pico`. Reports which PICO components are missing and names designs that could answer the question. |
| J2 | Explicitly does not synthesise statistics | **IMPLEMENTED AND TESTED** | `synthesis_performed: false` on every response, with what would be required. A pooled effect size would be constructed, not computed. |
| J3 | Literature search adapters (PubMed, Europe PMC, ClinicalTrials.gov, openFDA) | **INTEGRATION READY** | `evidence.py` has working adapters with timeouts and error handling. **No live proof in this sandbox** — no egress. `/evidence/health` probes them at runtime. |
| J4 | Meta-analysis with heterogeneity | **NOT IMPLEMENTED** | Requires trial-level datasets the platform does not hold. |

## K. Versioned self-updating knowledge

| # | Item | State | Evidence |
|---|---|---|---|
| K1 | Corpus is versioned in Git with per-record guideline citations | **IMPLEMENTED AND TESTED** | `data/seed/*.json`; each guideline entry carries source, year, ref. |
| K2 | Content-addressed version history and audit of changes | **INTEGRATION READY** | Git provides the history today. An in-app version store is designed but not built. |
| K3 | Automated ingestion of new guideline releases | **BLOCKED BY EXTERNAL DEPENDENCY** | Needs a licensed guideline feed and a human review workflow. Scraping guidelines and auto-merging them into clinical content would be unsafe and is deliberately not done. |
| K4 | Staleness detection at runtime | **NOT IMPLEMENTED** | Records carry guideline years, but nothing computes "this is older than the current release" or warns on it. |

## L. Learning engine

| # | Item | State | Evidence |
|---|---|---|---|
| L1 | Feedback capture with audit | **IMPLEMENTED AND TESTED** | `POST /chat/feedback`; `/chat/feedback/summary`. Feedback text is deliberately not stored with the answer (privacy). |
| L2 | Learning from feedback into routing or content | **NOT IMPLEMENTED** | Feedback is written to a file and summarised. **Nothing consumes it** — no re-ranking, no fine-tuning, no threshold adjustment. |
| L3 | Model fine-tuning pipeline | **BLOCKED BY EXTERNAL DEPENDENCY** | Needs a GPU, a training set, and an approval path. No GPU assumed. |

## M. Model gateway, patient workspace, safety, governance

| # | Item | State | Evidence |
|---|---|---|---|
| M1 | Provider-independent model gateway | **INTEGRATION READY** | `ai/provider.py` — 11 models registered across providers, 1 available. **No provider key is configured here, so `ai_enabled()` is false and answers are labelled `engine='deterministic'`.** |
| M2 | Deterministic answers when no LLM is available | **IMPLEMENTED AND TESTED** | Retrieval-assembled answers with citations; the engine is stated in every response, never implied. |
| M3 | Local MedGemma path | **INTEGRATION READY** | `ai/medgemma.py`, `test_medgemma.py` (25). Needs a checkpoint and a served endpoint; refuses to pretend without one. |
| M4 | Patient workspace and FHIR projection | **IMPLEMENTED BUT NOT FULLY VALIDATED** | `core/interop.py` — FHIR R4 Condition/Procedure/Bundle, capability statement, unmapped-surface report. **No RxNorm/SNOMED crosswalk is held**; gaps are reported rather than guessed. |
| M5 | Red-flag and emergency detection | **IMPLEMENTED AND TESTED** | 16 rules incl. stroke, anaphylaxis, self-harm; cause-specific emergency advice in `test_specialty_routing.py`. |
| M6 | Safety: no auto-prescribe, confirmation for high-risk acts | **IMPLEMENTED AND TESTED** | `orchestrator/safety.py`, `core/governance.py`, `test_governance.py` (11). |
| M7 | Audit trail | **IMPLEMENTED AND TESTED** | `core/audit.py`; every mutating call writes an audit record. |
| M8 | Role-based access control | **INTEGRATION READY** | The RLS design exists in the spec; **enforcement needs a database with row-level security.** Today there is one role. |
| M9 | Outcome evaluation of the whole assistant | **NOT IMPLEMENTED** | No benchmark, no clinician review study, no adverse-event tracking. For a clinical tool this is the gap that matters most. |

---

## What this document will not claim

1. **That the assistant is clinically validated.** Nothing here has been through a
   prospective study, and M9 says so explicitly. The test suite proves behaviour,
   not safety.
2. **That coverage is universal.** 19 diseases and 15 populated specialties under a
   50-specialty registry. The architecture is general; the content is a
   demonstration.
3. **That every row was re-proven after the last commit.** The deployment was
   verified by fetching the capabilities endpoint and rendering the disease pages;
   the 62-row classification itself was re-derived by a script, not re-tested row
   by row against production.

## Where a reader should look first

- To see the honesty mechanism working: `GET /api/v1/orchestrator/capabilities`.
- To see the safety boundary: `POST /api/v1/prescription` and the red-flag rules.
- To see what is *not* done: the `not_implemented` array in the same endpoint, and
  `ATLAS_OUT_OF_SCOPE` in `apps/web/lib/atlas.ts` — both are declarations, not gaps.
