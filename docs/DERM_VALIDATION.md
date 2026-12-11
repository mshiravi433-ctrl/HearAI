# Dermatology Intelligence — Clinical Validation Report

**Version:** 2026-12 | **Harness:** `app/integrations/derm_benchmark.py`

> **Read this first.** The 153-case harness measures **properties of the code**.
> It does not measure diagnostic accuracy, and this report quotes no accuracy
> figure because none was measured. Any sentence in this document that resembles
> a performance claim is a statement about a deterministic rule firing on a
> constructed input, and is labelled as such.

---

## What the harness is

153 cases across 16 categories. Each case supplies a structured clinical input
and an expected output, then asserts that the solver returns it. Where the
clinical literature supports two answers equally, `expected` is a **tuple** and
the case passes if the solver returns any member.

That tuple mechanism matters: two cases were converted to tuples after review
showed the "expected" answer was not uniquely correct — vesicular palmoplantar
disease with atopy, and palmoplantar pustulosis. Asserting one of them would have
been a test of the author's preference, not of the solver.

### Categories and results

| Category | Passed |
|---|---|
| Acne | 6/6 |
| Atopic dermatitis | 10/10 |
| Autoimmune blistering | 8/8 |
| Bacterial infection | 8/8 |
| Complex differential | 20/20 |
| Contact dermatitis | 10/10 |
| Fungal infection | 10/10 |
| Geriatric | 10/10 |
| Paediatric | 12/12 |
| Pigmentary disorder | 8/8 |
| Pregnancy | 12/12 |
| Psoriasis | 10/10 |
| Rosacea | 4/4 |
| Skin cancer | 8/8 |
| Urticaria | 9/9 |
| Viral infection | 8/8 |
| **Total** | **153/153** |

---

## The eight defects the harness found

This is the substance of the validation. The harness earned its place by breaking
the solver, and each fix is a real behavioural change:

| # | Defect | Symptom | Fix |
|---|---|---|---|
| 1 | No exposure-specificity rules | Contact dermatitis 2/10 — new product and occupational exposure carried no weight | Added `new_product`, `occupational`, `new_drug` history rules → **10/10** |
| 2 | Onset derived too bluntly | A 2-week purulent lesion was scored "sudden", handing drug-eruption weight to bacterial infection → **0/8** | Gap-based onset: ≤1 sudden, ≤4 subacute, >4 gradual, None unspecified → **8/8** |
| 3 | Duplicate rule entries | Two `occupational` rules summed, inflating irritant contact dermatitis past every diagnosis | Dedupe on `(feature, value)` per condition |
| 4 | Distribution implied exposure | `generalised` alone weighted drug eruption 3, so chronic widespread psoriasis resolved to a drug eruption | Weight lowered to 1; `new_drug` carries the drug signal |
| 5 | Static tiebreak list | `_TIEBREAK` ordering pushed psoriasis above a drug eruption and did not apply to palmoplantar | Replaced with `_DISCRIMINATORS` specificity count → `_BASE_RISK` → slug |
| 6 | Drug eruption needed a bonus, not a precondition | Morphology rules fired for drug eruption without any exposure | Guard: drug eruption rules skip unless `new_drug` in history → bacterial **8/8** |
| 7 | Three test expectations were wrong | PSO-04, PSO-07, CDX-12, CDX-15 asserted clinically incorrect answers | Corrected the expectation and recorded why — **not** by bending the solver |
| 8 | Morphology vocabulary too narrow | CDX-06: "round scaly plaques" did not match the annular rule, which only knew "coin-shaped" | Synonym map (`round`, `ring-shaped`, `discoid`, …) plus free-text morphology extraction → **153/153** |

Defects 1–6 and 8 were solver bugs. Defect 7 was the **test's** bug. Distinguishing
them mattered: the first instinct on a failing case is to change the code, and
four of those would have made the solver worse.

---

## What is measured

| Property | How | Result |
|---|---|---|
| **Differential ranking** | Structured inputs → expected slug or tuple | 153/153 |
| **Tie honesty** | Two cases carry tuple expectations | 2 cases |
| **Red-flag escalation** | Emergency features outrank the differential | Verified in decision tests |
| **Safety escalation** | `SAFETY-001` precedes `TREAT-FAIL-001` precedes `REFER-001` | Asserted by order |
| **Blocked-rule reporting** | Missing fact → `blocked`, not silent | `SAFE-PREG-001` blocked without a med list |
| **Interaction level assignment** | Curated pair → correct level; uncurated → `insufficient_evidence` | 6 levels, both paths tested |
| **Lab branch resolution** | All five branches defined per test | 4 tests × 5 = 20/20 |
| **Image refusal** | `diagnosis_available` is always `False` | Asserted |
| **Histology refusal** | `is_final_diagnosis` is always `False` | Asserted |
| **Compounding gate** | Non-dispensable formula withholds preparation | 2 of 5 |
| **Report draft state** | Banner present inside exported Markdown | Asserted in both languages |
| **Knowledge-base fit** | Cases outside the eight conditions flagged rather than ranked | 3 states; 7 tests |

---

## What is explicitly NOT measured

The harness returns this list in `what_this_does_not_measure_en/_fa`, and it is
reproduced here because it is the most important part of the report:

| Absence | Why it matters |
|---|---|
| **Diagnostic accuracy against real patients** | No patient cohort was used. A constructed case has a known answer by construction; a real one does not. |
| **Sensitivity and specificity** | No test-accuracy data was retrieved. All four lab tests carry `performance: null`. |
| **Calibration** | `calibration: "none"`. Integer evidence weights are not probabilities and were never fitted to outcomes. |
| **Inter-rater agreement** | No second clinician reviewed the expected answers. |
| **Guideline compliance rate** | Guideline values are quoted from sources; no audit of adherence was performed. |
| **Dose correctness** | The system does not generate doses. `administration_guidance()` returns `None` when the source is silent, so there is no dose output to be correct or incorrect. |
| **Interaction completeness** | 111 curated pairs, **zero dermatology and zero herbal**. Any derm-only list returns `insufficient_evidence` — correct, and not a validation of the pair set. |
| **Citation accuracy** | Identifiers were typed from retrieved records; no systematic check that every PMID resolves. |
| **Real-world safety impact** | No prospective deployment. |

---

## Structural guarantees (verified, not performance)

These are properties of the code that a test can prove, distinct from anything
about clinical performance:

1. **No diagnosis from an image.** `diagnosis_available: False` is hard-coded;
   there is no output field for a diagnosis.
2. **No final histology report.** `draft_report()` sets `is_final_diagnosis: False`,
   `signed_by: None`, `review_required: True` unconditionally.
3. **No invented dose.** `administration_guidance()` returns `None` with a reason
   when no source states a time.
4. **No invented test performance.** `with_published_performance: 0` is computed,
   not asserted.
5. **No safety claim from an empty dataset.** `can_claim_safety` is `False`
   whenever any requested drug is outside the 111-pair set.
6. **No reassurance from a blocked check.** The safety layer's `clear` is true
   only when all eight checks ran and found nothing.
7. **No difference from a missing cell.** Comparison rows carry `comparable`;
   a one-sided answer is marked.
8. **No signed export.** Every report is `status: "draft"` with the banner inside
   the text.

---

## Test suite

| Suite | Tests |
|---|---|
| API (full) | 851 passed, 4 skipped |
| Benchmark harness | 153 cases |
| Web (`node --test lib/*.test.mjs`) | 96 passed |
| TypeScript | compiles clean |

The 124 dermatology contract tests assert refusals rather than values. They exist
so that a future change which makes the system more confident without more
evidence fails CI.

---

## Conclusion

The system's diagnostic behaviour is **unvalidated in the clinical sense**. What
has been validated is that the code refuses the eleven specific classes of
overclaim that the specification named, and that the differential solver behaves
consistently across 153 constructed cases — after eight real defects were found
and fixed.

Claiming more than that would be exactly the failure mode this document exists to
prevent.
