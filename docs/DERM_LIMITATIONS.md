# Dermatology Intelligence — Remaining Limitations

**Version:** 2026-12

Every item below is a real gap in the system as shipped, stated so that no reader
discovers one and concludes the documentation was misleading. Ordered by how
likely it is to affect a clinical decision.

---

## 1. Interaction data does not cover dermatology

`interactions.json` holds **111 curated pairs**. Of those, **zero** involve a
dermatology-specific drug on both sides, and **zero** involve an herbal agent.

**Consequence:** any dermatology-only medication list returns
`insufficient_evidence` with `can_claim_safety: false`. The safety layer
propagates this as a `blocked` verdict.

**Why not fixed by filling in pairs:** a pair entered without a sourced mechanism
and management note would look identical to a curated one. The dataset's value is
that every row was reviewed. Fabricating coverage would destroy that property
while making the interface look reassuring — the specific failure this project
set out to avoid.

**Workaround in place:** the check says so. `pairs_unanswerable` names the pairs
it could not answer, and the UI shows `coverage_ratio`.

---

## 2. ICD-11 is absent

`diseases.json` has no `icd11` field. WHO ICD requires a licence that is not held.

**Consequence:** every profile shows ICD-10 only. The 12-tab profile does not
claim ICD-11 coverage anywhere.

---

## 3. Four lab tests, none with published performance

`dermatology-labs.json` holds KOH microscopy, patch test, skin biopsy and serum
tryptase. All four carry `performance: null`.

**Consequence:** the system cannot tell a clinician how good a test is. It can
tell them what the test is for, how to collect it, what a result means in
context, and — the field that matters most — what a negative result does **not**
exclude.

**Why:** no sensitivity/specificity figure was retrieved from a citable source.
Adding one from memory would be the single easiest way to make this system
dangerous.

---

## 4. 17% schema completeness

Every authored profile fills 17 of 52 schema fields (dyshidrotic: 12). Declared
gaps run 35–37 per condition.

**Consequence:** the Histology, Images, Diagnosis and Research tabs are largely
empty, and the UI disables them with a reason. Eight conditions have profiles;
the wider catalogue has 8 more entries with no deep dive.

**This is visible by design.** `completeness` is on every catalogue row, and the
gap list is rendered under each profile.

---

## 5. Six images across four conditions

`dermatology-images.json` holds six licence-labelled images.

**Consequence:** the Images tab is empty for four of eight conditions. Image
comparison and the morphology gallery cannot be demonstrated at scale.

**Why:** ISIC Archive is `blocked_egress`, DermNet terms forbid automated
retrieval, and the remaining sources require licence. Each image present has an
explicit licence and attribution.

---

## 6. Literature retrieval cannot run in this environment

Python has no outbound network. The research engine returns
`kind: "source_unreachable"`.

**Consequence:** in the build and CI environment, the research page and all eight
domains return the connectivity statement rather than papers. The parsing,
filtering and design-mapping paths are tested against recorded payloads through
`httpx.MockTransport`, so they are exercised — but no live search happens here.

**In production** with egress, the same code calls Europe PMC directly. That path
has not been exercised end-to-end from this environment.

---

## 7. No generative layer

There is no model producing clinical text in the dermatology path. `medgemma`
has `vision_enabled: False` and the image route does not call it.

**Consequence:** free-text history is parsed by keyword matching, not language
understanding. A note written in a way the keyword map does not anticipate will
be scored with fewer features than it actually contains — which is what CDX-06
was, and the synonym map only covers what has been seen so far.

**This is a deliberate trade**: a keyword parse that fails is a low score, while
a generative parse that fails is a confident misreading.

---

## 8. The benchmark is not validation

153 constructed cases measure rule behaviour. They do not measure diagnostic
accuracy, and this system has never been evaluated against patient outcomes.

**Consequence:** no accuracy figure may be quoted from this codebase. The
harness's own response says so in `what_this_does_not_measure_en/_fa`.

---

## 9. The solver knows eight conditions (partly addressed)

`case_solver.VERTICAL` is eight slugs. A case describing something outside them
still returns the closest of the eight.

**Addressed:** the solver now returns `fits_knowledge_base` with one of three
assessments — `plausible_fit`, `poor_fit`, or `no_candidates` — based on the
score and on how many distinct feature channels actually fired. A presentation
outside the knowledge base is flagged as `poor_fit` and the UI renders the
warning **above** the differential, because a weak ranking that is read after the
list looks identical to a confident one.

**Still a limitation:** the threshold is a heuristic (score ≥ 3 and at least two
distinct features), not a calibrated cut-off. It was not derived from outcomes.
The engine still cannot propose a condition outside its eight; it can only say
that this case does not fit them.

---

## 10. Iranian sources are unreachable

Four Iranian regulators returned HTTP 500 or were blocked. `iran-brands.json` is
empty by design.

**Consequence:** country availability in drug dossiers is not live for Iran. The
bundled `iran-brands-atc.json` (676 K) supplies what is available, but regulatory
status is not current.

---

## 11. Laplacian sharpness is a crude heuristic

A flat synthetic 1200×1000 image scored 50.8 and passed the "usable" check.

**Consequence:** image quality gating catches gross problems (too small, too
dark, extreme cast) and misses subtle blur. The response labels the method as
heuristic; the UI repeats it.

---

## 12. Compounding covers five formulas

Three vehicles, five formulas, four compatibility rules over ten ingredient
properties.

**Consequence:** most real-world compounding requests will return `not_assessed`
from the compatibility check, because the ingredient is outside the property
table. That is the correct answer given the data and is rendered as
`not_assessed`, not `no_rule_triggered`.

Triple-cream is `refused` and curcumin-nanogel is `experimental`; neither
discloses preparation instructions.

---

## 13. Compounding compatibility is property-based, not stability-tested

The four rules check pH incompatibility, oxidiser/reducer pairs and vehicle
miscibility from declared properties. No physical stability testing was done.

**Consequence:** `established` means "no rule triggered and the source documents
it", not "we tested it". The BUD basis field distinguishes `measured` from
`convention` from `unverified` — and the coal-tar formula's BUD is `None` with
basis `unverified`.

---

## 14. No clinician review of the authored content

The seeds were authored and sourced, but **no dermatologist has signed off** on
the clinical content. Every output carries `human_approval_required`.

---

## 15. The fit threshold is uncalibrated (restated)

The `fits_knowledge_base` assessment added for item 9 closes the "no output says
this does not fit" gap, but its cut-off — score ≥ 3 with at least two distinct
feature channels — was chosen by inspection, not fitted to outcomes. A case that
scores 4 on two loosely-related features will be reported as a plausible fit even
if a dermatologist would not call it one.

It is an improvement over silence and it is not a validated classifier. The
ranking should still be read as a comparison among eight conditions.
