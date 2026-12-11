# Dermatology Intelligence — Performance and Cost Report

**Version:** 2026-12 | **Measured on:** build sandbox, single core

Numbers here are observed on the development machine, not from production load.
They are reported because the specification asks for them, and they are labelled
so nobody mistakes a 58-second test run for a capacity plan.

---

## Compute

| Operation | Observed | Notes |
|---|---|---|
| FastAPI import + startup | ~1.4 s | Seeds cached on first access |
| Profile assembly (`profile()`) | < 10 ms | In-memory dict |
| Twelve-tab status (`tabs_for()`) | < 5 ms | |
| Treatment classification | < 10 ms | Keyword + escalation scan per row |
| Case solve | < 5 ms | 20 rules, 8 candidates |
| Decision engine `evaluate()` | < 5 ms | 10 rules |
| Safety layer `validate()` | < 5 ms | 8 checks, one delegating to interactions |
| Interaction check | < 3 ms | 111-row scan |
| Lab interpretation | < 2 ms | Branch table lookup |
| Compounding compatibility | < 2 ms | 10 properties, 4 rules |
| Image analysis (1200×1000) | ~40 ms | PIL decode + Laplacian variance |
| Universal search | ~15 ms | Five group scans, 12,246 ICD codes dominant |
| Benchmark (153 cases) | ~300 ms | Full solver run per case |
| Report export (case review) | ~10 ms | |
| **Full API test suite (845)** | **~58 s** | |

The dominant cost anywhere is reading the 1.4 M ICD-10 catalogue, which is cached
after first touch.

---

## Memory

| Item | Approx |
|---|---|
| ICD-10 catalogue (12,246 codes) | ~8 MB |
| Drug catalogue (1.5 M JSON) | ~12 MB |
| Dermatology seeds (6 files) | ~2 MB |
| Process baseline (FastAPI) | ~120 MB |

No dataset is loaded at import time; each is `@lru_cache`d on first use. A
process that only serves profiles never reads the ICD catalogue.

---

## External calls

| Source | Calls per user action | Cost |
|---|---|---|
| openFDA | 1 | Free, rate-limited |
| RxNorm | 1 | Free |
| Europe PMC | 1 per domain searched (up to 8) | Free |
| ClinicalTrials.gov | 1 | Free |
| **Total billable** | **0** | — |

No paid API is used. The three `requires_licence` sources are refused before any
network call, so they contribute zero cost and zero risk of unauthorized access.

---

## Cost model

| Component | Cost |
|---|---|
| LLM tokens | **0** — no generation in the clinical path |
| Embeddings | 0 — search is substring over cached files |
| Vector store | 0 |
| Managed database | 0 — file-backed |
| External APIs | 0 |
| **Marginal cost per request** | **compute only** |

A request costs the milliseconds in the table above and nothing else. This is a
direct consequence of the architecture decision in `DERM_AI_ARCHITECTURE.md`:
deterministic engines over curated data instead of generated text.

---

## Trade-off recorded

| Choice | Benefit | Cost |
|---|---|---|
| Files, not a database | Provenance travels with every claim; no forgotten join | Whole-file loads; restart on edit; no concurrent writes |
| Deterministic engines | Every output inspectable; no hallucination surface | Vocabulary-bound; fails on phrasing it has not seen |
| No generative layer | Zero token cost; no fabricated citations | Keyword parsing of free text is brittle |
| Curated 111 pairs | Every row reviewed | Zero dermatology coverage, and it must say so |

These are not oversights. Each was chosen because the alternative fails in a way
that is harder to detect: a forgotten join, a hallucinated citation, or an
interaction table that looks complete and is not.

---

## Where cost would rise

| Change | New cost |
|---|---|
| Adding a generative layer for history parsing | Per-request inference, plus a review UI for corrections |
| Live literature on every page load | 8 upstream calls per view; needs caching and a rate budget |
| > 50 conditions | Whole-file loads become the bottleneck; a database becomes justified |
| Real imaging model | GPU inference, plus an external validation set before any clinical use |

---

## Reproducing these numbers

```bash
cd apps/api
python3 -m pytest -p no:warnings            # ~58 s, 844 passed / 4 skipped

python3 -c "
from app.integrations import derm_benchmark as bm
r = bm.run(); print(r['passed'], '/', r['total_cases'])
"                                            # 153 / 153, ~0.3 s

cd ../web && node --test lib/*.test.mjs     # 96 passed, ~4 s
npx tsc --noEmit                            # clean
```
