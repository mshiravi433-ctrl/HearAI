# FBT Dermatology Intelligence 2026 — Deliverables

Eight documents. Every figure in them was verified against the running code
before commit; the check is reproducible with the snippet in
`DERM_PERFORMANCE.md`.

| # | Deliverable | Document |
|---|---|---|
| 1 | Modules | [DERM_MODULES.md](DERM_MODULES.md) — 17 modules, what each does and refuses to do |
| 2 | Database architecture | [DERM_DATABASE.md](DERM_DATABASE.md) — seeds, schema, evidence tiers, gap accounting |
| 3 | API integrations | [DERM_API.md](DERM_API.md) — 56 endpoints, error semantics, upstream sources |
| 4 | AI provider architecture | [DERM_AI_ARCHITECTURE.md](DERM_AI_ARCHITECTURE.md) — why there is no generation in the clinical path |
| 5 | Data sources | [DERM_DATA_SOURCES.md](DERM_DATA_SOURCES.md) — 31 sources, 6 statuses, the literature anchors |
| 6 | Clinical validation | [DERM_VALIDATION.md](DERM_VALIDATION.md) — 153 cases, 8 defects found, what is not measured |
| 7 | Remaining limitations | [DERM_LIMITATIONS.md](DERM_LIMITATIONS.md) — 15 gaps, ordered by clinical risk |
| 8 | Performance and cost | [DERM_PERFORMANCE.md](DERM_PERFORMANCE.md) — timings, memory, zero marginal cost |

**The seven-section dossier:** [DERM_DOSSIER.md](DERM_DOSSIER.md) — the
خلاصه/اپیدمیولوژی/درمان/بافت‌شناسی/آزمایشات/جمعیت خاص/عکس contract, the section→source
map, and the live reachability audit behind it.

**Persian:** [DERM_OVERVIEW_FA.md](DERM_OVERVIEW_FA.md) — خلاصهٔ فارسی هر هشت سند

## Status at a glance

| | |
|---|---|
| API endpoints | 53 under `/api/v1/dermatology` |
| Web pages | 18 under `/dermatology` |
| Modules | 17, ~6,240 lines |
| Tests | 851 passed, 4 skipped |
| Web tests | 96 passed |
| Benchmark | 153/153, 16 categories |
| Sources | 25: 1 integrated, 6 api-reachable, 9 search-only, 6 blocked, 3 licensed |
| Marginal cost | compute only — no tokens, no paid API |

## The five things worth knowing before reading further

1. **No diagnosis is produced anywhere.** Images return quality metrics with
   `diagnosis_available: false`; histology returns drafts that cannot be final;
   the solver returns integer scores with `calibration: "none"`.

2. **Missing data is never reassuring.** The safety layer reports `blocked`, not
   `pass`, when a check cannot run. An empty interaction dataset returns
   `insufficient_evidence` with `can_claim_safety: false`, not "no interactions".

3. **The interaction dataset has zero dermatology coverage** and the system says
   so on every relevant screen. This is limitation #1 and it is load-bearing.

4. **Diagnostic behaviour is unvalidated.** 153 constructed cases measure rule
   behaviour. No patient cohort was used and no accuracy figure may be quoted.

5. **No dermatologist has signed off** on the authored clinical content.
