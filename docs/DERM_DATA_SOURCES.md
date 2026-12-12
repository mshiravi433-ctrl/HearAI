# Dermatology Intelligence — Data-Source Documentation

**Version:** 2026-12 | **Registry:** `data/seed/source-registry.json` v2026-12-11

The registry is the authority for every integration claim in this codebase. This
document records what was retrieved, from where, and what could not be.

---

## Registry summary

| Status | Count | Meaning |
|---|---|---|
`integrated` | 1 | Retrieved and bundled as curated seed content |
`api_reachable` | 9 | Callable; exercised against recorded payloads in tests |
`page_reachable` | 2 | HTML answers and parses, but no documented API; best-effort |
`search_only` | 9 | No usable API or terms forbid automated retrieval; linked only |
`blocked_egress` | 7 | Host unreachable from this environment |
`requires_licence` | 3 | Contract required; no key present, refused before any call |

Total: **31 sources**.

Eight sources were added when the seven-section dossier was built
(2026-12-11): MedlinePlus Connect, NCBI E-utilities, DermNet NZ, Merck Manual,
WHO GHO, Pathology Outlines, ARUP Consult, and a correction to ISIC. Each carries
the exact query that was run and what came back. `page_reachable` is a new status
for a source that answers HTML and parses but publishes no API — weaker than
`api_reachable` and stated as such. `ISIC Archive` moved from `blocked_egress`
(the recorded finding was wrong — the API is reachable) to `search_only` with the
caveat that its filters are ignored server-side.

See [DERM_DOSSIER.md](DERM_DOSSIER.md) for the section→source map.

---

## Integrated (1)

### NCBI StatPearls

Curated reference content, retrieved and bundled into `dermatology-deep.json`.
Each claim carries its source and a `verified` flag. StatPearls is a
peer-reviewed reference collection; individual chapters are attributed, not
aggregated.

---

## API-reachable (6)

| Source | Endpoint | Used for | Explicit limit |
|---|---|---|---|
| **openFDA** | `/drug/label.json` | Label sections: indications, dosage, contraindications, boxed warnings, adverse reactions, interactions, populations, pregnancy, nursing, paediatric, geriatric | **US labelling.** Every response carries the jurisdiction note; never presented as universally applicable. |
| **RxNorm** | `/REST/rxnav` | Strength-bearing product concepts | Naming, **not a dosing authority**. Ingredient-level (`IN`) concepts are filtered out because they carry no strength. |
| **DailyMed** | `/services/v2` | SPL fallback | US |
| **ClinicalTrials.gov** | `/api/v2/studies` | Registration records | **Registration is not a result** — every response says so. |
| **Europe PMC** | `/europepmc/webservices/rest/search` | Literature, all eight domains | **Abstracts only** unless open access. A conclusion in an abstract is not the paper's conclusion. |
| **PubChem** | `/rest/pug` | Compound identity for herbals | Identity only; no efficacy claim derives from it. |

### Verification method

The build environment has no Python egress. Each connector is tested against a
payload captured through the document fetcher at build time and stored in
`snapshots.py`. That gives real parsing against real shapes without claiming a
live call happened.

`snapshots.py` is test-only. `connectors.py` never reads it. No user ever sees a
snapshot as if it were live data.

---

## Search-only (9)

| Source | Why not integrated |
|---|---|
| **LactMed** | HTML-only; no API. Lactation drug data is surfaced as a link. |
| **DermNet NZ** | Terms prohibit automated retrieval; the licence page itself failed to load. |
| **AAD** | No public API for guideline retrieval. |
| **EuroGuiDerm** | PDF guidelines; no structured endpoint. |
| **BAD** | Same. |
| **NICE** | Pathways are HTML; no licensed API. |
| **EMA** | SmPC documents are PDF. |
| **NCCIH** | Herbal safety pages are HTML prose. |
| **Kew POWO** | No public API for this use. |

For all nine, the platform may link but does not scrape. This matters for
phytotherapy in particular: NCCIH and Kew are the two sources that would most
strengthen the herbal safety sections, and both are link-only.

---

## Blocked egress (6)

| Source | Failure |
|---|---|
| **ISIC Archive** | Connection blocked from this environment |
| **Semantic Scholar** | Connection blocked |
| **Iran FDA** | HTTP 500 during the build window |
| **Iran NFI** | HTTP 500 |
| **Iran IRC** | HTTP 500 |
| **Iran TTAC** | Connection blocked |

The four Iranian sources matter for the country-availability section of drug
dossiers, which is therefore sourced from `iran-brands-atc.json` (a bundled
catalogue) rather than live regulatory data. `iran-brands.json` is **empty by
design** — it is a slot for Iranian brand data that was not retrievable, and it
is not filled with guesses.

---

## Licence-required (3)

| Source | Would provide |
|---|---|
| **WHO ICD** | ICD-11 codes. ICD-10 is bundled from the public catalogue; **ICD-11 is a declared gap** — `diseases.json` has no `icd11` field. |
| **Cochrane** | Systematic reviews. Abstracts are occasionally reachable via Europe PMC; full reviews are not. |
| **DrugBank** | Interaction data. `interactions.json` is hand-curated instead, and its dermatology coverage is zero — stated, not hidden. |

`connectors._get()` checks the registry status **before** touching the network,
so a licence-required source cannot be attempted silently with no key.

---

## Literature retrieved for the phytotherapy seed

These were fetched during the build and their identifiers are stored in
`dermatology-phytotherapy.json`:

| Anchor | Citation | Role |
|---|---|---|
| **Nigella sativa** | Nasiri 2022, *Evid Based Complement Alternat Med* 2022:7993579 · PMID 36518853 · doi 10.1155/2022/7993579 | Systematic review + meta-analysis of RCTs — strongest herbal anchor |
| Nigella harm | Burle 2026, *Contact Dermatitis* · PMID 42896557 · doi 10.1111/cod.70276 | AGEP-like reaction |
| Nigella harm | Assier 2023, *Contact Dermatitis* 88(3):245–246 · PMID 36494318 | Severe connubial ACD |
| **Aloe vera** | Syed 1996, *Trop Med Int Health* 1(4):505–509 · PMID 8765459 | Placebo-controlled, benefit |
| **Aloe vera — negative** | Paulsen 2005, *JEADV* 19(3):326–331 · PMID 15857459 | **Negative** double-blind RCT — stored as a negative result |
| Aloe vera | Choonhakarn 2010, *JEADV* 24(2):168–172 · PMID 19686327 | RCT vs 0.1% triamcinolone |
| Aloe vera | Miroddi 2015, *Phytother Res* 29(5):648–655 · PMID 25756474 | Clinical pharmacology review |
| **Chamomile** | Menêses 2024/2025, *Radiother Oncol* 199:110440 · PMID 39032836; *Strahlenther Onkol* 201(2):115–125 · PMID 39283344 | RCTs in radiation dermatitis |
| **Curcumin** | Kantasa 2025, *Drug Des Devel Ther* 19:5387–5414 · PMID 40589446 | Review — **no trial-level rows**, formulation/mechanism |

The negative aloe RCT is stored deliberately. A phytotherapy seed that lists only
positive trials misrepresents the literature, and the site's credibility depends
on the negative result being visible.

---

## What the registry makes unclaimable

Because the registry records status, these statements cannot be made without
contradicting it:

- That WHO ICD-11 codes are available — they are a declared gap.
- That Cochrane reviews are integrated — licence-required.
- That DrugBank interactions are covered — hand-curated substitute, zero derm pairs.
- That Iranian regulatory availability is live — four sources blocked.
- That ISIC image data is available — blocked egress.

Each of these appears in the UI as a gap, not a blank.
