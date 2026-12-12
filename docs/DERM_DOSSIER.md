# The seven-section disease dossier

**Route:** `GET /api/v1/dermatology/dossier/{identifier}`  
**Module:** `apps/api/app/integrations/disease_dossier.py`  
**Page:** `/dermatology/dossier`  
**Verified on:** 2026-12-11, against production (`cardioai-api.vercel.app`), live mode

The request was: *for every disease, when the user asks, seven classified and
up-to-date sections must come back.* The seven are fixed, the order is fixed, and
the answer is the same shape whether the disease is one of the eight authored
dermatology profiles or any of the 12,246 ICD-10 codes in the catalogue.

---

## The contract

| # | key | فارسی | English |
|---|---|---|---|
| 1 | `summary` | خلاصه بیماری | Disease summary |
| 2 | `epidemiology` | اپیدمیولوژی | Epidemiology |
| 3 | `treatment` | پروتکل درمانی | Treatment protocol |
| 4 | `histopathology` | بافت‌شناسی | Histopathology |
| 5 | `laboratory` | آزمایشات بیماری | Laboratory investigations |
| 6 | `special_populations` | گسترش در جمعیت خاص | Spread in special populations |
| 7 | `images` | عکس | Images |

`GET /dossier/sections` returns this contract on its own, so a client can render
the shell — headings and order — before a disease is chosen.

**Two readings drove the design.** «طبقه‌بندی‌شده» means the sections are
categories, not paragraphs: the same seven keys every time, so two diseases are
comparable and a missing section is visible. «به‌روز» means every section carries
a retrieval timestamp and prefers live sources over bundled seeds.

---

## Three statuses, and no fourth

Every section resolves to exactly one:

| status | meaning | what the UI shows |
|---|---|---|
| `sourced` | Content is present from the section's primary source | Rows, with citations |
| `partial` | Some groups answered; others produced nothing | Rows **plus** a note naming what is missing |
| `not_available` | Nothing was sourced | A reason code and a bilingual sentence |

`not_available` is never a bare null. It carries one of these codes:

| code | when |
|---|---|
| `no_curated_content` | No authored content exists for this section and disease |
| `source_unreachable` | The live source did not answer |
| `not_indexed` | The disease name resolved to no chapter in the reference index |
| `no_matching_literature` | The index answered but returned nothing |
| `no_images_licensed` | No image with a verified licence is held |
| `live_only` | The section is built from live sources only and was asked offline |

A live failure is reported as a failure. It is **not** silently backfilled with
seeded text, because a 2016 prevalence figure rendered today reads as current and
is not.

---

## Where each section comes from

The registry (`data/seed/source-registry.json`) now carries a `dossier_sections`
block that fixes this mapping, so it is data rather than scattered code.

| Section | Curated (seed) | Live | Notes |
|---|---|---|---|
| **خلاصه** | Profile summary + typical course | **MedlinePlus Connect** (ICD-10 keyed) | MedlinePlus is English-only; requesting `fa` returns `lang: "en"` |
| **اپیدمیولوژی** | Authored claims with DOI | **Europe PMC** (general + Iran-restricted) | Iranian studies come from a separate query, tagged as such |
| **پروتکل درمانی** | Lines of therapy, lowest to highest | **Europe PMC** guidelines query | Live papers are *evidence*, not a protocol — labelled so |
| **بافت‌شناسی** | Staged findings | **Europe PMC** pathology query | Pathology Outlines unreachable; StatPearls `Histopathology` is the reference fallback |
| **آزمایشات** | Indicated and *not* indicated tests | **Europe PMC** + StatPearls `Evaluation` | Names over-testing explicitly |
| **جمعیت خاص** | — (none) | **Europe PMC** × 4 populations | Pregnancy, lactation, children, older adults as separate groups |
| **عکس** | Licensed images with caption | **StatPearls figures** | Attributed. ISIC is **not** used — see below |

### Verified reachability

Each of these was called live on 2026-12-11. The result is recorded in the
registry with the exact query, so a claim of integration can be re-tested rather
than believed.

| Source | Result |
|---|---|
| NCBI E-utilities (`esearch`/`esummary`, db=books) | **Works.** `atopic dermatitis` → UID 4439720 → `NBK448071`, pubdate 2026 |
| StatPearls chapter HTML | **Works.** Sections parse by `## Heading`; figures carry "Contributed by" |
| MedlinePlus Connect | **Works.** ICD-10 keyed; `L20.9` → Eczema, Atopic Dermatitis (NIAMS) |
| Europe PMC | **Works.** 70 papers on AD + pregnancy; 18 with an Iran restriction |
| DermNet NZ | **Works.** ICD-10 + ICD-11 header, captioned images |
| Merck Manual Professional | **Works.** "Last updated Sept 2025" + named reviewers |
| ClinicalTrials.gov v2 | **Works** |
| WHO GHO | **Reachable but dermatology-empty.** No indicator matches `psoriasis`, `eczema`, or `skin` |
| ISIC Archive | **Reachable, filters ignored.** 581,002 images, but `diagnosis_1=` and `query=` return identical unfiltered results |
| Pathology Outlines | **Unreachable** |
| ARUP Consult | **Unreachable** (JS-rendered search, topic URLs 404) |

**WHO GHO is recorded as reachable-but-useless**, not as "integrated". That
distinction matters: a source that answers HTTP 200 and contains no relevant data
is worse than an absent one, because it looks like coverage.

**ISIC is deliberately not used to illustrate a diagnosis.** Its filter
parameters are silently ignored server-side, so an ISIC image next to "atopic
dermatitis" would be an arbitrary photograph. This is pinned by a test
(`test_isic_is_never_used_to_illustrate_a_diagnosis`).

---

## Any disease, not only the eight

The eight authored profiles return the richest dossiers. But «برای هر بیماری»
means *every* disease, so the resolver also accepts any of the 12,246 ICD-10
codes:

```
GET /dossier/L40.0          → authored profile (plaque psoriasis)
GET /dossier/J45            → catalogue profile (asthma), live-only
GET /dossier/E11.9          → catalogue profile (type 2 diabetes)
GET /dossier/search/دیابت    → catalogue search in Persian
```

A catalogue profile returns `catalogue_only: true`. Its sections are live-only,
so offline it legitimately reports 0% — and the UI labels it rather than letting a
live-only dossier look authored.

### Persian coverage is stated, not assumed

`data/seed/icd10-names-fa.json` holds Persian titles for **1,497 of 12,246
codes (12.2%)**. A Persian query that matches nothing says so and gives that
figure. It never falls back to English results presented as the Persian answer.

---

## Two mistakes this feature fixed

Both were caught by tests, and both are worth recording because the failure modes
were silent.

**1. The resolver guessed.** An early version tested every profile's alias list
against the query with `any(a in names)`. Because the query itself was in each
profile's candidate list, every profile matched equally and the *first* one won —
so `psoriasis` resolved to **atopic dermatitis**. The fix scores candidates by
match length, requires at least three characters, and returns `None` rather than
a first match.

**2. Whitespace matched everything.** `"   "` strips to `""`, and `"" in x` is
`True` for every `x`, so a blank query scored every alias. There is now an
explicit guard, and a test (`test_unmatched_identifiers_return_none_not_a_guess`)
that puts whitespace in the junk list.

---

## Response shape

```jsonc
{
  "slug": "atopic-dermatitis",
  "name_en": "Atopic Dermatitis",
  "name_fa": "درماتیت آتوپیک",
  "icd10": "L20.9",
  "catalogue_only": false,
  "live": true,
  "sections": [
    {
      "key": "epidemiology",
      "order": 2,
      "title_fa": "اپیدمیولوژی",
      "title_en": "Epidemiology",
      "status": "sourced",
      "sources": ["curated_dossier", "europepmc", "europepmc_iran"],
      "retrieved_at": "2026-12-11T09:14:02Z",
      "curated": [ { "claim_en": "…", "source": "…", "url": "…", "_verified": true } ],
      "live":    [ { "title": "…", "year": "2026", "kind": "iran", "url": "…" } ],
      "item_count": 7
    }
  ],
  "completeness": { "sourced": 5, "partial": 1, "not_available": 1,
                    "sections_total": 7, "percent": 86 },
  "gaps": [ { "section": "special_populations", "reason": { "code": "…", "fa": "…" } } ],
  "generated_at": "2026-12-11T09:14:03Z",
  "policy_fa": "هر بخش یا با منبع و زمان بازیابی آمده، یا با ذکر دلیل «ناموجود» اعلام شده است. …"
}
```

`curated` and `live` are separate arrays in every section and are never merged
server-side. A reader can always tell which content was verified when the seed was
written and which was fetched seconds ago.

---

## Routes

| Method | Path | Purpose |
|---|---|---|
| GET | `/dossier/sections` | The seven-section contract + every reason code |
| GET | `/dossier/{identifier}` | The dossier. `?live=false` for curated-only |
| GET | `/dossier/{identifier}?section=` | One section only |
| GET | `/dossier/search/{query}` | Catalogue search, EN + FA, with coverage |

`{identifier}` accepts: a slug, an ICD-10 code (`L40.0`, `l400`, `l40`), an
English name, or a Persian name. No match → **404**, never a guessed disease.

---

## Tests

`apps/api/tests/test_disease_dossier.py` — 74 tests. They cover the contract
(seven keys, order, Persian wording), the invariant that *every* section is either
filled or reasoned, resolution correctness and refusal, the catalogue path, the
two resolver bugs above, parser fixtures for MedlinePlus / Europe PMC /
StatPearls, the one-broken-builder-does-not-sink-six rule, image licensing, and
the registry's section map.

Parsers are tested against trimmed real payloads, not invented ones, because the
shape is the part that breaks when a third party changes its mind.

---

## Two production defects found after first deploy

Both were found by calling the deployed endpoint rather than by reading the code,
and both are recorded because the code looked correct in each case.

**1. Live mode returned every section empty.** The first production call reported
`source_unreachable` for all seven live sections. The obvious reading — "Vercel
blocks egress" — was wrong: `/sources/probe` from the same lambda showed five of
six sources reachable, and Europe PMC specifically failing with an **8.2 s read
timeout** on a one-result query.

The cause was request structure, not connectivity. Each section fetched its own
sources in sequence, so a full dossier issued about a dozen Europe PMC queries
plus a StatPearls resolve and chapter fetch, one after another, each with a 9 s
envelope. At 8.2 s the later calls could never succeed; the request was spending
its time waiting its own turn.

Two changes, and one measurement:

| | before | after |
|---|---|---|
| Section builds | sequential | concurrent (`ThreadPoolExecutor`) |
| StatPearls chapter | resolved per section (2×) | once per request (`LiveContext`) |
| Per-call timeout | 9 s | 20 s, inside a 60 s function |
| **Wall time, 12 remote calls** | **~18 s** | **3.0 s** |

The chapter is resolved under a lock so two builders cannot both pay for it, and
the context never outlives its request — a warm container must not pin a chapter
that upstream has since updated. Ordering is restored explicitly after the
fan-out, because threads do not have an order and the contract is one.

**2. Stale responses were served with a fresh-looking timestamp.** Once live mode
worked, a section reported `retrieved_at` ten minutes in the past — older than the
running deployment. The CDN had cached the response, so the timestamp described
the cached fetch, not the request. `retrieved_at` is the entire basis of the "up
to date" claim, so a cached one is worse than none. Live dossier responses now
send `Cache-Control: no-store`; the deterministic `live=false` variant is allowed
a short `max-age`.

## Limiting facts

Stated here because they are properties of the sources, not bugs:

- **No source in the audited set returns Persian.** Every Persian string in a
  dossier is authored by us — section headings, notes, reason sentences. Clinical
  content from MedlinePlus, Europe PMC and StatPearls is English. The UI says so
  rather than machine-translating and implying otherwise.
- **`special_populations` is live-only.** It has no seed content by design, since
  a hand-written "pregnancy" paragraph is exactly the kind of unsourced claim this
  build refuses to make.
- **The live sources are unreachable from the build sandbox** (no Python egress);
  only the document fetcher reaches them. In production they are called per
  request, and each failure degrades that one section to `source_unreachable`.
- **WHO GHO cannot supply epidemiology** despite being live. No dermatology
  indicator exists.
- **Registry `version` and `verified_on` are separate fields.** Correcting one
  does not correct the other — a mistake made and fixed during this build.

---

## The seven sections in the chat (2026-12-11)

The dossier used to live only at `/dermatology/dossier`. It now arrives with the
chat turn as well, as a structured `dossier` field beside `answer_markdown` —
never as prose, because a section's status, its sources and its retrieval time
must reach the reader unchanged.

### Detecting the disease

`app/orchestrator/disease_detect.py` answers one question: which single disease
is this turn about. It is deliberately conservative, because a false positive
bolts seven clinical sections onto a drug-dose question.

| Rule | Why it exists |
|---|---|
| Longest match wins | "chronic kidney disease" must not be shadowed by "disease" |
| Word boundaries, after punctuation is normalised | the first version compared space-delimited terms to raw text and missed every question ending in "?" |
| One generic word is never a disease | "pregnancy", "follow up", "screening" all head ICD titles; `pregnancy` hijacked "asthma in pregnancy" into `Z32.0` |
| Authored profile beats catalogue alias | "psoriasis" must reach the curated profile, not bare `L40` |
| No morphology rules over ICD titles | stripping "type 2" turned "Encounter for pregnancy test" into the term `pregnancy` |

### `data/seed/disease-aliases.json`

112 hand-checked entries across 22 specialties. ICD-10 is a coding system, not a
clinical vocabulary: it has no bare entry for "diabetes" (only Type 1 and Type 2)
and none for "COPD" as words, so a clinician typing either matched nothing. Two
tests keep the file honest:

* every alias names a code that exists — this caught dengue written as `A90`
  when the catalogue has `A97`;
* every alias term actually resolves — this caught dead two-letter acronyms
  (`hf`, `mi`, `af`, `pe`, `ms`, `ra`, `tb`) that were below the minimum term
  length and silently never matched.

### What the chat shows

`DossierSections.tsx` renders the seven sections inline; `DossierRoutePanel.tsx`
shows the pipeline that produced them, collapsed but never hidden — including
steps that *did not run*, because a skipped step is the most informative row when
a section is empty.

An emergency turn never carries a dossier: the escalation is the answer then.

---

## Beyond dermatology

The seven sections are a contract about diseases, not about a specialty. Nine
tests pin this: eight non-dermatology diseases (E11, I50, J45, N18, G40, F32,
C50, M05) each return the same seven keys in the same order, with live sources
stubbed so the assertion is about routing rather than about the network.

`summary` stays `not_available` for a catalogue-only disease by design: it is
authored prose, and a paper title is not a summary.

---

## Every disease, every category (2026-12-11)

«برای همه بیماری‌های همه کتگوری‌ها این ۷ بخش باشد.»

Checked properly rather than assumed. Three findings, in order of how much they
mattered.

### What was already true

All 12,246 catalogue codes resolve, and every one returns the seven sections in
contract order. `tests/test_universal_coverage.py` asserts this exhaustively —
all 12,246 codes, all 22 chapters, no sampling — plus that every empty section
carries a reason code in both languages. A per-chapter parametrisation means a
failure names the chapter it broke.

Structurally true is not what a physician means, though. Measured against what a
user actually sees, **99.8% of sections were `not_available`**.

### Three real causes

**1. The one source that answers every disease was barely used.** StatPearls
chapters carry `## Heading` markers written for exactly these sections —
Epidemiology, Treatment/Management, Evaluation, Pathophysiology. Only `laboratory`
and `images` read them; the other five went looking for papers. The mapping is
now explicit in `reference_sections.py`, and a typical internal-medicine chapter
fills **six of seven** sections from a single fetch. `images` has no heading on
purpose: a paragraph about pathophysiology is not a licensed photograph.

**2. The search term made real evidence look absent.** `E11.9` is "Type 2
diabetes mellitus without complications". Sent verbatim to Europe PMC that
matches nothing, and the UI reports `no_matching_literature` — a fact about our
string presented as a fact about the world. **1,352 titles** carried a
`with`/`without` tail. Two regex rewrites made it worse (the third version still
kept "without complications" *and* still kept ", unspecified"), so it is a split
on the first qualifier now — readable, and pinned by a test that walks the whole
catalogue asserting no cleaned name contains a qualifier at all. A companion test
proves cleaning never invents a word: every token must appear in the source title.

**3. `U07.1` — COVID — could not be typed.** The code pattern was
`[A-TV-Z][0-9]{2}`, which excludes `U`, which is where ICD-10 puts COVID and the
special-purpose codes. The one code most likely to be on a 2020s chart was the
one the detector could not read.

### The classification floor

With no live source answering, a catalogue disease showed seven empty sections.
Each one correctly stated a reason, and the page still read as broken. `summary`
now publishes the disease's place in the WHO ICD-10 hierarchy — chapter, block,
official titles, all quoted from `icd10-catalog.json` — marked `partial`, never
`sourced`, with a note saying in both languages that this is a classification
position and not a clinical summary.

The guard against drift is structural, not lexical. Checking the finished row for
clinical vocabulary does not work: the WHO's own block titles contain
"symptomatic", "drug-induced" and "without complication", so a vocabulary guard
would have to be weakened until it guarded nothing. Instead every fragment of the
row must match a catalogue string verbatim. A future change that adds a sentence
about symptoms cannot survive that.

Result offline: 0% → 14% for every code in the catalogue. With live sources
answering, 71%+.

### What is still honestly missing

Content depends on a live source. With sources unreachable the sections say
`source_unreachable`, which is the contract — filling them from anything else
would be the invention the whole design forbids. `images` is empty for most
diseases because only one connected provider carries licensed figures with
attribution. Both are stated per section in both languages rather than smoothed
over.

## The spoken name of a cancer (2026-12-11)

A question that named a cancer by its common name produced no dossier at all.
"thyroid cancer" matched nothing, and so did ten others: stomach, liver, kidney,
bladder, ovarian, pancreatic, skin, cervical, bone, anal.

**Cause.** ICD-10 stores cancers as "Malignant neoplasm of X". The keyword index
was built from the catalogue titles, so it held the coding form and not the form
anyone writes. The catalogue was complete; the index spoke the wrong language.

**Fix, and what it deliberately is not.** `_reversed_terms()` reverses the exact
prefix "Malignant neoplasm of " into "<site> cancer", with an explicit map
(`_SITE_SPOKEN`) for sites whose spoken adjective differs from the anatomical
noun: ovary→ovarian, pancreas→pancreatic, cervix uteri→cervix. This is a
reversal of one known shape, not a permutation of 12,246 titles. A general
shuffle would have generated tens of thousands of phrases nobody types and made
the index both slower and more prone to false matches.

**Two defects found on the way, both worse than the original miss:**

1. `Carcinoma in situ: Lip, oral cavity and pharynx` (D00.0) registered the bare
   head "carcinoma in situ" as a search term, because `_catalogue_terms` split on
   the colon and kept the prefix. That phrase names a *category* spanning dozens
   of codes, so any `in situ` question resolved to whichever code sorted first:
   "carcinoma in situ of cervix" returned an oral-cavity dossier. Colon-qualified
   titles no longer contribute a head at all, and `_is_site_less()` rejects any
   head that is only a category ("carcinoma in situ", "malignant neoplasm").

2. `C73` carried the Persian name «نئوپلاسم غدد درون‌ریز» — the *chapter's* name
   (endocrine neoplasm), not the thyroid's. Eleven further seeded names were
   wrong in the same family of ways. See below.

## Persian names that were wrong (2026-12-11)

Seventeen of the 1,497 Wikidata-sourced Persian labels did not name the disease
the code names. They are removed, listed under `rejected` in
`data/seed/icd10-names-fa.json` with the reason, and the code now falls back to
its English title — visibly English — rather than to a confidently wrong Persian
name.

Three shapes, all of which had reached the chat:

| Shape | Codes | What was shown |
|---|---|---|
| A brand instead of a disease | A63.0, B97.7, D06, N87, N89.3, N90.3, C51, C52, C53 | «گارداسیل» — an HPV vaccine |
| A different organ | C20, C21 | «سرطان روده بزرگ» (colon) for rectum and anus |
| A subtype as the whole code | C37, C40, C41, C49, C56, C73 | «دیس‌ژرمینوما» for ovarian cancer |

`apps/api/tests/test_persian_names_are_true.py` checks all three shapes over
every entry, so a re-harvest that reintroduces them fails the suite. Coverage
dropped from 1,477 to 1,460 Wikidata labels plus 20 Wikipedia ones; that is the
honest number and `docs/CATALOGUE_COVERAGE.md` states it.

**A held name must reach the reader.** «سرطان کبد» was already in the reviewed
alias file for C22, and a Persian question was answered with the Latin title
anyway, because `profile_from_icd` read only the translation file. Both sources
now feed the profile and the match, translation file first — it is keyed to the
exact code, while an alias term names the disease as it is commonly asked for.

**Short Persian names.** The three-character floor in `detect()` was a Latin
rule ("mi", "ms", "pe" are ordinary words and units) applied to every script, so
«سل» — tuberculosis — matched nothing. The floor now applies only to ASCII.
