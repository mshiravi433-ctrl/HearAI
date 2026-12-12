# FBT Dermatology Intelligence 2026 — Modules

**Version:** 2026-12 | **Branch:** `arena/82010e90-hearai`

This document lists every module that was added, what it does, and — because it
matters more — **what it refuses to do**. Each module is a single Python file
under `apps/api/app/integrations/`, holds no state, and is callable from a router
without a database.

---

## 1. `derm_schema.py` — the canonical knowledge schema (275 lines)

One schema for every condition, so that a profile can be audited rather than
believed.

| Export | Purpose |
|---|---|
| `SECTIONS` (10) | Identity, Overview, Pathophysiology, Histopathology, Images, Diagnosis, Treatment, Drugs, Research, References |
| `REQUIRED_FIELDS` | Per-section fields a profile must fill or declare empty |
| `FIELD_LABELS` | Bilingual labels, so the gap list reads in both languages |
| `EVIDENCE_ORDER` | Eight tiers, lab → animal → case report → trial → systematic review → guideline |
| `RECOMMENDATION_CLASSES` | `standard_of_care`, `conditional`, `experimental`, `off_label` |
| `Claim` | A statement plus its source, year, URL and verification flag |
| `audit_profile()` | Fills/gaps/claims/unsourced count per profile |
| `compare_profiles()` | Cross-condition audit |

**Refuses:** to score a profile on "quality". `completeness` counts filled
schema fields and nothing else. The docstring says so, the API returns it in a
field named `completeness`, and no surface calls it accuracy.

---

## 2. `derm_intel.py` — disease intelligence (514 lines)

Profile assembly, twelve tabs, treatment-line classification, guideline
reconciliation.

| Export | Purpose |
|---|---|
| `profile(slug)` | The sourced profile, or `None` |
| `proposal(slug)` | The template of what a profile *would* need, containing no clinical claims |
| `catalogue()` | Every condition with its completeness and gap count |
| `tabs_for(slug)` | The twelve tabs, each marked `sourced` / `partial` / `gap` |
| `treatment(slug)` | Rows grouped by treatment line |
| `reconcile_with_guidelines()` | Puts research beside the guideline without replacing it |

**Refuses:** to invent a recommendation class. `_classify_line()` reads
escalation wording and, when it cannot classify a row, returns a gap rather than
a default. **Refuses** to hide an empty tab — a tab with no content is returned
with `status: "gap"` and a reason in both languages.

---

## 3. `case_solver.py` — the case solver (586 lines)

Text, history, morphology, distribution, labs and medications in; ranked
differentials and red flags out.

- `VERTICAL` — the 8 condition slugs the engine actually knows.
- 20 scoring rules keyed on `(feature, value)`, deduped so a repeated feature
  cannot double-count.
- 5 red flags that outrank the differential entirely.
- `_DISCRIMINATORS` drives a specificity tiebreak; `_BASE_RISK` breaks remaining
  ties; the slug breaks the rest. **There is no static preference ordering** —
  one was tried and it inverted two correct answers.
- `calibration: "none"` is in every response.
- `fits_knowledge_base` reports `plausible_fit` / `poor_fit` / `no_candidates`,
  so a case outside the eight known conditions is flagged rather than silently
  ranked. A zero-score tie returns `no_candidates` with `best_slug: null`, since
  naming a "best" candidate at score 0 invites it to be read as an answer.

**Refuses:** to return a probability. Weights are integer evidence counts, and
the field is named `score`, not `probability` or `likelihood`.

---

## 4. `drug_intel.py` — medication intelligence (512 lines)

Dossier assembly, the 13-row population matrix, and the single implementation of
the administration rule.

`administration_guidance()` is the **only** place administration timing is
produced. It returns `timing_source` and, when the source does not state a time,
returns `None` with a reason.

**Refuses:** to invent an administration time (the whole point of that function),
to state a pregnancy category the source does not carry, and to convert an adult
dose into a paediatric one.

---

## 5. `derm_interactions.py` — interaction engine (274 lines)

Six levels over five axes.

| Level | Meaning |
|---|---|
| `contraindicated` | Curated pair, must not co-prescribe |
| `major` | Curated pair, significant risk |
| `moderate` | Curated pair, monitor |
| `minor` | Curated pair, low risk |
| `none_identified` | Every agent present in the dataset, no pair found |
| `insufficient_evidence` | At least one agent is not in the dataset |

Axes: `drug_drug`, `drug_food`, `drug_herb`, `duplicate_therapy`,
`pregnancy_paediatric`.

**Refuses:** to return `none_identified` when it lacks data. `coverage.can_claim_safety`
is `False` whenever any requested drug is outside the 111-pair dataset, and
`pairs_unanswerable` lists the pairs it could not answer. This is load-bearing:
the dataset holds **zero dermatology-specific and zero herbal pairs**, so every
dermatology-only list returns `insufficient_evidence` **by design**.

---

## 6. `lab_engine.py` — laboratory decision engine (283 lines)

Four tests, five result branches each, and an explicit negative-does-not-exclude
list on every one.

- `pathway(slug, result)` for `positive` / `negative` / `equivocal` /
  `unsuccessful_sample` / `not_done`.
- `interpret(slug, result, context)` applies context weakeners (recent topical
  antifungal, sampling site, prior treatment).
- `for_condition(slug)` maps a condition to its tests.

**Refuses:** to report a sensitivity or specificity. All four tests carry
`performance: null` because no figure was retrieved from a citable source, and
`with_published_performance` returns `0`. Adding a number without a source is
the specific failure this guards.

---

## 7. `histopathology.py` — biopsy & histopathology (290 lines)

Six procedures (punch, shave, excisional, incisional, scraping, DIF), eight
stains, structured reports.

`draft_report()` is **structurally incapable of being final**: it sets
`is_final_diagnosis: False`, `signed_by: None`, `review_required: True`, and
lists the fields still needed before a pathologist can review.

**Refuses:** to output a diagnosis. `expected_findings()` returns reference
histopathology for a condition, clearly separated from any patient's result.

---

## 8. `image_intel.py` — image intelligence (322 lines)

PIL-based quality metrics and serial comparison. No model, no diagnosis.

- `analyse(bytes)` → dimensions, megapixels, brightness, contrast, sharpness,
  colour cast, `usable_for_review`, and a list of issues with fix instructions.
- `compare_serial(a, b)` → measurable change between two photographs.
- `references_for(slug)` → licence-labelled reference images.

**Refuses:** to produce a diagnosis. The field `diagnosis_available` is
hard-coded `False`, and there is no field anywhere in the output shape into
which a diagnosis could be placed. The UI cannot render one because none exists.
Sharpness uses Laplacian variance, labelled as a heuristic in the response — it
scored a flat synthetic image 50.8, so the method is not trusted beyond triage.

---

## 9. `decision_engine.py` — clinical decision engine (316 lines)

Ten rules producing an ordered, auditable recommendation list.

| Rule | Fires on |
|---|---|
| `SAFETY-001` | Mucosal involvement or skin detachment |
| `SAFETY-002` | Fever with a suspected drug eruption |
| `SAFE-PREG-001` | Pregnancy with a systemic agent |
| `SAFE-PAED-001` | Child with a systemic agent |
| `SAFE-ORGAN-001` | Renal/hepatic impairment |
| `TREAT-FAIL-001` | No response after an adequate course |
| `TREAT-FAIL-002` | Partial response |
| `RECUR-001` | Recurrence after clearance |
| `REFER-001` | Severe disease without specialist review |
| `MONITOR-001` | Agent requiring monitoring |

`_rec()` guarantees every item carries `rule`, `trigger_en`, `because_en`/`_fa`.
`_blocked()` reports rules that could not run because a fact was missing.
`_missing_information()` ranks missing fields by how many rules they unblock.

**Refuses:** to state a diagnosis. The differential is passed through unchanged
from the solver, which itself refuses to output a probability.

---

## 10. `safety_layer.py` — safety & validation (529 lines)

Eight checks with a three-valued verdict: `pass`, `flag`, `blocked`.

| Check | Blocks on |
|---|---|
| `high_risk_alert` | — (no facts needed) |
| `allergy` | `allergies` absent |
| `pregnancy_lactation` | status absent **and** a systemic agent proposed |
| `paediatric_dose` | age < 18 with a systemic agent and no `weight_kg` |
| `renal_hepatic` | organ status absent |
| `interactions` | delegates to `derm_interactions` |
| `antimicrobial_stewardship` | `microbiology_confirmed` absent |
| `emergency_warning` | — (no facts needed) |

The governing rule: **a check that cannot run is `blocked`, never `pass`.**
`clear` is true only when all eight ran and found nothing.

**Refuses:** to produce a reassuring green from missing data. An empty summary
returns `overall: "unverified"` with four blocked checks and the list of facts
needed to unblock them.

---

## 11. `phytotherapy.py` — herbal medicines (326 lines)

Seven plants, evidence bucketed into six tiers, safety kept separate from
efficacy.

Each review row declares `review_of` in the seed (`randomised_controlled_trials`,
`clinical_trials`, `mechanistic_or_formulation`). A meta-analysis of RCTs counts
as human evidence; a review of formulation work does not.

**Refuses:** to present traditional use as efficacy. `traditional_use_en` is a
separate field rendered in its own block, labelled "not proven efficacy", and the
page cannot merge the two.

---

## 12. `compounding.py` — compounding (325 lines)

Five formulas behind a dispensing gate, three vehicles, four compatibility rules
over ten ingredient properties.

`dispensable` is true only for formulas whose compatibility and stability are
established. Non-dispensable formulas return `preparation: None` plus a withheld
reason — the mixing instructions are **not in the response at all**.

**Refuses:** to clear an unknown mixture. `check_compatibility()` returns
`not_assessed` when any ingredient is outside its property table, rather than
`no_rule_triggered`.

---

## 13. `research_engine.py` — eight-domain literature retrieval (421 lines)

Eight domains, each pinning its subject with `TITLE:`/`ABSTRACT:` qualifiers.
Filters for date, design, open access and population, each reporting a drop
count.

**Refuses:** to let an outage look like an empty evidence base. An unreachable
source returns `kind: "source_unreachable"` with a message about connectivity,
and `transport` records that no search happened.

---

## 14. `universal_search.py` — cross-module search (266 lines)

Five groups: authored profiles, conditions, medications, ICD-10 codes, herbals.

**Refuses:** to cross-rank. There is no blended relevance score, because a
profile and an ICD code are different kinds of answer. **Refuses** to hide empty
groups — `empty_groups` lists them, because "no medication matched" is a
different claim from "medications are not searchable". A seed that cannot be read
raises `SeedUnavailable` and the endpoint returns 503, rather than returning an
empty list that reads as "nothing matched".

---

## 15. `comparison.py` — side-by-side comparison (211 lines)

Conditions (2–4) across the schema; medications on the fields the drug seed holds.

**Refuses:** to present an unfilled cell as a difference. Every row carries
`answered_by` / `of` / `comparable`; when not every subject answered, the row is
marked. Unavailable subjects are named, not dropped.

---

## 16. `report_export.py` — structured report export (314 lines)

Three report kinds, rendered as Markdown so `[source, year]` citations stay
attached to their claims.

**Refuses:** to emit a signed or signable document. Every export carries
`status: "draft"`, `signed_by: null`, `is_medical_record: false`, and the
unsigned-draft banner is **inside the exported text**, in both languages, so it
survives being copied out of the page.

---

## 17. `derm_benchmark.py` — the validation harness (476 lines)

153 cases across 16 categories. Measures **behavioural properties of the code**,
not diagnostic accuracy.

Output splits `what_this_measures_*` from `what_this_does_not_measure_*` and
carries an `absences` array. No accuracy figure appears anywhere in the response.

---

## Totals

| | |
|---|---|
| Modules | 17 Python files, ~6,240 lines |
| API endpoints | 53 under `/api/v1/dermatology` |
| Web pages | 18 under `/dermatology` |
| Tests | 851 passed, 4 skipped |
| Benchmark | 153 cases, 153 passing |
