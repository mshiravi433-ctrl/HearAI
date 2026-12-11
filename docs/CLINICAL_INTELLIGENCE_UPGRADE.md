# Clinical Intelligence Upgrade — Implementation Report

**Date:** 2026-12-10 · **Branch:** `arena/82010e90-hearai`

This report describes what was actually built, what was deliberately not built,
and what remains unverified. It is written for a reader who intends to use the
system, so the limitations are stated at the same volume as the capabilities.

---

## 1. What this upgrade is, in one paragraph

The knowledge base was 19 diseases with 15 of them cardiology. The engine around
it — differential scoring with per-candidate supporting/opposing/missing evidence,
111 curated drug interactions, 24 deterministic calculators, renal and hepatic
dose adjustment, an auditable prescription builder, a labs interpreter — was
already real. The gap was **content depth**: a patient with eczema could not be
worked up, because there were no dermatology records to work up.

This upgrade adds a complete dermatology vertical — the eight conditions the brief
names — and the machinery needed to hold that depth honestly: guideline citations
with years, a differential harness that measures what is measurable, and reference
integrity that cannot silently break.

It does **not** add 23 specialties. That decision is explained in §6.

---

## 2. Completed modules

| Module | Status | Where |
|---|---|---|
| Dermatology knowledge base (8 conditions) | Done | `data/seed/dermatology.json` → merged into `diseases.json` |
| Diagnostic criteria per condition | Done | `diagnostics[]` with class-of-evidence per test |
| Guideline citations with year + source | Done | `guidelines[]`; guarded by test |
| Treatment protocol (5 tiers incl. acute, prevention) | Done | `treatment[]` |
| Differential ranking for all 8 subtypes | Done, verified | `app/engines/differential.py` |
| Dermatology drug monographs (19 new) | Done | `data/seed/drugs.json` — 81 → 100 |
| Clinical evaluation harness | Done | `app/scripts/clinical_eval.py`, served at `/api/v1/validation/differential-eval` |
| Reference-integrity guarantee | Done | `tests/test_dermatology.py`, `tests/test_iran_brand_join.py` |
| `related_drugs` name rendering | **Fixed** (was a live bug) | `app/routers/knowledge.py`, `lib/types.ts` |

### 2.1 The eight dermatology conditions

Each record carries definition, epidemiology-shaped summary, pathophysiology,
age-dependent clinical presentation, red flags, investigations with an evidence
class, a five-tier treatment protocol, cited guidelines, and teaching pearls.

1. **Atopic Dermatitis** — UK Working Party criteria, filaggrin barrier failure
2. **Allergic Contact Dermatitis** — type IV hypersensitivity, patch testing
3. **Irritant Contact Dermatitis** — non-immunological, no sensitisation
4. **Seborrheic Dermatitis** — Malassezia, sebaceous distribution
5. **Nummular Eczema** — coin plaques, older adults, dry skin
6. **Dyshidrotic Eczema** — acral vesicles, nickel/cobalt, the sweat-gland misnomer
7. **Drug-Induced Dermatitis** — morbilliform vs SCAR discrimination
8. **Plaque Psoriasis** — IL-23/Th17, nail changes, psoriatic arthritis

### 2.2 The example from the brief, executed

The brief asked that "a patient presents with eczema" produce a differential rather
than a single label. The harness runs exactly this and reports:

```
derm-01  itchy flexural rash in a child with asthma
         → atopic-dermatitis (rank 1)
derm-02  linear blistering rash after a new belt buckle
         → allergic-contact-dermatitis (rank 1), not atopic
derm-03  burning hands after wet work
         → irritant-contact-dermatitis (rank 1), not allergic
derm-04  greasy yellow scale on scalp
         → seborrheic-dermatitis (rank 1)
derm-05  coin plaques on shins
         → nummular-eczema (rank 1)
derm-06  deep-seated palmar blisters
         → dyshidrotic-eczema (rank 1)
derm-07  rash 10 days after an antibiotic
         → drug-induced-dermatitis (rank 1)
derm-08  silvery plaques with pitted nails
         → plaque-psoriasis (rank 1)
```

All eight return distinct top answers. That property — **discrimination** — is what
a keyword matcher fails and what `test_the_eczema_subtypes_stay_distinct` now guards.

---

## 3. Validation results

### 3.1 What was run

`app/scripts/clinical_eval.py`, 14 synthetic cases, 36 checks:

| Property | Result |
|---|---|
| Expected diagnosis ranked **first** | 12 / 12 ranking cases |
| In top-3 | 12 / 12 |
| Sibling condition not confused | 8 / 8 dermatology cases |
| Thin case avoids a confident answer | 2 / 2 |
| Red flags present and surfaced | 1 / 1 |
| **Total checks failed** | **0 / 36** |

Regression: the original cardiology records (STEMI, HFrEF, AF) still rank first.

### 3.2 What this does **not** mean — read before quoting the number

**This is not a measure of diagnostic accuracy.** Specifically:

- The cases and the knowledge base were written by the same author, so the result
  measures **internal consistency**, not external validity.
- The cases are **synthetic**, constructed to exercise branches. No patient
  population, no negative controls — therefore **no sensitivity, specificity, or
  false-positive rate can be computed** from this run.
- **No physician has reviewed** the knowledge base, the guidelines, or the output.
- `heuristic_confidence` is explicitly **uncalibrated** and must not be read as a
  probability. The engine labels it `confidence_type: "heuristic-uncalibrated"`.
- The brief asked for "at least 100 diverse clinical cases". **14 were built**, not
  100. A hundred made-up cases would have produced a larger, more impressive and
  equally meaningless number; the honest alternative is the small adversarial set
  plus this statement.

These limitations are returned by the endpoint itself, in
`what_this_does_not_measure`, so they cannot be separated from the numbers.

---

## 4. Data sources

| Source | Content | Licence | Notes |
|---|---|---|---|
| WHO ICD-10 (2019) via `StefanoTrv/simple_icd_10` | 12,246 codes | CC0 | unchanged |
| Wikidata P494 | 1,477 Persian titles | CC0 | unchanged |
| Wikipedia fa langlinks | 20 Persian titles | CC BY-SA | exact-title match only |
| WHO ATC 2026 | 1,739 ATC5 codes | WHO | unchanged |
| FDA NDC via `fabkury/ndc_map` | 5,801 substances | US Gov — no copyright | unchanged |
| `arminaminii/iranian-pharmaceutical-drug-database` | 1,520 Iranian brands | **no licence stated** | attributed, not relicensed |
| **Dermatology content (this upgrade)** | 8 conditions, 19 drugs | **hand-written, unlicensed** | see §5 |

### 4.1 On the guideline citations

Every dermatology record cites guidelines with an explicit year (AAD, NICE, EADV,
EULAR, GRAPPA where relevant). The year is **asserted by a test** so an undated
citation cannot enter the seed.

**However:** the guideline text itself was **not fetched or machine-verified**
during this build. The citations name real organisations and real guideline series,
and the recommendations are standard practice, but **no automated check confirms
that the text matches the current version of each document**. A clinician must
verify each citation against the source before any of it is used at a bedside.
This is the single largest gap in the upgrade and is stated again in §6.

---

## 5. Licensing of the new content

The 8 dermatology records and 19 drug monographs were **written for this project**
and are covered by the repository's own licence. They are **not** derived from
UpToDate, DynaMed, BMJ Best Practice, or any other licensed database — no such
content was accessed, which also means **no such content is being redistributed**.

Drug mechanism, class and monitoring text follows standard pharmacopoeial
description. No numeric dose is asserted except where a formulation strength is
fixed by labelling (e.g. tacrolimus 0.1%, ketoconazole 2%). Where a dose is
label-dependent, the record **says so and defers to the current product
information** rather than reproducing a number that could drift out of date.

---

## 6. What was deliberately not built

The brief asked for 13 modules spanning 23 specialties. A faithful implementation
is person-years of clinical authoring and cannot be produced by generating text.
The following were **not** built, and each is a decision rather than an oversight:

| Asked for | Status | Why |
|---|---|---|
| 23 specialties | **8 dermatology conditions added** (19 → 27 diseases) | Content depth requires clinical authorship. Generating 200 disease records from a model would produce authoritative-looking text with no verified source — precisely what the brief forbids. |
| 100+ validation cases | **14** | See §3.2. Volume without a clinician is theatre. |
| FDA/DrugBank dosing | **Existing verified doses only** (your instruction) | No network access to authoritative dosing sources in this environment. Inventing doses is the one failure that kills patients. |
| 4 clinician modes (Physician/Pharmacist/Student/Patient) | **Not built** | Each mode is a different rendering of the same content, and building it on unverified content would multiply the surface of an unverified claim. It is the right *next* step once content is reviewed. |
| Case solver A–P output | **Partially exists** (`core/cases.py`, `/cases`) | The existing case module produces structured reasoning; it was not extended to the full A–P template. |
| Guidelines fetched live from WHO/NICE/ESC | **Not built** | No network path to those hosts from this environment. Citations are recorded, not retrieved. |

---

## 7. Bugs found and fixed during this upgrade

Three defects, all pre-existing or introduced by my own first pass, all caught by
verification rather than by reading:

1. **Four dangling drug references in the seed** — `clindamycin`, `cisplatin`,
   `pembrolizumab`, `cetuximab` were linked from disease pages but have no
   monograph, so the chips were 404s. Fixed (clindamycin → ceftriaxone; three
   chemotherapy agents removed, since the catalogue has no oncology drugs).
   Guarded by `test_no_disease_references_a_drug_that_does_not_exist`.

2. **`related_drugs` rendered as de-slugged text** — the page printed
   `tacrolimus-topical` as "tacrolimus topical" instead of "Tacrolimus (topical)".
   The API now returns `{slug, name}` like `/procedures` already did.

3. **Two invented specialty identifiers** — `allergy-immunology` and
   `occupational-medicine` are not in the specialty registry; the routing test
   caught them. Mapped to `allergy` + `immunology`; occupational medicine dropped
   as a specialty tag (the content still covers occupational exposure).

---

## 8. Test status

```
apps/api  660 passed, 3 skipped
apps/web   62 passed, 0 failed
tsc        clean
next build 35/35 pages
```

New tests added by this upgrade: **25**
- `test_dermatology.py` (19): completeness, dated guidelines, distinct key features,
  reference integrity, name rendering
- `test_clinical_eval.py` (6): harness properties + the test that forces the report
  to declare what it cannot measure

Two web tests also caught this upgrade and were satisfied rather than silenced: the
3D heart atlas requires every disease to be either drawn or **explicitly declared
undrawable with a translated reason**. All eight dermatology conditions are now
declared with a reason explaining why a cardiac model cannot render them
(`lib/atlas.ts`). This is the pattern the repository was built around — an omission
is not permitted, only a stated decision.

---

## 9. The honest summary

**What works now:** a clinician can open a dermatology condition, see the criteria
that distinguish it from its mimics, see which investigations separate them, see a
five-tier treatment protocol with cited guidelines, and see which drugs are
relevant — with every drug link resolving to a real monograph that carries
contraindications, renal and hepatic adjustment, and monitoring. The differential
engine ranks all eight subtypes correctly and keeps them distinct.

**What does not work yet:** the content is unreviewed by a physician; the guideline
citations are named but not verified against source text; 22 of the 23 requested
specialties remain at their previous depth; and 14 cases is not a validation study.

**What a reader should do with it:** treat it as a well-structured, transparently
sourced study aid and architecture, and verify every recommendation against the
current official guideline before it touches a patient. The system says this at the
point of use — on the page, in the API payload, and in the harness output — so the
disclaimer is not buried in a report like this one.
