# Dermatology Intelligence — API Integration

**Version:** 2026-12 | **Base:** `/api/v1/dermatology` | **Endpoints:** 56 (the full route list is reproduced at the end of this document)

All endpoints are registered on `app/routers/dermatology.py`, mounted in
`app/main.py`. The web client calls them through Next.js rewrites so the browser
never addresses the API host directly.

---

## Endpoint map

### Disease intelligence

| Method | Path | Returns |
|---|---|---|
| GET | `/profiles` | Every condition with completeness and gap count |
| GET | `/profiles/{slug}` | Sourced profile, or the schema template if unauthored |
| GET | `/profiles/{slug}/tabs` | Twelve tabs marked `sourced` / `partial` / `gap` |
| GET | `/profiles/treatment/{slug}` | Treatment rows by line, with recommendation class |

### Treatment & medication

| Method | Path | Returns |
|---|---|---|
| GET | `/treatment/{slug}` | Ranked treatment lines |
| GET | `/diseases`, `/diseases/{slug}` | The wider condition catalogue |
| GET | `/drugs/{slug}` | Full dossier |
| GET | `/drugs/{slug}/dosing-matrix` | The 13-row population matrix |
| GET | `/drugs` | The drug catalogue |
| GET | `/drugs/{slug}/administration` | Administration guidance, or `None` with a reason |

### Case solving & decisions

| Method | Path | Returns |
|---|---|---|
| POST | `/case` | Ranked differential, red flags, `fits_knowledge_base`, `calibration: "none"` |
| GET | `/case/schema` | The input schema the solver accepts |
| POST | `/decide` | Auditable rules, blocked rules, ranked missing information |

### Interactions & safety

| Method | Path | Returns |
|---|---|---|
| GET | `/interactions/levels` | The six classification levels |
| POST | `/interactions/check` | Five-axis check with `coverage.can_claim_safety` |
| GET | `/safety/checks` | The eight checks, declared before any run |
| POST | `/safety/validate` | Eight verdicts: `pass` / `flag` / `blocked` |
| POST | `/safety/validate-decision` | Decision + safety side by side, never merged |

### Laboratory

| Method | Path | Returns |
|---|---|---|
| GET | `/labs` | Four tests; `with_published_performance: 0` |
| GET | `/labs/{slug}` | Full dossier with `does_not_exclude` |
| GET | `/labs/{slug}/pathway?result=` | Next step for one of five branches |
| POST | `/labs/{slug}/interpret` | Context-aware reading |
| GET | `/labs/condition/{slug}` | Tests mapped to a condition |
| GET | `/sources`, `/sources/probe` | Registry status and a live probe |

### Pathology

| Method | Path | Returns |
|---|---|---|
| GET | `/biopsy` | Six procedures, eight stains |
| GET | `/biopsy/{slug}` | One procedure |
| GET | `/biopsy/expected/{slug}` | Reference histopathology for a condition |
| POST | `/biopsy/draft-report` | A draft that is structurally never final |

### Images

| Method | Path | Returns |
|---|---|---|
| GET | `/images?slug=` | Licence-labelled reference images |
| POST | `/images/analyse` | Quality metrics; `diagnosis_available: false` |
| POST | `/images/compare` | Serial comparison of two photographs |

### Phytotherapy

| Method | Path | Returns |
|---|---|---|
| GET | `/phytotherapy` | Seven plants with evidence basis |
| GET | `/phytotherapy/{slug}` | One plant, evidence by tier |
| GET | `/phytotherapy/indication/{id}` | Plants studied in a condition |
| POST | `/phytotherapy/interactions` | Herb interaction flags + gap statement |

### Compounding

| Method | Path | Returns |
|---|---|---|
| GET | `/compounding` | Five formulas with the dispensing gate |
| GET | `/compounding/{slug}` | One formula; preparation withheld when not dispensable |
| POST | `/compounding/compatibility` | `incompatible` / `requires_review` / `not_assessed` |

### Research & search

| Method | Path | Returns |
|---|---|---|
| GET | `/search?q=` | Five groups, no cross-ranking |
| GET | `/search/suggest?q=` | Flat type-ahead list |
| GET | `/research/domains` | Eight domains + filter vocabulary |
| GET | `/research/search` | One domain, with `kind` on failure |
| GET | `/research/all-domains` | All eight, per-domain failure visible |
| GET | `/research/trials` | Registry entries (not results) |
| GET | `/research` | The research router's own PICO/design helpers |

### The seven-section disease dossier

The answer to «برای هر بیماری … هفت بخش». Fixed keys, fixed order, one status per
section. See `docs/DERM_DOSSIER.md` for the source map and the reachability audit.

| Method | Path | Returns |
|---|---|---|
| GET | `/dossier/sections` | The seven-section contract, order, and every reason code |
| GET | `/dossier/{identifier}` | All seven sections for a slug, ICD-10 code, or name. `?live=false` for curated only |
| GET | `/dossier/{identifier}?section=` | A single section |
| GET | `/dossier/search/{query}` | Catalogue search in English and Persian, with coverage |

`{identifier}` resolves authored profiles first, then any of the 12,246 ICD-10
catalogue codes. A catalogue-only dossier sets `catalogue_only: true` because its
sections come from live sources only. No match returns **404**, never a guess.

### Compare, reports, benchmark

| Method | Path | Returns |
|---|---|---|
| GET | `/compare/conditions?slugs=` | Rows with `answered_by` / `comparable` |
| GET | `/compare/medications?ids=` | Drug rows, no extrapolation |
| GET | `/reports/kinds` | Three kinds |
| POST | `/reports/build` | Markdown + structured sections, always draft |
| GET | `/benchmark` | 153 cases, properties measured vs not measured |
| GET | `/trials` | Trial registry passthrough |

---

## Established upstream APIs

Six sources are `api_reachable`, one is `integrated`. The dermatology layer uses
these through `connectors.py`:

| Source | Used for | Jurisdiction / limit |
|---|---|---|
| **openFDA label** | Indications, dosage, contraindications, boxed warnings, pregnancy, nursing, paediatric | **US labelling only.** The response carries a note saying so; it is not presented as universally applicable. |
| **RxNorm** | Strength-bearing product concepts | Naming, **not a dosing authority**; ingredient-level concepts are filtered out |
| **DailyMed** | SPL fallback | US |
| **ClinicalTrials.gov** | Registration records | Registration is not a result |
| **Europe PMC** | Literature across all eight domains | Abstracts only unless open access |
| **PubChem** | Compound identity for herbals | Identity, not efficacy |

### Why the sandbox cannot call them

The build and CI environment has **no outbound network from Python** — TLS is
reset by the egress proxy. Every connector is therefore exercised against
recorded payloads in `snapshots.py` through `httpx.MockTransport`, captured
through the one channel that does have network.

`snapshots.py` is **test-only**. `connectors.py` never reads it. A snapshot is
never served to a user as live data. When retrieval fails at runtime the research
engine returns `kind: "source_unreachable"` and states that this is a fact about
connectivity, not about the literature.

---

## Sources that are not integrated

| Status | Count | Sources |
|---|---|---|
`search_only` | 9 | LactMed, DermNet, AAD, EuroGuiDerm, BAD, NICE, EMA, NCCIH, Kew POWO
`blocked_egress` | 6 | ISIC Archive, Semanticscholar, Iran FDA/NFI/IRC/TTAC
`requires_licence` | 3 | WHO ICD, Cochrane, DrugBank

Each is blocked for a recorded reason, not by omission:

- **search_only** — the source has no usable API, or its terms forbid automated
  retrieval. Links are offered; content is not copied.
- **blocked_egress** — the host resets connections from this environment. The
  Iranian regulators additionally returned HTTP 500 during the build.
- **requires_licence** — access requires a contract. No key is present, so
  `_get()` refuses **before touching the network**.

The registry is the authority. Any claim of integration not present there is
unsupported.

---

## Error semantics

The API distinguishes four failure modes, because collapsing them is how a
system lies:

| Condition | HTTP | Shape |
|---|---|---|
| Bad input | 422 | `{"detail": "..."}` |
| Unknown slug | 404 | `{"detail": "'x' is not in ..."}` |
| Seed unreadable | 503 | `{"detail": "knowledge base unavailable: ..."}` |
| Upstream unreachable | 200 | `{ok: false, kind: "source_unreachable", transport: "unavailable", message_en/_fa}` |

The fourth is deliberately a 200: the request was valid and the answer — "I could
not reach the source" — is a real answer. Rendering it as a 5xx would let a
client's generic error handler replace a precise statement with "something went
wrong".

---

## Contract tests

`tests/test_dermatology_intel_modules.py`, `test_safety_layer.py`,
`test_search_and_research.py`, `test_comparison_and_reports.py` — 117 tests total.

They assert *refusals* rather than values: no diagnosis from an image, no final
histology report, no invented sensitivity, no safety claim from an empty dataset,
no dispensable formula without established stability, no comparison row presented
as a difference when only one subject answered.

One regression test pins the decision-engine input contract after the web form
was found sending `mucosal` where the engine reads `mucosal_involvement` — a
mismatch that silently disabled the emergency rule while the page looked fine.


---

## Complete route list

Reproduced verbatim so this document cannot drift from the router:

```
GET  /benchmark                       GET  /biopsy
POST /biopsy/draft-report             GET  /biopsy/expected/{slug}
GET  /biopsy/{slug}                   POST /case
GET  /case/schema                     GET  /compare/conditions
GET  /compare/medications             GET  /compounding
POST /compounding/compatibility       GET  /compounding/{slug}
POST /decide                          GET  /diseases
GET  /diseases/{slug}                 GET  /dossier/sections
GET  /dossier/search/{query}          GET  /dossier/{identifier}
GET  /drugs
GET  /drugs/{slug}                    GET  /drugs/{slug}/administration
GET  /drugs/{slug}/dosing-matrix      GET  /images
POST /images/analyse                  POST /images/compare
POST /interactions/check              GET  /interactions/levels
GET  /labs                            GET  /labs/condition/{slug}
GET  /labs/{slug}                     POST /labs/{slug}/interpret
GET  /labs/{slug}/pathway             GET  /phytotherapy
GET  /phytotherapy/indication/{id}    POST /phytotherapy/interactions
GET  /phytotherapy/{slug}             GET  /profiles
GET  /profiles/treatment/{slug}       GET  /profiles/{slug}
GET  /profiles/{slug}/tabs            POST /reports/build
GET  /reports/kinds                   GET  /research
GET  /research/all-domains            GET  /research/domains
GET  /research/search                 GET  /research/trials
GET  /safety/checks                   POST /safety/validate
POST /safety/validate-decision        GET  /search
GET  /search/suggest                  GET  /sources
GET  /sources/probe                   GET  /treatment/{slug}
GET  /trials
```

All under `/api/v1/dermatology`.
