# Dermatology Intelligence — AI Provider Architecture

**Version:** 2026-12

This document separates two things the phrase "AI architecture" usually conflates:
**deterministic engines** (rules over curated data) and **generative models**
(text and image). Almost everything in the dermatology layer is the first kind,
on purpose.

---

## The split

| Layer | Mechanism | Can it be wrong in a way that is novel? |
|---|---|---|
| Case solving | Integer evidence weights over curated rules | No — every weight is inspectable |
| Decision engine | Named rules with triggers and reasons | No |
| Safety layer | Eight checks, three verdicts | No |
| Interaction check | Lookup in 111 curated pairs | No |
| Lab interpretation | Branch table + context weakeners | No |
| Treatment classification | Keyword + escalation detection | No |
| Literature retrieval | HTTP to Europe PMC | No — it returns what the index holds |
| Image quality | Laplacian variance, brightness, contrast | Heuristic, labelled as such |
| **Generation** | **None currently** | — |

There is no model in the dermatology path producing clinical text. The
`medgemma` integration exists in the wider application, but its
`status_block()` in `app/ai/medgemma.py` sets `vision_enabled: False`, and the
dermatology image route does not call it.

---

## Why no generative layer in the clinical path

Three specific risks, each of which the current architecture makes unreachable:

1. **Fabricated citations.** A model asked to justify a claim will produce a
   plausible PMID. Every claim here is a JSON row whose `pmid` was typed by a
   human from a retrieved record. `verified: true` marks the ones checked against
   the source.

2. **Unflagged certainty.** A model asked for a differential returns prose that
   sounds equally confident about the first and fifth possibility. The solver
   returns integer scores and `calibration: "none"`, and the UI renders a ranked
   list without a confidence percentage because there is no calibrated number to
   render.

3. **Dose drift.** The one place a generated dose is most dangerous is paediatrics,
   where the model has seen countless adult regimens. `drug_intel.administration_guidance()`
   returns `None` rather than a time, and the safety layer refuses a paediatric
   dose without a weight — a model cannot bypass either, because neither is in
   the generation path.

---

## Where a model could be added, and what would have to be true

Recorded so the decision is revisable and not merely deferred:

| Use case | Precondition |
|---|---|
| Free-text history parsing into the solver's field vocabulary | Output must be shown to the clinician for correction before scoring; a mis-parse must never alter a recommendation silently |
| Plain-language rewriting of a dossier | Every rewritten sentence must keep its citation; a rewrite that drops provenance is rejected |
| Image triage | Only after an external validation set, and only as a quality/urgency signal — **never** as a diagnosis |
| Literature summarisation | Must cite the abstract verbatim and mark the summary as generated |

None of these is enabled. Each would need the **"if the model fails, what does
the clinician see?"** question answered, and the current answer for all four would
be "an unmarked synthesis", which is not acceptable.

---

## Human approval

`human_approval_required: true` on every safety result. `review_required: true`
on every histology draft. `signed_by: null` on every report export. The
`Disclaimer` component is rendered on every dermatology page.

These are not decoration: the report exporter puts the unsigned-draft banner
*inside* the Markdown body, in both languages, so a copy-paste carries it.

---

## Cost

Generation cost is **zero**, because no generation runs. The only external calls
are the six `api_reachable` sources, all of which are free-tier and rate-limited.
Per-request cost is compute time on file-backed data:

| Operation | Observed |
|---|---|
| Full pytest suite (845 tests) | ~58 s |
| Benchmark (153 cases) | ~0.3 s |
| Profile assembly | < 10 ms |
| Safety validation (8 checks) | < 5 ms |

No token spend, no per-query inference bill. If a generative layer is added, the
`medgemma` path already carries consent and retention configuration that would
govern it.

---

## Uncertainty expression

The system expresses uncertainty by **withholding a claim**, not by hedging one:

| Instead of | The system does |
|---|---|
| "Sensitivity is approximately 85%" | `performance: null`, `with_published_performance: 0` |
| "Probably nummular eczema" | `score: 4`, `calibration: "none"` |
| "No interactions" | `insufficient_evidence`, `can_claim_safety: false` |
| "Apply twice daily" | `timing: null` with the reason |
| "Safe in pregnancy" | `blocked` until a sourced category exists |

A sentence that says "there is no sourced answer" is more useful than a sentence
that is wrong with confidence, and it is the only one this architecture can
produce.
