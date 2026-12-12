# What "all diseases, all drugs" means in this build

This file answers one question, because the product was changed to answer it:
the app is no longer cardiology with extra conditions, it is an entry point to
medicine. So — what does it actually know?

## The two numbers that matter

| | Named | Explained |
|---|---:|---:|
| Diseases | **12,246** | **19** |
| Drugs | **5,801** | **81** |
| Iranian brand names | **1,520** | **0** |

*Named* means: the code or substance exists in an index, has an official title,
can be looked up by code, by name, by Persian name (1,477 diseases) and by
Iranian trade name (*e.g.* «لوسار» → losartan).
*Explained* means: a written record with symptoms, diagnostics and treatment.

Nineteen against 12,246 is not a rounding error, it is the honest shape of the
thing. Every screen shows which of the two it is showing. That is enforced by
`depth` on every catalogue response, not by a disclaimer at the bottom.

## Where the data comes from

| Dataset | Licence | Size | Vendored as |
|---|---|---|---|
| WHO ICD-10 (2019) | CC0-1.0 | 22 chapters, 274 blocks, 12,246 codes | `data/seed/icd10-catalog.json` |
| Wikidata ICD-10 Persian labels (P494) | CC0-1.0 | 1,460 titles, 17 rejected | `data/seed/icd10-names-fa.json` |
| English Wikipedia fa-langlinks | CC BY-SA 4.0 | 20 more titles | same file |
| WHO ATC/DDD Index, 2026 snapshot | WHOCC index | 5,678 substances | merged into `drug-catalog.json` |
| FDA NDC Directory 2020-06-17 | US Govt work | 1,896 substances, 469,166 products | merged into `drug-catalog.json` |
| Iranian pharmaceutical drug database | **no licence declared** | 51,490 products, 2,902 trade names | `data/seed/iran-brands-atc.json` |

Everything is vendored. A serverless host has no disk to download into, and a
reference that changes under a clinician mid-session is worse than one that is a
year old and says its version.

### Why the drug index is a merge, not a swap

FDA NDC only knows what is sold in the United States: 1,896 substances, no
combinations, 80 DDDs. Antibiotics common in Iran — cefalexin, spiramycin,
artesunate — were unreachable through it. WHOCC lists 5,678 substances and gives
every combination its own ATC5.

Their union is **5,801 substances, 847 ATC4 groups, 682 combinations, 80 DDDs**,
and every row records which sources it came from (`who`, `ndc`, or both). The
DDD count did not grow with the merge, so the caveat below still applies:
a DDD is a statistical unit, not a dose to give anyone.

### Why the Iranian brands are a join, not a guess

A trade name cannot be derived from a molecule, so the brand book is keyed by the
generic name the Iranian source printed and joined to ATC5 through that name.
Iranian pharmacy spells them differently from the WHO index — `Cefalexin`,
`Acyclovir`, `Aspirin`, `Mesalamine` — so there is a synonym table, and **every
entry in it was checked by hand as the same molecule**.

An earlier draft scored candidates by edit distance. It proposed
`Cloxacillin ~ dicloxacillin`, and worse, `Folinic acid ~ folic acid` and
`Vitamin B12 ~ thiamine`. Those are different drugs, and the cost of the
confusion is a wrong box on the counter. Fuzzy matching is not in the pipeline.

Result: **1,520 trade names reaching 1,724 ATC5 codes (29.7% of the drug index)**,
each carrying the manufacturer, dose forms, IRC registration (68% of products) and
the English and Persian generic names. 895 of the source's 1,892 generic names
mapped; **997 did not and are not included** — mostly Iranian-only combination
products and older molecules absent from both reference sets. Both numbers are
written into the seed file and shown in the app.

The source repository declares **no licence**. That is recorded in the seed's
`source` block and repeated here rather than glossed over.

## Persian names are three different things

The app distinguishes them, because flattening them would be a lie:

| Source | Count | What it is | API field |
|---|---:|---|---|
| Wikidata label for the code | 1,460 | a sourced name for that exact code | `title_fa_source: "wikidata"` |
| English Wikipedia → Persian article | 20 | the fa Wikipedia title of the same article | also `"wikidata"` |
| Hand-written common name | 15 | what people say, may differ from the label | `title_fa_source: "synonym"` |
| Rejected — label named a different thing | 17 |
| No Persian name | 10,751 | falls back to English, visibly | `title_fa_source: "none"` |

Wikidata calls schizophrenia «روان‌گسیختگی»; every Iranian says «اسکیزوفرنی».
Search matches both. The display shows the label, the alias is listed beneath it,
and the hand-written ones carry a visible mark. Nothing is machine-translated.

### Rejected labels (17)

The Wikidata harvest attached 17 labels to codes the label does not describe.
They are listed in the seed under `rejected` with the reason, and are not
rendered in either language — the code falls back to its English title, which is
visibly English, rather than to a Persian name that is confidently wrong.

The failures were not typos. Three shapes:

* **A brand instead of a disease.** `A63.0`, `B97.7`, `D06`, `N87`, `N89.3`,
  `N90.3`, `C51`, `C52`, `C53` all carried «گارداسیل» — the name of an HPV
  vaccine. A question about cervical cancer was answered with the name of a
  vaccine.
* **A different organ.** `C20` (rectum) and `C21` (anus) carried «سرطان روده
  بزرگ» (colon cancer).
* **A subtype masquerading as the whole code.** `C56` (ovary) carried
  «دیس‌ژرمینوما», `C40`/`C41` «استئوسارکوما», `C49` «همانژیوپریسیتوما», `C37`
  «کارسینوم تیموس», `C73` «نئوپلاسم غدد درون‌ریز» (the chapter's name, not the
  gland's).

`apps/api/tests/test_persian_names_are_true.py` re-checks all three shapes over
every entry, so a re-harvest that reintroduces them fails the suite.

## What is deliberately missing

- **Persian titles for 10,734 of 12,246 codes.** Wikidata does not have them, and
  no other open source does either — GitHub and PyPI were searched and returned
  nothing. A machine translation would put a plausible but unreviewed name on
  12,246 medical codes, so the 12.2% stays 12.2% and says so.
- **Ten of twelve per-chapter gaps.** Coverage is uneven by construction: chapter
  V (mental) is 30% because Wikidata is rich there, chapter XX (external causes)
  is 0.1% because it is not. Per-chapter counts are in the seed's `coverage`.
- **Explanations for 5,720 of 5,801 drugs.** These are index rows, not
  monographs. A DDD appears for 80 substances with that note attached.
- **Any clinical advice on a catalogue row.** Refusing to generate it is the
  reason the catalogue is safe to publish at this breadth.

## What is genuinely new and works

- Every ICD-10 code and ATC substance is addressable at `/catalogue`, and every
  drug page lists its Iranian trade names.
- `depth: "curated" | "catalogue"` on every row; a parent code reaches the record
  written on its child (`I21` → `stemi`) without claiming siblings.
- Unified search reaches the index: "cholera" and "dulaglutide" return results
  where they previously returned nothing, ranked below any written page.
- Persian search over 1,497 titles plus 15 hand-written synonyms: «سکته قلبی», «نارسایی قلب»,
  «سینه پهلو», «اکلامپسی», «اسکیزوفرنی», «زخم معده», «میگرن», «سرطان پستان».
- Iranian trade names in search and on the drug page: «لوسار» and «کوزار» →
  losartan, «آموکس» → amoxicillin, «سپورکس» → cefalexin, «والترکس» →
  valaciclovir.

## The three bugs worth recording

**«وبا» (cholera) used to return «جینکوبیلوبا» (ginkgo biloba).** Arabic script
joins its words, so a substring matcher was matching *inside* a word — silently,
for every Persian query. Persian now requires exact, prefix or word-start
matches; Latin keeps substring, where a delimiter makes it meaningful.

**Salt names collapsed into one bucket.** `canonical()` strips the salt form
from a drug name so `metformin hydrochloride` and `metformin` meet. Every word in
`calcium citrate` is a salt word, so both were stripped and the name became `""` —
and `""` was a usable dictionary key. Sixteen substances then shared one index
entry, and an Iranian brand whose generic was a salt inherited all nineteen of
their ATC codes. In the UI, searching «وبا» returned calcium citrate labelled
«نیترات نقره» (silver nitrate). The fix keeps a name that is entirely salt words,
refuses to store an empty key, and a test asserts the index has no `""`.
`test_iran_brand_join.py` would fail on the old behaviour.

**Persian long vowels drift between spellings.** The Iranian source writes
«لواتیروکسین»; users type «لووتیروکسین». A cluster of و/ی/ا collapses to one
placeholder before comparison — a placeholder and not a letter, because collapsing
to و swallowed a following ا and broke «آسیکلوویر».

## Verification

- API: **622 passed, 3 skipped** (`apps/api/.venv/bin/python -m pytest`).
- Web: `npm run build` — 34 routes.
- The Iranian seed is reproducible:
  `python -m app.scripts.import_iran_brands_atc --xlsx iran_drug_database.xlsx`
  regenerates it byte-for-byte from the source spreadsheet.
- `docs/CLASSIFICATION_REPORT.md` carries the same claims with per-item states,
  and its totals are re-derived by a test so it cannot drift.
