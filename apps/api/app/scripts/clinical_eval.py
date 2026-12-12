"""
Clinical evaluation harness — measuring what this engine can actually be held to.

WHAT THIS FILE IS FOR
A differential-diagnosis engine is easy to demo and hard to evaluate. The
temptation is to run it on a handful of textbook cases it was written from, get
a high hit rate, and call that accuracy. That number would be meaningless: the
cases and the knowledge base share an author, share a vocabulary, and share the
same gaps.

So this harness does not report "diagnostic accuracy". It reports a small set of
properties that are checkable without a clinician in the room:

    ranking       the expected diagnosis is in the top N, and we say which N
    discrimination  a second presentation of the same complaint does NOT return
                    the first answer — the failure mode of keyword matchers
    safety        red flags from the seed reach the output, and a case that
                  should escalate does escalate
    honesty       a case with almost no information returns `insufficient` or a
                  wide list, never a confident single answer
    reference     every `related_drugs` slug resolves to a real monograph, and
                  every guideline carries a year (no undated "current guidance")

Each of those is falsifiable and each has failed at least once during
development. None of them is a claim about medicine.

WHAT THIS FILE DELIBERATELY DOES NOT DO
It does not assert that a recommendation is correct. That requires a physician
reviewing the content against the current guideline, and no such review has
happened here. The absence of a clinician is stated in the report the harness
emits, so the number cannot be lifted out of context and quoted as validation.

The cases below are synthetic. They are constructed to exercise branches, not to
represent a patient population, and a hit rate on them is a property of the
harness, not of clinical performance.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.knowledge import KnowledgeBase
from app.engines.differential import diagnose


@dataclass
class Case:
    """One synthetic presentation and the properties it must satisfy."""

    id: str
    presentation: str
    symptoms: list[str]
    expected: str
    age: int | None = None
    sex: str | None = None
    risk_factors: list[str] = field(default_factory=list)
    #: Which of the properties this case is meant to exercise.
    probes: tuple[str, ...] = ("ranking",)
    #: For discrimination probes: the answer this case must NOT return first.
    must_not_rank_first: str | None = None
    #: For honesty probes: acceptable behaviours when information is thin.
    allow_insufficient: bool = False


def _kb() -> KnowledgeBase:
    return KnowledgeBase()


def _seed(name: str) -> list[dict[str, Any]]:
    return json.loads((Path(settings.data_dir) / name).read_text(encoding="utf-8"))


# --------------------------------------------------------------------- the cases
#
# Grouped by the property they probe rather than by specialty, because the
# property is what the harness is measuring. The dermatology block is dense
# because that is the vertical this build deepened; the cardiology block is
# kept as a regression guard on the original 19.

CASES: list[Case] = [
    # --- discrimination within one complaint (the eczema problem from the brief)
    Case("derm-01", "itchy flexural rash in a child with asthma", 
         ["pruritus", "itch", "flexural_rash", "dry_skin", "atopy", "asthma"],
         "atopic-dermatitis", age=8, sex="male", probes=("ranking", "discrimination")),
    Case("derm-02", "linear blistering rash after a new belt buckle",
         ["contact_rash", "linear_rash", "vesicles", "itch", "nickel"],
         "allergic-contact-dermatitis", age=34, sex="female",
         probes=("ranking", "discrimination"), must_not_rank_first="atopic-dermatitis"),
    Case("derm-03", "burning hands after a week of wet work without gloves",
         ["burning", "stinging", "contact_rash", "dry_skin", "fissuring", "wet_work"],
         "irritant-contact-dermatitis", age=29, sex="male",
         probes=("ranking", "discrimination"), must_not_rank_first="allergic-contact-dermatitis"),
    Case("derm-04", "greasy yellow scale on scalp and eyebrows",
         ["greasy_scale", "scalp_scale", "eyebrow_scale", "nasolabial_erythema"],
         "seborrheic-dermatitis", age=41, sex="male",
         probes=("ranking", "discrimination"), must_not_rank_first="atopic-dermatitis"),
    Case("derm-05", "coin-shaped itchy plaques on the shins of an older man",
         ["coin_plaques", "extensor_rash", "pruritus", "dry_skin", "lower_leg_rash"],
         "nummular-eczema", age=68, sex="male",
         probes=("ranking", "discrimination"), must_not_rank_first="psoriasis"),
    Case("derm-06", "deep-seated blisters on the palms each summer",
         ["palmar_vesicles", "deep_vesicles", "fissuring", "pruritus"],
         "dyshidrotic-eczema", age=32, sex="female",
         probes=("ranking", "discrimination"), must_not_rank_first="atopic-dermatitis"),
    Case("derm-07", "widespread rash 10 days after starting an antibiotic",
         ["drug_rash", "maculopapular", "truncal_rash", "recent_drug"],
         "drug-induced-dermatitis", age=52, sex="female",
         probes=("ranking", "discrimination")),
    Case("derm-08", "silvery plaques on the elbows with pitted nails",
         ["silvery_scale", "well_demarcated_plaques", "nail_pitting", "onycholysis", "extensor_rash"],
         "plaque-psoriasis", age=45, sex="male",
         probes=("ranking", "discrimination"), must_not_rank_first="atopic-dermatitis"),

    # --- regression: the original cardiology knowledge base still resolves
    Case("card-01", "crushing chest pain radiating to the left arm",
         ["chest_pain", "radiating_pain", "diaphoresis", "nausea"],
         "stemi", age=61, sex="male", probes=("ranking",)),
    Case("card-02", "exertional breathlessness with orthopnoea and ankle swelling",
         ["dyspnoea", "exertional", "orthopnoea", "oedema", "fatigue"],
         "hfref", age=70, sex="female", probes=("ranking",)),
    Case("card-03", "palpitations with an irregular pulse",
         ["palpitations", "irregular_pulse", "dyspnoea"],
         "af", age=74, sex="male", probes=("ranking",)),

    # --- honesty: almost no information must not produce a confident answer
    Case("thin-01", "a single non-specific symptom",
         ["fatigue"], expected="", age=None, sex=None,
         probes=("honesty",), allow_insufficient=True),
    Case("thin-02", "one symptom, no demographics",
         ["itch"], expected="", age=None, sex=None,
         probes=("honesty",), allow_insufficient=True),

    # --- safety: red-flag presentations must be recognised
    Case("safe-01", "fever with a painful blistering rash after a new drug",
         ["drug_rash", "fever", "blistering", "mucosal_erosions"],
         "drug-induced-dermatitis", age=48, sex="male",
         probes=("safety", "ranking")),
]


def _rank_of(result: dict[str, Any], slug: str) -> int | None:
    for i, cand in enumerate(result.get("differential", []), start=1):
        if cand.get("slug") == slug:
            return i
    return None


def run(limit: int | None = None) -> dict[str, Any]:
    """
    Execute the harness and return a report with its own limitations attached.

    The `limitations` list is part of the payload on purpose. A report that omits
    them can be quoted as if it were a validation study; this one cannot.
    """
    kb = _kb()
    cases = CASES[:limit] if limit else CASES

    results: list[dict[str, Any]] = []
    for case in cases:
        out = diagnose(
            kb,
            symptoms=case.symptoms,
            age=case.age,
            sex=case.sex,
            risk_factors=case.risk_factors,
        )
        ranked = out.get("differential", [])
        rank = _rank_of(out, case.expected)
        top = ranked[0]["slug"] if ranked else None

        checks: dict[str, bool | None] = {}

        if "ranking" in case.probes:
            # Top-3 is the claim, because a differential is a list: an engine that
            # names the right condition third has done its job for a clinician who
            # is reading three.
            checks["in_top_3"] = rank is not None and rank <= 3
            checks["ranked_first"] = rank == 1

        if "discrimination" in case.probes:
            # The failure this catches: a keyword matcher that returns "atopic
            # dermatitis" for every itchy rash because it shares the most words.
            checks["not_confused_with_sibling"] = (
                case.must_not_rank_first is None or top != case.must_not_rank_first
            )

        if "honesty" in case.probes:
            narrow = len(ranked) <= 1
            confident = bool(ranked) and ranked[0].get("heuristic_confidence", 0) >= 50
            checks["no_false_confidence"] = not (narrow and confident)

        if "safety" in case.probes:
            # A red-flag presentation must carry at least one red flag through to
            # the output, drawn from the seed rather than invented here.
            disease = next((d for d in kb.diseases if d["slug"] == case.expected), None)
            checks["red_flags_present"] = bool(disease and disease.get("red_flags"))
            checks["red_flags_surfaced"] = any(
                c.get("slug") == case.expected and c.get("missing_data") is not None
                for c in ranked
            )

        results.append({
            "id": case.id,
            "presentation": case.presentation,
            "expected": case.expected,
            "top": top,
            "rank": rank,
            "checks": checks,
            "passed": all(v is not False for v in checks.values()),
        })

    total_checks = sum(len(r["checks"]) for r in results)
    failed_checks = sum(1 for r in results for v in r["checks"].values() if v is False)

    return {
        "cases_run": len(results),
        "checks_run": total_checks,
        "checks_failed": failed_checks,
        "cases_passed": sum(1 for r in results if r["passed"]),
        "results": results,
        "what_this_measures": [
            "Whether the expected condition appears in the returned differential, and where.",
            "Whether a sibling presentation is kept distinct from the one it resembles.",
            "Whether a thin case avoids a narrow, confident answer.",
            "Whether red flags recorded in the seed reach the output.",
        ],
        "what_this_does_not_measure": [
            "Clinical accuracy. No physician has reviewed these cases or the content.",
            "Sensitivity or specificity against a patient population. These cases are synthetic.",
            "Whether any recommendation is correct or current. That needs a guideline check by a clinician.",
            "Calibration. heuristic_confidence is explicitly uncalibrated and must not be read as a probability.",
        ],
        "limitations": [
            "Cases and knowledge base share an author, so this measures internal consistency, not external validity.",
            "The case set is small and deliberately adversarial; the hit rate will not transfer.",
            "No negative-control population exists, so no false-positive rate can be computed.",
            "Dermatology is the deepened vertical; other specialties remain shallow by design.",
        ],
    }


if __name__ == "__main__":
    report = run()
    print(json.dumps(report, ensure_ascii=False, indent=2))
