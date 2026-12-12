# CardioAI — final report

**Date:** 10 December 2026
**Branch:** `arena/82010e90-hearai`
**Base:** `b7cddff` (main) → HEAD at time of writing
**Live web:** https://cardioai-omega.vercel.app (deployed at `1429f05`)
**Live API:** https://cardioai-api.vercel.app (deployed at `1429f05`)

---

## 1. What was built

Twenty-one sections of a reference platform, not a demo. The count below is the
count a reader can verify against the running system.

| | |
|---|---|
| Commits on this branch | 17 dedicated to this brief |
| Lines changed | 58,401 across 202 files (branch total) |
| API operations | **83**, over 78 paths |
| Routers mounted | **18** |
| Web routes | **35** |
| Tests | **342 passing**, 0 failing |
| Knowledge graph | 208 nodes, 360 edges, 18 evidence documents, 17 guidelines |
| Seed content | 16 diseases, 81 drugs, 111 interactions, 16 procedures, 11 monographs, 11 calculators, 9 prognostic models, 4 cases, 16 simulation scenarios |

The web application is bilingual (English and Persian) throughout, including
every string added in this work, and both locales were written at the same time
as the English — not translated afterwards.

---

## 2. Sections delivered

### 1 — Clinical knowledge base (existing, extended)
16 diseases with mechanism, presentation, investigation, management and
complication fields. Extended in this work by disease-slug validation in the
graph, the case library and the simulation lab, which means a disease that does
not exist cannot be referenced by a new module without a test failing.

### 2 — Evidence registry
18 documents, each with a DOI (18/18) and most with a PMID (15/18). The registry
enforces its own rule: **every edge in the graph that claims support must cite a
document that exists in the registry**, and the tests check it. Gaps are first-class
objects (`GET /graph/gaps`, currently 4) rather than absences a reader has to
notice.

### 3 — Knowledge graph
208 nodes across 16 kinds, 360 edges across 4 evidence tiers (established 324,
supported 28, emerging 6, hypothesis 2) and 3 certainty kinds (mechanistic 198,
causal 120, associational 42). The tier and certainty are separate axes, because
a mechanistic claim at tier *established* is a different object from a causal
claim at tier *established*, and collapsing them would lose that.

### 4 — Guideline comparison
8 comparisons across documents: 2 concordant, 4 `not_extracted`, 2
`not_applicable`. **Half the comparisons have no extracted recommendation, and
the interface says so** rather than showing a blank where a recommendation should
be. That is the design: a comparison tool that only shows comparisons it could
make is a tool that hides its own coverage.

### 5 — Structured clinical reasoning
A trace interface with named stages — data quality, problem representation,
syndrome, differential, and onwards — each with its purpose stated. The pipeline
reports what it did at each stage and what it could not do; it does not produce a
diagnosis as a terminal output.

### 6 — Precision medicine
`GET /patients/{id}/precision` — the patient-level view over the knowledge base,
plus `GET /precision/...` for guideline-to-patient matching. Longitudinal
observations (`GET/POST/DELETE /patients/{id}/observations`) are stored with
explicit absence: a value that was never measured is `missing`, not zero.

### 7 — Validation centre
10 internal consistency checks, 10 pass. The headline is precise about what that
means: *"These check the artefact, not the medicine: they say the data is
well-formed and honestly labelled, not that it is clinically correct."* The
refusals are reported beside the measurements, because a validation page that
only lists what passed is marketing.

### 8 — Prognostic models
9 models registered, each with its derivation cohort, its validation level, and
its stated limits. Validation levels are a separate axis from model quality:
a model can be excellent in its derivation cohort and unvalidated outside it, and
the registry shows both facts.

### 9 — Interoperability
`GET /interop/capability` states plainly: `is_fhir_server: false`,
`is_fhir_conformant: false`. What it *does* emit is resource-shaped JSON for
Condition and Procedure, so a receiving system does not have to parse a bespoke
format. The terminology crosswalk holds only verified entries — one, SNOMED
49436004 for atrial fibrillation — and the unmapped count is declared rather than
filled with guesses. Licensed vocabularies cannot be bundled; pretending
otherwise would be a licensing violation and a data-integrity one.

### 10 — Eight-part knowledge-assistant answer format
`answer`, `definition`, `mechanism`, `clinical_relevance`, `evidence`,
`uncertainty`, `safety`, `next_steps` — format id `8-part-v1`. On a live query,
5 parts were filled, 1 was partial, and 1 was `unavailable` with a bilingual
reason. **A part that cannot be answered is present and empty with an explanation,
not absent.** The distinction matters: absence from the structured field is
indistinguishable from absence of the concern.

### 11 — Pharmacology comparison
Atomic contraindication comparison (see §3). 52 drug classes; the class-members
view is derived, not hand-maintained, and the comparison normalises wording so
that "Poor adherence unable to monitor INR" is not reported as a difference from
itself.

### 12 — Simulation lab
16 scenarios with withholdable intervention classes. Withholding SGLT2 inhibition
in the HFrEF scenario removes it from the displayed set (withheld: 1) and fills
`no_outcome_prediction`. **The lab simulates reasoning, not physiology** — there
is no ejection fraction that moves when a switch flips, and a test asserts that
no outcome-prediction phrasing appears anywhere in the response.

### 13 — Case library
4 synthetic teaching cases with a reasoning path, each step carrying its own
pitfall. Provenance and review status are enforced by the loader: a case marked
`expert_reviewed` without a reviewer name and review date raises
`CaseIntegrityError` at import. Headline: *"4 cases, all synthetic, 0 reviewed.
No case in this library has been reviewed by a clinician."*

### 14 — Governance
14 statements, each declaring its own kind: **4 structural** (verifiable in the
repository), **3 procedural** (an obligation on the operator), **4
not_established** (the DPIA, MDR classification, CE mark and FDA status — none of
which exists). The summary says to read the third group first, because it is the
group a reader skips. No approval is claimed, and a test fails on four likely
positive-approval phrasings plus three future-tense ones, since "will be
certified" functions as a present-tense claim.

### 15 — Research centre
PICO structuring from keyword markers, design guidance, reporting checklists.
Every response carries `synthesis_performed: false`. No pooled effect, no I², no
confidence interval, no risk-of-bias judgement — the platform holds
guideline-level evidence, not trial-level data, and a constructed statistic is
indistinguishable from a computed one on screen.

---

## 3. Three decisions worth defending

### Contraindication comparison normalises wording

The first version of `/pharmacology/compare` reported warfarin and apixaban as
contradicting each other on *"Poor adherence unable to monitor INR"* — which both
entries say, in nearly the same words. Every pair over-reported differences, and
the feature was useless in the direction that matters (it inflated
contraindications that were not there). The fix is a `_comparison_key` that
normalises case, punctuation, whitespace and a small noise-word list, with **no
stemming and no negation merging** — merging "not recommended in pregnancy" with
"recommended in pregnancy" would be a worse failure than the one being fixed.
Result: warfarin vs apixaban now reports 2 contraindications unique to each and 3
shared, which is clinically correct.

### Governance statements carry a kind, and one was reclassified

A test asks whether every `structural` claim describes something checkable in the
repository. The intended-use statement failed: a declaration of purpose is not a
property of the software. It is now `procedural`, because the operator decides
what the tool is used for, and that is exactly where the obligation falls.
Without the test, the misclassification would have shipped and the page would
have been quietly wrong in its most load-bearing claim.

### Licensed vocabularies are not guessed

The crosswalk holds one verified entry and declares the rest unmapped. Every
candidate second entry would have been recalled rather than checked, and a
recalled SNOMED code is a wrong SNOMED code with a right one's confidence.
`unmapped` is a smaller number than a reader might want and a true one.

---

## 4. What this does not claim

This list is the important half of the report.

- **No regulatory status.** No CE mark, no FDA clearance, no MDR classification,
  no DPIA. `GET /governance/report` states this in a field named
  `no_approval_claim`, and the tests fail on positive-approval language.
- **No patient data.** No real patient records are present. Cases are synthetic
  and say so on every one. The patient store is a local JSON file with no sync
  and no third-party storage.
- **No clinical validation.** 342 tests check the artefact: that the data is
  well-formed, honestly labelled, and that the interfaces refuse to overstate.
  None of them checks whether a recommendation is medically correct. That would
  require clinician review, which has not happened — the graph's
  `review_status` reads `seeded — awaiting clinical sign-off`.
- **No effect sizes.** Guideline recommendations are listed, not quantified. The
  gaps endpoint names the 4 places where a primary trial is needed before an
  effect size can be quoted.
- **Not a FHIR server.** It emits resource-shaped JSON for two resource types.
- **No literature search or synthesis.** The research centre structures
  questions; it does not retrieve, pool, or grade.
- **No outcome prediction.** The simulation lab and the prognostic registry
  present published model inputs, not individualised predictions.

---

## 5. How it was verified

| Check | Result |
|---|---|
| `pytest` (API) | 342 passed, 0 failed |
| `ruff check` (new modules) | clean |
| `npm run typecheck` | clean |
| `next build` | 35 routes, compiled successfully |
| Live probe, every route | 200 |
| Graph integrity tests | every cited document id exists in the registry |
| Governance / simulation / research tripwires | no approval claim, no outcome prediction, no computed statistic |

The three tripwire categories are the ones that will keep holding as the code
changes, because they fail on a *pattern* rather than on a specific string.

---

## 6. Honest limitations of the work itself

1. **The content is thin, and the platform says so.** 16 diseases is not a
   reference library; it is a demonstration that the structure can hold one.
   Every module that depends on breadth reports its coverage rather than implying
   it.
2. **Persian strings were written by the same process as the English**, and have
   not been read by a native clinical translator. The structure is bilingual; the
   prose quality is not verified.
3. **The design-guidance heuristic in the research centre is shallow** and
   labelled as such in its own output.
4. **The case library is 4 cases, all synthetic, none reviewed** — useful as a
   teaching format, not as a teaching resource.
5. **Both Vercel projects were ~20 commits behind and have now been redeployed** at
   `1429f05`. The web project (`dpl_EMwWw5qiQPiA3tUEi5arUwJZsYk3`) and the API
   project (`dpl_iBrpiXCrtaUPKaAD5tpi1KXMDwwT`) are both READY and promoted. A stale
   CDN edge served one 404 for a few minutes after promotion and cleared on its own;
   anyone verifying should append a query string to bypass the cache.

---

## 7. Recommendation

The platform's value is not the content volume; it is that the interfaces refuse
to overstate. The three refusals — no approval, no outcome prediction, no
synthesis — are enforced by tests and would fail a build if removed. That is the
thing worth preserving as content grows.

The next honest step is not more diseases. It is **one clinician reviewing one
disease end-to-end**, after which the graph can move its `review_status` off
`awaiting clinical sign-off` for the first time, and the validation centre can
report a reviewer beside its checks. Until then, this is a well-built shell
around content that has not been clinically reviewed — which is exactly what its
own governance page says.

---

## 22. The atlas pass: structure plates, and shapes that read as anatomy

The 3D model had nineteen structures and no explanation of any of them, and three
of its primitives were the wrong kind of object: a vessel was a closed tube, a
valve was a flat disc, an atrium was a smooth dome. Structure count is not
anatomical fidelity, and the count was all the previous pass had checked.

**Geometry.** Vessels are walls now — open-ended tubes with a two-sided intimal
surface, so looking down one shows the far inner surface through its own lumen.
That single change is what makes a tube read as a vessel rather than a sausage.
Valves became parametric leaflets: scalloped free margins gathering at
commissures, a belly that bulges toward the ventricle, and — the distinction the
old shared primitive erased — semilunar cusps that scoop into a sinus, with
chordae on the AV valves and none on the semilunar ones. Atria got their two
textures: a smooth venous body, a lobulated pectinate appendage, the crista
terminalis, the oval fossa with its limbus.

**Plates.** `lib/atlas-detail.ts` gives each of the nineteen structures a full
spread — both names, a summary, parts, continuity, a dimension table, three
numbered sections, clinical points, and a mandatory statement of what the plate
cannot show. `components/AtlasPanel.tsx` renders it; `/anatomy` lets a reader
browse plates and focuses the 3D scene from them, or open a plate by selecting
in the scene. Both directions work without the other.

**One structural correction worth recording.** The structure list lived inside
`HeartModel.tsx`, so importing it to build a text view pulled three.js into the
page's initial bundle — 309 kB, and the text atlas was unusable without WebGL.
Moving the list to `lib/structures.ts` brought the page back to 153 kB. The
lesson is the one this project keeps relearning: data next to a renderer becomes
a renderer dependency.

**Tests 44 → 48.** Every rendered structure must have a plate; every plate must
be complete in both languages with a real limitation; no two plates may share a
summary or a section body; every continuation must name a real structure. The
completeness test found four Persian section headings that were accurate but
terse, and one genuine gap — the SA node's continuity list — and both were fixed
rather than relaxed.

Deployed: `5798cb2` → `dpl_Hqqe6dRVHvmQTd7hPwMmEDbrdfh6`, promoted, verified on
`cardioai-omega.vercel.app/anatomy`.

---

## 23. MedGemma 2 as a provider, and the difference between configuration and evidence

The provider layer already spoke OpenAI's `/chat/completions` shape, so adding
MedGemma could have been four settings. It became `apps/api/app/ai/medgemma.py`
for four reasons, all of them failure modes rather than preferences.

**The silent-degradation bug.** The generic path sends
`response_format: {"type":"json_object"}` whenever a caller wants structured
output. That field is an OpenAI extension, not part of the schema every
OpenAI-*compatible* server implements. A vLLM deployment of MedGemma that rejects
it would fail every JSON call, the brain would fall back to the deterministic
engine, and the deployment would keep working normally while never once using the
model the operator configured. Nothing in the output would reveal it. There is
now a retry that drops the field, and a test that fails if the retry is removed.
It was verified end-to-end against a stand-in server that rejects
`response_format`: `engine` came back `"llm"`, which is the whole point.

**Sampling from the card, not from habit.** Temperature 1.0, top_p 0.95, top_k
64. `top_k` has no field in the OpenAI schema, so it travels in `extra_body` and
is ignored by servers that do not understand it.

**The card's prohibitions as code.** MedGemma is "not intended to be used without
appropriate validation, adaptation, or making meaningful modification", and its
outputs "are not intended to directly inform clinical diagnosis, patient
management decisions, treatment recommendations, clinical calculations or any
other direct clinical practice applications". That is stricter than this
project's generic provider rule, and it is encoded as constants that tests
assert — because a caveat written only in a comment does not survive an edit.

**Vision stays off.** MedGemma 2 accepts images, volumes, video and (in the 4B)
audio. This deployment sends none of them: there is no consent, retention or
de-identification path for patient images in this system. The status payload says
so explicitly rather than reporting `vision_enabled: false` and leaving the
reader to guess why. A capability is not a licence.

Two new endpoints keep a distinction that matters operationally:
`GET /ai/providers` reports what is configured, and `POST /ai/verify` sends one
cheap request and reports what answered. The verify response returns 200 even on
failure, because an unreachable provider is a finding, not an API error, and it
carries the sentence "a successful check means a server answered; it does not
establish the weights, the version, or the correctness of any answer". A green
tick that a trainee reads as "checked" would be worse than no tick.

The `/brain` page gained a provider panel ordered by what a reader should learn
first: the permitted use, then whether anything is running, then what the model
does when it is, then each named limitation, then the connection test.

Tests: API 342 → 367, web 48 unchanged.
