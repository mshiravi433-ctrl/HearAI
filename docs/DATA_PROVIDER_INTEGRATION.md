# Data Provider Integration Report — Dermatology Intelligence 2026

**Registry version:** `2026-12-14` · **Live connectivity tested:** 2026-12-14
**Authority:** every claim below is generated from `data/seed/source-registry.json`.
Nothing in this document asserts a connection the registry does not record.

---

## 1. The one thing to read first

This environment has **no outbound network from the Python runtime**. Every live
HTTP call from inside the API process fails:

```
ConnectError: TLS/SSL connection has been closed (EOF) (_ssl.c:992)
```

That has a direct consequence for how this report should be read:

> **No connector in this build was verified against the live network.**
> Connectors are verified against **recorded payloads** captured during this
> session (`apps/api/app/integrations/snapshots.py`) through
> `httpx.MockTransport`. The request shapes, response parsing and failure
> handling are real and tested. The *live socket* is not.

`23` tests in `apps/api/tests/test_derm_sources.py` exercise the connector layer
against those recordings. They prove the parsing and the honesty gates, not that
openFDA is reachable from wherever this code is eventually deployed.

Whether each endpoint is reachable **in principle** was established separately
during this session using a tool that does have network access. That is the
`api_reachable` status below, and it is a statement about the endpoint, not about
this codebase's ability to reach it at runtime.

---

## 2. Status legend

| Status | Meaning | Count |
|---|---|---|
| `api_reachable` | A real API responded during this session's probe. Connector written and tested against a recorded payload. | **6** |
| `integrated` | Content fetched, read and authored into the repository with attribution. | **1** |
| `search_only` | Human-readable site, no usable API. Linked, never scraped. | **9** |
| `blocked_egress` | Endpoint exists but returned an error (HTTP 500) or refused from this environment. | **6** |
| `requires_licence` | Content is gated behind a subscription or redistribution licence. | **3** |
| **Total** | | **25** |

---

## 3. What is actually connected

### 3.1 Live API connectors (6) — `api_reachable`

| Source | Kind | Endpoint | Licence | Production caveat |
|---|---|---|---|---|
| **openFDA label** | drug regulator (US) | `api.fda.gov/drug/label.json` | Public domain (US Gov work) | US labels only. A drug marketed in Iran without a US label returns `results: []` — which the connector reports as `ok=false, "no label"`, never as an empty success. |
| **RxNorm** | terminology (US) | `rxnav.nlm.nih.gov/REST` | UMLS licence for redistribution | Normalisation only. Redistributing the vocabulary needs a UMLS licence. |
| **DailyMed** | drug regulator (US) | `dailymed.nlm.nih.gov/…/services/v2` | Public domain | SPL setids; pagination confirmed (`total_elements: 379` for triamcinolone). |
| **ClinicalTrials.gov v2** | trial registry | `clinicaltrials.gov/api/v2/studies` | Public domain | **A registered trial is not evidence of efficacy.** Every trial row is stamped `registered, not published`. |
| **Europe PMC** | literature | `ebi.ac.uk/europepmc/webservices/rest` | Metadata open; full text varies | Abstract-level retrieval. A newer paper does not supersede a guideline. |
| **PubChem PUG** | chemistry | `pubchem.ncbi.nlm.nih.gov/rest/pug` | Public domain | Structure data only — no dosing or safety. |

All six were probed successfully during this session (HTTP 200 with real
payloads). All six are exercised in tests via `MockTransport`.

### 3.2 Content integrated (1)

| Source | What was authored | Licence |
|---|---|---|
| **NCBI StatPearls** | Atopic dermatitis (NBK448071), psoriasis (NBK448194), contact dermatitis (NBK459230), eczema (NBK538209), AGEP (NBK592407) — authored into `data/seed/dermatology-deep.json` as 93 sourced claims. | CC BY 4.0 |

---

## 4. What is linked but not connected (9) — `search_only`

These are **links with a documented reason**, not integrations. The UI must not
present them as data feeds.

| Source | Why not integrated |
|---|---|
| **LactMed** | HTML index only, no JSON API (probable at `ncbi.nlm.nih.gov/books/NBK501922/`). Breastfeeding data is therefore reported as `no_data` when absent, never inferred. |
| **DermNet NZ** | No public API. **Terms of use could not be loaded** during this session (`/terms-of-use` and `/about/terms-and-conditions` both failed), so the licence is recorded as "© DermNet NZ, all rights reserved" and must be treated as **unverified**. |
| **AAD, EuroGuiDerm, BAD, NICE, EMA** | Guideline sites, PDF/HTML only. NICE carries the UK Open Government Licence; the others are © their societies. Cited by URL, never scraped. |
| **NCCIH** | Herbal reference, public domain, no API. |
| **Kew POWO** | Plant taxonomy, no API for bulk use; CC BY for much of the data. |

---

## 5. Iran — the headline gap

Four Iranian regulators are registered and **all four are unreachable**:

| Source | Endpoint | Result this session |
|---|---|---|
| Iran FDA | `www.fda.gov.ir` | **HTTP 500** |
| Iran NFI | `nfi.ttac.ir` | **HTTP 500** |
| Iran IRC | `irc.fda.gov.ir` | **HTTP 500** |
| Iran TTAC | `ttac.ir` | **HTTP 500** |

All four returned HTTP 500 on every attempt. Their licences are recorded as
`not stated on the reachable pages`, because no page was reachable to state one.

**Consequence, stated plainly:** there is **no Iranian drug registry data in this
build**. Every drug dossier therefore carries an explicit Iran block:

```json
{ "available": false, "brands": [], "registry_reachable": false }
```

`data/seed/iran-brands.json` holds `drugs: []` — the empty list is deliberate, not
a bug. It is populated only by a real import (`app.scripts.import_iran_brands`),
never by invented brand names. A dossier that shows Iranian brands in this build
is showing fabricated data.

---

## 6. Licence-gated (3)

| Source | Gate |
|---|---|
| **Cochrane** | Full reviews require a subscription. Abstracts only. Systematic-review evidence is cited where an open version exists, otherwise the gap is declared. |
| **DrugBank** | Academic or commercial licence. Interaction data is therefore **not** sourced from DrugBank. |
| **WHO ICD** | Classification under CC BY-ND 3.0 IGO. ICD-10/11 codes are carried, but the classification text is not redistributed. |

### 6.1 The interaction dataset is cardiovascular-only — a live safety gap

The curated interaction set (`data/seed/interactions.json`) holds **111 pairs
across 61 drugs**. **Zero of those drugs are dermatological.**

That means `methotrexate + ibuprofen` — a genuine, clinically important
interaction — returns *"no interaction found"* from the engine, because neither
the pair nor the drugs are in the dataset.

This is closed in the case solver, which now computes `drugs_without_any_curated_pair`
and attaches a `partial_coverage: true` caveat whenever a dermatological regimen
is checked:

> *"The curated interaction dataset holds high-risk cardiovascular pairs only. It
> contains no dermatology drug, so a clean result for a dermatological regimen is
> a statement about the dataset, not about the patient."*

This is a **mitigation, not a fix**. The fix is a licensed interaction source
(DrugBank or equivalent) with dermatology coverage. Until then no dermatology
interaction result in this build may be read as reassurance.

---

## 7. Source priority and conflict resolution

When two sources disagree, the system shows **both** and marks the conflict. It
never silently merges.

**Priority order used:**

1. **Curated KB** for Persian dosing text — it is the only place Persian dose
   language exists; regulator labels are never machine-translated.
2. **Regulator label** (openFDA/DailyMed) for English dose text and population
   coverage, because it is the legal marketing authorisation.
3. **Guidelines** (NICE, EuroGuiDerm, BAD, AAD) for the recommendation itself.
4. **Literature** for emerging evidence — reported as emerging, never as standard
   of care.
5. **Traditional/herbal** for traditional use only — never presented as proven
   efficacy.

**Conflict surface:** `drug_dossier(...)["conflicts"]` returns each disagreement
with both texts and an explicit *"not merged"* resolution. A KB dose that differs
from a label dose appears twice; the reader sees which is which.

---

## 8. Reproducing the verification

```bash
cd apps/api
python3 -m pytest tests/test_derm_sources.py -v   # 23 tests, connector layer
python3 -m pytest tests/test_drug_intel.py -v     # 24 tests, dossier + matrix
python3 -m pytest tests/test_dermatology_api.py -v # 21 tests, HTTP + solver
```

Full API suite: **731 collected, 0 failures** (3 pre-existing skips).

To re-test live reachability where network is available:

```bash
curl "http://127.0.0.1:8000/api/v1/dermatology/sources/probe"
```

---

## 9. Honest summary

| Question | Answer |
|---|---|
| How many sources are registered? | 25 |
| How many have a working API connector? | **6** |
| How many were verified against the live network *from this codebase*? | **0** — no egress |
| How many were probed successfully *during this session by another means*? | 6 |
| How many Iranian sources work? | **0 of 4** |
| Is there Iranian drug registry data? | **No** — `iran-brands.json` is empty by design |
| Can the interaction engine be trusted for dermatology drugs? | **No** — dataset is cardiovascular-only; a coverage caveat is emitted |
| Do any tests claim clinical accuracy? | **No** — they test parsing, honesty gates and declared gaps |
