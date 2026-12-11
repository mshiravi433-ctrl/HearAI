# Dermatology Intelligence — Database Architecture

**Version:** 2026-12

The dermatology layer stores nothing in a database server. It reads JSON seeds
from `data/seed/` at import time (cached), derives everything else in memory, and
writes only audit rows for state-changing calls. This is a deliberate choice, and
this document records both why and what the consequences are.

---

## Why files, not tables

Three constraints drove it:

1. **Provenance must travel with the data.** Every clinical claim carries its
   source, year and URL in the same object. A relational schema would split that
   into `claims` + `sources` + `claim_sources`, and every query would need a join
   to avoid displaying a claim without its provenance. In JSON, forgetting the
   join is impossible because there is no join.

2. **Absence must be representable.** The schema distinguishes *filled*,
   *declared gap*, *not addressed by source*, and *source unreachable*. In SQL
   these become nullable columns and their meaning is lost; a `NULL` cannot say
   why it is null. Here each of the four is a distinct field or sentinel.

3. **The seeds are reviewable in a pull request.** A clinician can read
   `dermatology-phytotherapy.json` and see the citation beside the claim. That is
   how the evidence base gets corrected.

The cost is honest: no concurrent writes, no partial updates, whole-file loads.

---

## Seed inventory

Sizes as committed. The dermatology layer owns four of these; the rest are shared
with the cardiac application and are read, never written.

| File | Size | Owned by derm | Contents |
|---|---|---|---|
| `disease` / `dermatology.json` | 52 K | yes | 8 conditions |
| `dermatology-deep.json` | 92 K | yes | 8 deep profiles |
| `dermatology-images.json` | 8 K | yes | 6 licensed images, 4 slugs |
| `dermatology-phytotherapy.json` | 40 K | yes | 7 plants, 17 claims |
| `dermatology-compounding.json` | 16 K | yes | 3 vehicles, 5 formulas, 4 rules |
| `dermatology-labs.json` | 20 K | yes | 4 tests, 5 branches each |
| `drugs.json` | 172 K | shared | 100 drugs including 9 herbal |
| `drug-catalog.json` | 1.5 M | shared | NDC-level catalogue |
| `icd10-catalog.json` | 1.4 M | shared | 12,246 codes, 400 in chapter L |
| `interactions.json` | 72 K | shared | 111 pairs — **0 derm, 0 herbal** |
| `source-registry.json` | 12 K | shared | 25 sources with status |
| `terminology-crosswalk.json` | 4 K | yes | ICD ↔ slug mapping |

---

## Schema: the profile

Every condition is audited against `derm_schema.SECTIONS`, ten sections each
holding named fields. A field is either:

```jsonc
{ "text_en": "...", "text_fa": "...", "source": "...", "year": 2024,
  "url": "...", "verified": true }
```

or explicitly recorded as absent:

```jsonc
{ "gap": true,
  "reason_en": "No sourced epidemiology retrieved for this condition.",
  "reason_fa": "..." }
```

The audit then reports `filled_fields`, `declared_gaps`, `gap_fields`,
`total_claims`, `unsourced_claims`, `completeness`. Current state: every one of
the 8 authored profiles is at **17 of 52 fields** (dyshidrotic at 12), with 35–37
declared gaps each. That is the honest number, and it is what the UI displays.

---

## Evidence tiers

`derm_schema.EVIDENCE_ORDER` orders eight tiers:

```
laboratory → animal → case_report → case_series → human_trial
→ systematic_review → guideline → expert_opinion
```

Phytotherapy stores `review_of` on every systematic-review row:

| Plant | Review | `review_of` |
|---|---|---|
| Aloe vera | Miroddi 2015 | `clinical_trials` |
| Nigella sativa | Nasiri 2022 | `randomised_controlled_trials` |
| Calendula | Deligiannidou 2025 | `clinical_trials` |
| Green tea | Kim | `randomised_controlled_trials` |
| Chamomile | — (RCTs only) | — |
| Curcumin | Kantasa 2025 | `mechanistic_or_formulation` |
| Licorice | — (preclinical) | — |

`human_evidence_basis` derives from this: `individual_trials`,
`pooled_analysis_of_trials`, or `none`. Nigella was previously reported as having
no human evidence; the meta-analysis of RCTs was in the seed the whole time and
the engine counted only individual trial rows. The fix was to make the seed
declare what each review reviewed rather than inferring it from prose.

---

## Reference data: interactions

`interactions.json` holds 111 curated pairs with `severity`, `mechanism_en/_fa`,
`management_en/_fa`, `evidence`. Coverage of the dermatology formulary is **zero**
— no pair has a dermatology-specific drug on both sides, and no herbal agent
appears at all.

This is not a bug to be fixed by inventing rows. It is surfaced:

- `derm_interactions.check()` returns `insufficient_evidence` whenever any
  requested drug is outside the dataset;
- `coverage.can_claim_safety` is `False` in that case;
- `pairs_unanswerable` names the pairs;
- the UI shows `coverage_ratio` and the caveat.

A dermatology-only medication list therefore **always** returns
`insufficient_evidence`. That is the correct answer given the data, and the
safety layer propagates it as a `blocked` verdict.

---

## Images

`dermatology-images.json` holds 6 images across 4 condition slugs, each with
`licence`, `attribution`, `source_page`, `location`, `stage`, `skin_tone` where
known. `image_intel.references_for()` filters by slug and returns the licence
with every row. **No image is presented anywhere as diagnostic evidence** — they
are labelled reference material.

---

## Gap accounting

Every gap is countable at runtime:

| Surface | Reports |
|---|---|
| `/profiles` | per-condition `declared_gaps` |
| `/profiles/{slug}` | `audit.gap_fields`, `gap_labels_en/_fa` |
| `/phytotherapy` | `reviews_unclassified`, `human_evidence_absent` |
| `/compounding` | `by_status`, `dispensable` |
| `/labs` | `with_published_performance: 0` |
| `/interactions/check` | `drugs_absent_from_dataset` |
| `/benchmark` | `absences[]` |

There is no surface that reports a gap as a success.

---

## Audit trail

State-changing endpoints (`/decide`, `/safety/validate`, `/images/analyse`,
`/reports/build`) call `_audit(request, action, detail)`, recording actor, action,
timestamp and a JSON detail. Reads are not audited.

Every clinical output additionally carries `human_approval_required: true`,
either explicitly or through the decision engine's `explanation_policy`.

---

## Concurrency and consistency

- Seeds load once per process (`@lru_cache`). A seed edit needs a restart.
- `universal_search` holds three `lru_cache(maxsize=1)` loaders. A read failure
  raises `SeedUnavailable`; the router returns 503. It does **not** fall back to
  an empty list, because an empty list is indistinguishable from "no matches".
- No cross-seed transaction exists. A condition may be in `dermatology.json` and
  absent from `dermatology-deep.json`; the API reports `authored: false` rather
  than fabricating a profile.

---

## What would justify moving to a database

Recorded so the choice is revisable:

1. Clinician-authored content with concurrent editing and revision history.
2. Per-institution overrides of doses or pathways.
3. Patient records (which this system deliberately does not hold).
4. More than ~50 conditions, where whole-file loads stop being cheap.

None of these is the current requirement. Until one is, a relational schema would
add a join between a claim and its source, and that join is the thing most likely
to be forgotten.
