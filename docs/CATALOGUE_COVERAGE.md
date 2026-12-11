# What "all diseases, all drugs" means in this build

This file answers one question, because the product was changed to answer it:
the app is no longer cardiology with extra conditions, it is an entry point to
medicine. So — what does it actually know?

## The two numbers that matter

| | Named | Explained |
|---|---:|---:|
| Diseases | **12,246** | **19** |
| Drugs | **1,896** | **81** |
| Iranian brand names | **0** | **0** |

*Named* means: the code or substance exists in an index, has an official title,
can be looked up by code, by name, and (for 1,108 diseases) by Persian name.
*Explained* means: a written record with symptoms, diagnostics and treatment.

Nineteen against 12,246 is not a rounding error, it is the honest shape of the
thing. Every screen shows which of the two it is showing. That is enforced by
`depth` on every catalogue response, not by a disclaimer at the bottom.

## Where the data comes from

| Dataset | Licence | Size | Imported by |
|---|---|---|---|
| WHO ICD-10 (2019) | CC0-1.0 | 22 chapters, 274 blocks, 12,246 codes | `data/seed/icd10-catalog.json` |
| Wikidata ICD-10 Persian labels (P494) | CC0-1.0 | 1,108 titles (9.0% of codes) | `data/seed/icd10-names-fa.json` |
| FDA NDC Directory with ATC5/ATC4 | US Govt work | 1,896 substances, 542 groups, 469,166 product rows | `data/seed/drug-catalog.json` |

Both are vendored in the repository. A serverless host has no disk to download
into, and a reference that changes under a clinician mid-session is worse than
one that is a year old and says its version.

## What is deliberately missing

- **Iranian trade names: 0.** The importer exists and is tested
  (`app/scripts/import_iran_brands.py`, validator in `core/iran_brands.py`), but
  no Iranian list has been supplied. Nothing was written from memory. The app
  reports this state through `/api/v1/knowledge/iran_brands_status`.
- **Persian titles for 11,138 codes.** Wikidata does not have them. Search
  falls back to English visibly; the API returns `null`, never a translation.
- **Dose, interactions, contraindications for 1,815 of 1,896 drugs.** These are
  index rows, not monographs. A DDD appears for 80 substances and carries the
  note that it is a statistical unit, not a recommended dose.
- **Combination products.** The ATC build has none — a gap in the source file,
  not a silent filter.
- **Any clinical advice on a catalogue row.** Refusing to generate it is the
  reason the catalogue is safe to publish at this breadth.

## What is genuinely new and works

- Every ICD-10 code and ATC substance is addressable at `/catalogue`.
- `depth: "curated" | "catalogue"` on every row, and a parent code reaches the
  record written on its child (`I21` → `stemi`) without claiming siblings.
- Unified search now reaches the index: "cholera" and "dulaglutide" return
  results where they previously returned nothing, ranked below any written page.
- Persian search over 1,108 titles: «سنگ کلیه», «سرطان روده», «هپاتیت ب»,
  «پارکینسون», «کم خونی», «کروناویروس» resolve.

## The bug worth recording

«وبا» (cholera) used to return «جینکوبیلوبا» (ginkgo biloba). Arabic script
joins its words, so a substring matcher was matching *inside* a word — silently,
for every Persian query. Persian now requires exact, prefix or word-start
matches; Latin keeps substring, where a delimiter makes it meaningful.

## Verification

- API: 592 passed, 3 skipped (`apps/api/.venv/bin/python -m pytest`).
- Web: `npm run build` — 34 routes.
- `docs/CLASSIFICATION_REPORT.md` carries the same claims with per-item states,
  and its totals are re-derived by a test so it cannot drift.
