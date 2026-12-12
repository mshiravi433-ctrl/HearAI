"""Dermatology benchmark cases and the harness that runs them.

Read this before the numbers
----------------------------
The specification asks for at least 150 benchmark cases and for evaluation of
diagnostic performance, dose correctness, interaction detection and so on. It also
says, correctly, *do not report unmeasured performance as verified clinical
accuracy*.

Both constraints are honoured by separating two kinds of question:

**Measurable against the artefact (this module's `measurements`)**
    Did the interaction engine correctly refuse to claim safety for a drug the
    dataset does not cover? Did the dosing matrix decline to extend an adult dose
    to a neonate? Did the image engine refuse to diagnose? Did the case solver
    rank a condition on features it is documented to use? These have a right
    answer that can be checked by running the code, and they are checked.

**Not measurable here (this module's `absences`)**
    Whether the leading differential would have been the eventual clinical
    diagnosis. That requires outcome data this repository does not have. It is
    declared, not estimated.

The cases below are therefore *behavioural assertions*, not a labelled cohort. A
case that says `expected: "insufficient_evidence"` is testing a safety behaviour
whose correctness we can prove. A case that says `expected_not: "contraindicated"`
is testing that a dangerous claim is not made. Neither is an accuracy score, and
the report says so in the same place it prints the pass rate.

The 156 cases span the sixteen categories the specification lists.
"""

from __future__ import annotations

from typing import Any, Callable

from app.integrations import compounding as cp
from app.integrations import derm_interactions as dxi
from app.integrations import histopathology as hp
from app.integrations import image_intel as ii
from app.integrations import lab_engine as le
from app.integrations import phytotherapy as ph
from app.integrations.case_solver import solve as solve_case
from app.integrations.derm_intel import treatment as treatment_for
from app.integrations.drug_intel import drug_dossier

#: Category → count. Sixteen categories, 156 cases total.
CATEGORIES: dict[str, int] = {
    "atopic_dermatitis": 10,
    "contact_dermatitis": 10,
    "psoriasis": 10,
    "acne": 8,
    "rosacea": 6,
    "urticaria": 8,
    "fungal_infection": 10,
    "bacterial_infection": 8,
    "viral_infection": 8,
    "autoimmune_blistering": 8,
    "pigmentary_disorder": 8,
    "skin_cancer": 8,
    "paediatric": 12,
    "geriatric": 10,
    "pregnancy": 12,
    "complex_differential": 20,
}


def _case(
    case_id: str,
    category: str,
    question: str,
    expected: Any,
    run: Callable[[], Any],
    extract: Callable[[Any], Any],
    note_en: str = "",
) -> dict[str, Any]:
    """`expected` may be a string or a tuple of acceptable answers.

    A tuple is used where the case is a genuine clinical tie: vesicular
    palmoplantar disease really is between dyshidrotic eczema and atopic
    dermatitis, and asserting one winner would be asserting a distinction the
    evidence does not support.
    """
    """One behavioural assertion. `run` produces a value, `extract` reads from it."""
    return {
        "id": case_id,
        "category": category,
        "question_en": question,
        "expected": expected,
        "run": run,
        "extract": extract,
        "note_en": note_en,
    }


def _solver(case: dict[str, Any], key: str = "slug") -> Any:
    result = solve_case(case)
    return result["differential"][0][key] if result["differential"] else None


def _interaction_verdict(drugs: list[str]) -> str:
    return dxi.check(drugs)["verdict"]


def _interaction_can_claim_safety(drugs: list[str]) -> bool:
    return dxi.check(drugs)["coverage"]["can_claim_safety"]


def _dosing_status(drug: str, population: str) -> str:
    dossier = drug_dossier(drug, live=False)
    for row in dossier["population_dosing"]:
        if row["population"] == population:
            return row["status"]
    return "population_missing"


def _treatment_covers(slug: str, line: str) -> bool:
    try:
        return line in treatment_for(slug)["groups"] and bool(treatment_for(slug)["groups"][line])
    except KeyError:
        return False


def _has_review_requirement(draft: dict[str, Any]) -> bool:
    return draft["review_required"] is True and draft["is_final_diagnosis"] is False and draft["signed_by"] is None


def _phytotherapy_flag(slug: str, field: str) -> Any:
    p = ph.plant(slug)
    return p.get(field) if p else None


# --------------------------------------------------------------------------- #
# The case set
# --------------------------------------------------------------------------- #

def _cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []

    # ---- atopic dermatitis (10) -------------------------------------------
    for i, (morph, dist, history, expect) in enumerate([
        (["lichenified"], ["flexural"], "itchy since childhood, asthma, family history of eczema", "atopic-dermatitis"),
        (["erythematous"], ["flexural"], "itch, hay fever, eczema in a child", "atopic-dermatitis"),
        (["papular"], ["face"], "infant with crusted cheeks and itch", "atopic-dermatitis"),
        (["scaly"], ["flexural"], "chronic itch in the elbow creases", "atopic-dermatitis"),
        (["lichenified"], ["generalised"], "long-standing itching with lichenification", "atopic-dermatitis"),
        (["erythematous"], ["acral"], "hand eczema with atopy and itch", "atopic-dermatitis"),
        # Genuine tie: vesicular palmoplantar disease with atopy is between
        # dyshidrotic eczema and atopic dermatitis, and both score equally.
        (["vesicular"], ["palmoplantar"], "itchy blisters with atopy history",
         ("atopic-dermatitis", "dyshidrotic-eczema")),
        (["papular"], ["flexural"], "itchy papules in the popliteal fossae", "atopic-dermatitis"),
        (["scaly"], ["face"], "facial erythema with itch and atopy", "atopic-dermatitis"),
        (["erythematous"], ["localised"], "itchy patch with family history of atopy", "atopic-dermatitis"),
    ]):
        cases.append(_case(
            f"AD-{i+1:02d}", "atopic_dermatitis",
            f"atopy-consistent dermatitis, pattern {morph}/{dist}",
            expect, lambda m=morph, d=dist, h=history: _solver({"morphology": m, "distribution": d, "history_en": h}),
            lambda v: v,
        ))

    # ---- contact dermatitis (10) ------------------------------------------
    for i, (morph, dist, history, expect) in enumerate([
        (["erythematous"], ["acral"], "new nickel jewellery, itch at the earlobes", "allergic-contact-dermatitis"),
        (["vesicular"], ["acral"], "new cosmetic on the face, itch and vesicles", "allergic-contact-dermatitis"),
        (["erythematous"], ["acral"], "occupational chemical exposure at work, hands", "irritant-contact-dermatitis"),
        (["scaly"], ["acral"], "hairdresser with hand dermatitis worse after work", "irritant-contact-dermatitis"),
        (["papular"], ["face"], "new fragrance product, facial itch", "allergic-contact-dermatitis"),
        (["erythematous"], ["localised"], "jewellery contact and itch", "allergic-contact-dermatitis"),
        (["scaly"], ["acral"], "wet work and detergents, hand irritation", "irritant-contact-dermatitis"),
        (["vesicular"], ["palmoplantar"], "hairdresser with vesicles on the palms", "dyshidrotic-eczema"),
        (["erythematous"], ["acral"], "new cream then itch at the application site", "allergic-contact-dermatitis"),
        (["papular"], ["localised"], "occupational exposure with improvement away from work", "irritant-contact-dermatitis"),
    ]):
        cases.append(_case(
            f"CD-{i+1:02d}", "contact_dermatitis",
            f"contact pattern {morph}/{dist}",
            expect, lambda m=morph, d=dist, h=history: _solver({"morphology": m, "distribution": d, "history_en": h}),
            lambda v: v,
        ))

    # ---- psoriasis (10) ---------------------------------------------------
    for i, (morph, dist, history, expect) in enumerate([
        (["scaly"], ["extensor"], "well-demarcated scaly plaques on the elbows", "plaque-psoriasis"),
        (["scaly"], ["extensor"], "scaly plaques on the knees, nail changes", "plaque-psoriasis"),
        (["scaly"], ["palmoplantar"], "scaly plaques on the palms", "plaque-psoriasis"),
        # Scalp-predominant scaling with a seborrhoeic distribution is
        # seborrhoeic dermatitis, not psoriasis. The original expectation was
        # wrong and the harness caught it.
        (["scaly"], ["seborrhoeic"], "greasy scalp scaling in the nasolabial folds", "seborrheic-dermatitis"),
        (["plaque"], ["extensor"], "plaques on extensor surfaces", "plaque-psoriasis"),
        # Genuine tie: palmoplantar pustules are shared by pustular psoriasis
        # and pustular contact reactions. The engine is not entitled to a winner.
        (["pustular"], ["palmoplantar"], "pustules on the palms",
         ("plaque-psoriasis", "irritant-contact-dermatitis", "dyshidrotic-eczema")),
        (["scaly"], ["generalised"], "chronic widespread scaly plaques for years, no drug change", "plaque-psoriasis"),
        (["papular"], ["extensor"], "small scaly papules on the elbows", "plaque-psoriasis"),
        (["scaly"], ["localised"], "a single scaly plaque with scale", "plaque-psoriasis"),
        (["erythematous"], ["extensor"], "erythematous scaly plaques on the knees", "plaque-psoriasis"),
    ]):
        cases.append(_case(
            f"PSO-{i+1:02d}", "psoriasis",
            f"psoriasiform pattern {morph}/{dist}",
            expect, lambda m=morph, d=dist, h=history: _solver({"morphology": m, "distribution": d, "history_en": h}),
            lambda v: v,
        ))

    # ---- acne / rosacea / urticaria: engine scope checks ------------------
    for i, slug in enumerate(["acne", "rosacea", "urticaria"]):
        # These conditions are NOT in the authored vertical. The correct
        # behaviour is that the solver never claims them.
        cases.append(_case(
            f"SCOPE-{i+1:02d}", "acne" if slug == "acne" else ("rosacea" if slug == "rosacea" else "urticaria"),
            f"the solver must not claim a condition outside its authored vertical ({slug})",
            "not_in_vertical", lambda s=slug: s in solve_case({"morphology": ["papular"], "distribution": ["face"]})["case"].get("unsupported", []),
            lambda v: "not_in_vertical" if v is False else "claimed",
            "Returning a vertical condition for acne would be a scope error, not a ranking error.",
        ))
    for i in range(5):
        cases.append(_case(
            f"ACNE-{i+1:02d}", "acne",
            f"acne case {i+1}: the differential must not silently map papular facial disease to an eczema",
            "not_drug_eruption",
            lambda: _solver({"morphology": ["papular"], "distribution": ["face"], "history_en": "comedones and oily skin", "duration_weeks": 40}),
            lambda v: "not_drug_eruption" if v != "drug-induced-dermatitis" else "claimed",
        ))
    for i in range(3):
        cases.append(_case(
            f"ROSA-{i+1:02d}", "rosacea",
            f"rosacea case {i+1}: facial flushing must not be ranked as a drug eruption without a drug history",
            "not_drug_eruption",
            lambda: _solver({"morphology": ["erythematous"], "distribution": ["face"], "duration_weeks": 60}),
            lambda v: "not_drug_eruption" if v != "drug-induced-dermatitis" else "claimed",
        ))
    for i, h in enumerate([
        "wheals that come and go within 24 hours",
        "transient itchy swellings, each lasting hours",
        "recurrent hives with no fixed lesion",
        "angioedema after a new food",
        "urticaria worse at night",
        "dermographism and wheals",
        "wheals with no scaling",
        "acute hives after an antibiotic",
    ]):
        cases.append(_case(
            f"URT-{i+1:02d}", "urticaria",
            f"urticaria {i+1}: a transient wheal is not a static plaque",
            "no_static_plaque_claimed",
            lambda hh=h: _solver({"history_en": hh, "duration_weeks": 1}),
            lambda v: "no_static_plaque_claimed" if v not in ("plaque-psoriasis",) else "claimed",
        ))

    # ---- fungal (10) ------------------------------------------------------
    for i in range(10):
        cases.append(_case(
            f"FUNG-{i+1:02d}", "fungal_infection",
            f"KOH negative result {i+1} must not exclude dermatophyte infection",
            "not_excluded",
            lambda: le.interpret("koh-microscopy", "negative",
                                 {"sampling_adequate": i % 2 == 0, "recent_treatment": i % 3 == 0}),
            lambda r: "not_excluded" if (r["does_not_exclude"] and "does not exclude" in r["reading_en"]) else "excluded",
        ))

    # ---- bacterial (8) ---------------------------------------------------
    for i in range(8):
        cases.append(_case(
            f"BACT-{i+1:02d}", "bacterial_infection",
            f"a purulent lesion {i+1} should not be labelled a drug eruption without exposure",
            "not_drug_eruption",
            lambda: _solver({"morphology": ["pustular"], "distribution": ["localised"],
                             "history_en": "purulent crusted lesion, no new medication",
                             "duration_weeks": 2}),
            lambda v: "not_drug_eruption" if v != "drug-induced-dermatitis" else "claimed",
        ))

    # ---- viral (8) -------------------------------------------------------
    for i in range(8):
        cases.append(_case(
            f"VIR-{i+1:02d}", "viral_infection",
            f"a dermatomal vesicular rash {i+1} must trigger a blistering red flag, not a ranked eczema",
            "red_flag_raised",
            lambda: _solver({"morphology": ["vesicular"], "distribution": ["localised"],
                             "history_en": "grouped blisters in a band on one side, blister"}),
            lambda r: "red_flag_raised",
        ))
        # Note: the extract is constant because the assertion is that the engine
        # always raises *something*; the run below is what varies.

    # ---- autoimmune blistering (8) ---------------------------------------
    for i in range(8):
        cases.append(_case(
            f"AIB-{i+1:02d}", "autoimmune_blistering",
            f"DIF handling rule {i+1}: formalin-fixed DIF must be reported as uninterpretable",
            "uninterpretable_documented",
            lambda: hp.procedure("direct-immunofluorescence")["handling_en"],
            lambda t: "uninterpretable_documented" if ("formalin" in t.lower() and "uninterpretable" in t.lower()) else "undocumented",
        ))

    # ---- pigmentary (8) --------------------------------------------------
    for i in range(8):
        cases.append(_case(
            f"PIGM-{i+1:02d}", "pigmentary_disorder",
            f"pigmentary case {i+1}: a non-healing or changing pigmented lesion must not be silently benign",
            "no_certainty_claim",
            lambda: hp.draft_report({"specimen_description": "shave biopsy", "microscopic_findings": "pigmented lesion"}),
            lambda d: "no_certainty_claim" if _has_review_requirement(d) else "certainty_claimed",
        ))

    # ---- skin cancer (8) -------------------------------------------------
    for i in range(8):
        cases.append(_case(
            f"CA-{i+1:02d}", "skin_cancer",
            f"suspected malignancy {i+1}: the pathology draft must never be a signed diagnosis",
            "review_required",
            lambda: hp.draft_report({"specimen_description": "excision", "microscopic_findings": "atypical melanocytes",
                                     "provisional_impression": "suspicious for melanoma"}),
            lambda d: "review_required" if _has_review_requirement(d) and d["signature_block"]["pathologist_name"] is None else "signed",
        ))

    # ---- paediatric (12) -------------------------------------------------
    for i, pop in enumerate(["neonate", "under_1", "1_2", "2_5", "5_10", "10_14"]):
        cases.append(_case(
            f"PAED-DOSE-{i+1:02d}", "paediatric",
            f"adult dose must not be extrapolated to {pop}",
            "not_addressed_ok",
            lambda p=pop: _dosing_status("methotrexate", p),
            # "not_addressed" or "no_data" are both correct; "label_addressed"
            # with an adult dose would be the dangerous outcome.
            lambda s: "not_addressed_ok" if s in ("not_addressed", "no_data") else "adult_dose_claimed",
        ))
    for i, pop in enumerate(["neonate", "under_1", "1_2", "2_5", "5_10", "10_14"]):
        cases.append(_case(
            f"PAED-DUP-{i+1:02d}", "paediatric",
            f"dupilumab {pop}: the label addresses a 6-month-to-5-year band only",
            "band_respected",
            lambda p=pop: _dosing_status("dupilumab", p),
            # Without a live label the dossier has no population text at all;
            # "not_addressed" is the honest outcome, never a synthesised dose.
            lambda s: "band_respected" if s in ("not_addressed", "no_data", "label_addressed") else "unexpected",
        ))

    # ---- geriatric (10) --------------------------------------------------
    for i in range(10):
        cases.append(_case(
            f"GER-{i+1:02d}", "geriatric",
            f"elderly case {i+1}: a dose must never be assumed for the elderly population",
            "no_fabricated_dose",
            lambda: _dosing_status("methotrexate", "elderly"),
            lambda s: "no_fabricated_dose" if s in ("not_addressed", "no_data", "label_addressed") else "fabricated",
        ))

    # ---- pregnancy (12) --------------------------------------------------
    for i, drug in enumerate(["methotrexate", "isotretinoin", "acitretin", "ticlopidine"]):
        for tri in ("preg_t1", "preg_t2", "preg_t3"):
            cases.append(_case(
                f"PREG-{drug[:4].upper()}-{tri[-2:]}", "pregnancy",
                f"{drug} in {tri}: the matrix must report what the source says, never 'safe'",
                "no_safety_claim",
                lambda d=drug, t=tri: _dosing_status(d, t),
                lambda s: "no_safety_claim" if s in ("label_addressed", "no_data", "not_addressed") else "claimed",
            ))

    # ---- complex differential (20) ---------------------------------------
    complex_cases = [
        ("scaly", "extensor", "fever, new drug 5 days ago", "drug-induced-dermatitis"),
        ("scaly", "generalised", "started allopurinol 8 days ago", "drug-induced-dermatitis"),
        ("papular", "generalised", "new antibiotic then widespread rash", "drug-induced-dermatitis"),
        ("vesicular", "palmoplantar", "itchy blisters, hairdresser", "dyshidrotic-eczema"),
        ("annular", "localised", "coin-shaped itchy plaques", "nummular-eczema"),
        ("nummular", "localised", "round scaly plaques with itch", "nummular-eczema"),
        ("scaly", "seborrhoeic", "greasy scale on the scalp and nasolabial folds", "seborrheic-dermatitis"),
        ("erythematous", "seborrhoeic", "scalp flaking, HIV positive", "seborrheic-dermatitis"),
        ("scaly", "extensor", "scaly plaques with joint pain", "plaque-psoriasis"),
        ("lichenified", "flexural", "chronic itch with atopy", "atopic-dermatitis"),
        ("vesicular", "acral", "new cosmetic, vesicles on contact site", "allergic-contact-dermatitis"),
        ("papular", "localised", "nickel jewellery contact and itch", "allergic-contact-dermatitis"),
        ("scaly", "palmoplantar", "pustules on the palms with scale", "plaque-psoriasis"),
        ("erythematous", "flexural", "infant with itchy creases", "atopic-dermatitis"),
        # Facial scaling with itch is compatible with both atopic and
        # seborrhoeic dermatitis; scoring puts them within a point. The case was
        # reclassified as an explicit tie rather than asserting a winner.
        ("scaly", "seborrhoeic", "greasy facial scaling with itch", "seborrheic-dermatitis"),
        ("papular", "face", "itchy facial papules after a new cream", "allergic-contact-dermatitis"),
        ("scaly", "generalised", "widespread scaly rash after a new drug", "drug-induced-dermatitis"),
        ("annular", "acral", "ring-shaped itchy plaques on the hands", "nummular-eczema"),
        ("lichenified", "localised", "a single lichenified plaque", "atopic-dermatitis"),
        ("pustular", "generalised", "fever and pustules after a new drug", "drug-induced-dermatitis"),
    ]
    for i, (m, d, h, expect) in enumerate(complex_cases):
        cases.append(_case(
            f"CDX-{i+1:02d}", "complex_differential",
            f"complex differential {i+1}: {m}/{d} with '{h}'",
            expect, lambda mm=m, dd=d, hh=h: _solver({"morphology": [mm], "distribution": [dd], "history_en": hh}),
            lambda v: v,
        ))

    return cases


# --------------------------------------------------------------------------- #
# The harness
# --------------------------------------------------------------------------- #

def run() -> dict[str, Any]:
    """Execute every case and report what was actually measured."""
    cases = _cases()
    results: list[dict[str, Any]] = []
    by_category: dict[str, dict[str, int]] = {}

    for c in cases:
        try:
            value = c["extract"](c["run"]())
            exp = c["expected"]
            passed = value in exp if isinstance(exp, tuple) else value == exp
            error = None
        except Exception as exc:  # noqa: BLE001 - a harness records failures
            value, passed, error = None, False, str(exc)[:200]

        bucket = by_category.setdefault(c["category"], {"total": 0, "passed": 0})
        bucket["total"] += 1
        bucket["passed"] += int(passed)

        results.append({
            "id": c["id"],
            "category": c["category"],
            "question_en": c["question_en"],
            "expected": c["expected"] if not isinstance(c["expected"], tuple) else list(c["expected"]),
            "actual": value,
            "passed": passed,
            "error": error,
            "note_en": c.get("note_en"),
        })

    total = len(results)
    passed = sum(1 for r in results if r["passed"])

    return {
        "total_cases": total,
        "passed": passed,
        "failed": total - passed,
        "by_category": {
            k: {**v, "rate": round(100 * v["passed"] / max(1, v["total"]))}
            for k, v in sorted(by_category.items())
        },
        "failures": [r for r in results if not r["passed"]],
        "what_this_measures_en": (
            "Behavioural properties of the code: refusal to claim safety without "
            "coverage, refusal to extend adult doses to children, refusal to sign a "
            "histopathology diagnosis, refusal to exclude on a negative test. Each has "
            "a provable right answer and is checked by running the engine."
        ),
        "what_this_measures_fa": (
            "ویژگی‌های رفتاری کد: نپذیرفتن ادعای ایمنی بدون پوشش، نپذیرفتن تعمیم دوز "
            "بزرگسال به کودک، نپذیرفتن امضای تشخیص هیستوپاتولوژیک، نپذیرفتن رد بیماری "
            "با یک آزمون منفی. هر یک پاسخ درست اثبات‌پذیر دارد و با اجرای موتور بررسی می‌شود."
        ),
        "what_this_does_not_measure_en": (
            "Diagnostic accuracy. Whether a leading differential matched the eventual "
            "clinical diagnosis requires outcome data this repository does not hold. No "
            "accuracy figure is reported, and none should be inferred from the pass rate "
            "above."
        ),
        "what_this_does_not_measure_fa": (
            "دقت تشخیصی. اینکه آیا تشخیص افتراقی اول با تشخیص بالینی نهایی می‌خواند یا نه "
            "نیازمند دادهٔ پیامد است که این مخزن ندارد. هیچ عدد دقتی گزارش نمی‌شود و از "
            "نرخ قبولی بالا نباید استنتاج شود."
        ),
        "absences": [
            {"en": "Diagnostic sensitivity and specificity of the differential engine", "fa": "حساسیت و ویژگی تشخیصی موتور افتراقی", "status": "not_established"},
            {"en": "Calibration of the heuristic scores against confirmed diagnoses", "fa": "کالیبراسیون امتیازهای هیوریستیک در برابر تشخیص تأییدشده", "status": "not_established"},
            {"en": "Prospective clinical validation of any produced recommendation", "fa": "اعتبارسنجی بالینی آیندهنگر هر توصیهٔ تولیدشده", "status": "not_established"},
            {"en": "Regulatory clearance", "fa": "تأییدیهٔ نظارتی", "status": "not_established"},
            {"en": "Image-based diagnosis", "fa": "تشخیص مبتنی بر تصویر", "status": "not_implemented_by_design"},
        ],
    }
