"""Phytotherapy intelligence.

The whole design of this module is one sentence: **traditional use is not
efficacy, and a case report is not a trial.**

Everything here exists to keep those two separations visible:

* Evidence is bucketed into the five levels the specification asks for —
  laboratory, animal, human trial, systematic review, guideline — and each
  bucket is rendered separately with its own count. There is no blended
  "evidence score", because a single number would hide that a systematic review
  and an in-vitro study are not the same thing.

* Every plant carries its **contradictions** as a first-class field. Two of the
  seven have published contact-dermatitis case reports *and* positive efficacy
  literature. Both are returned. Reconciling them is a clinical judgement this
  module is not authorised to make.

* A plant with no human trial says so in `human_evidence_absent`, rather than
  being described as "traditionally used, therefore..." and left to imply.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.integrations import derm_schema as schema

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[4]
_SEED = _REPO / "data" / "seed"

#: The five buckets the specification asks for, mapped to the evidence tags the
#: data uses. Each bucket is reported with its own count and never summed.
BUCKETS: list[tuple[str, str, str, tuple[str, ...]]] = [
    ("laboratory", "Laboratory evidence", "شواهد آزمایشگاهی", ("in_vitro",)),
    ("animal", "Animal studies", "مطالعات حیوانی", ("animal",)),
    # Case reports are *clinical* but they are not *efficacy* evidence: the
    # retrieved ones for these herbs are reports of harm. Lumping them into the
    # trial bucket once made licorice read as "human evidence exists" on the
    # strength of a contact-dermatitis case, which is the exact inversion this
    # module exists to prevent. They get their own bucket.
    ("human", "Human clinical trials", "کارآزمایی‌های بالینی انسانی", ("rct", "observational")),
    ("case_reports", "Case reports", "گزارش‌های موردی", ("case_report",)),
    ("systematic", "Systematic reviews", "مرورهای نظام‌مند", ("systematic_review",)),
    ("guideline", "Guideline-supported", "پشتیبانی‌شده با راهنما", ("guideline",)),
]


@lru_cache(maxsize=1)
def _raw() -> dict[str, Any]:
    try:
        return json.loads((_SEED / "dermatology-phytotherapy.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def plants() -> list[dict[str, Any]]:
    return _raw().get("plants", [])


def meta() -> dict[str, Any]:
    payload = _raw()
    return {
        "version": payload.get("version"),
        "verification_note_en": payload.get("verification_note_en"),
        "verification_note_fa": payload.get("verification_note_fa"),
    }


def _bucketed(plant: dict[str, Any]) -> dict[str, Any]:
    """Split evidence into the five levels, with counts and empties named."""
    evidence = plant.get("evidence", [])
    out: dict[str, Any] = {}
    for key, label_en, label_fa, tags in BUCKETS:
        rows = [e for e in evidence if e.get("evidence") in tags]
        out[key] = {
            "label_en": label_en,
            "label_fa": label_fa,
            "count": len(rows),
            "present": bool(rows),
            "items": rows,
        }
    return out


def catalogue() -> dict[str, Any]:
    """All plants, with the honest headline for each."""
    items = []
    for p in plants():
        buckets = _bucketed(p)
        items.append(
            {
                "slug": p["slug"],
                "name_en": p["name_en"],
                "name_fa": p["name_fa"],
                "name_latin": p["name_latin"],
                "family": p["family"],
                "quality": p["quality"],
                "human_trials": buckets["human"]["count"],
                "systematic_reviews": buckets["systematic"]["count"],
                "has_contradictions": bool(p.get("contradictions_en")),
                "acd_documented": bool(p.get("acd_risk_en")),
                "indications_studied": p.get("indications_studied", []),
            }
        )
    return {
        "count": len(items),
        "with_human_trials": sum(1 for i in items if i["human_trials"]),
        "with_contradictions": sum(1 for i in items if i["has_contradictions"]),
        "with_documented_sensitisation": sum(1 for i in items if i["acd_documented"]),
        "items": items,
        "meta": meta(),
        "separation_en": (
            "Evidence levels are reported separately and never summed into a score. "
            "A laboratory finding is not a clinical trial, and a traditional use "
            "record is not evidence of efficacy."
        ),
        "separation_fa": (
            "سطوح شواهد جداگانه گزارش می‌شوند و هرگز در یک نمره جمع نمی‌شوند. یافتهٔ "
            "آزمایشگاهی کارآزمایی بالینی نیست، و ثبت مصرف سنتی شاهد اثربخشی نیست."
        ),
    }


def _standing(human_absent: bool, trials: int, reviews: int, harm_cases: list[dict]) -> tuple[str, str]:
    """The one sentence a reader needs before using this plant.

    Written as an explicit case table rather than a nested conditional, because
    the nested version silently swapped two branches during development: licorice
    was told it had a review, and curcumin was told it had none. Four cases, four
    sentences, no nesting.
    """
    if not human_absent:
        return (
            "Human trial evidence exists for this plant; see the trial bucket for what "
            "it actually showed and at what formulation.",
            "شواهد کارآزمایی انسانی برای این گیاه وجود دارد؛ آنچه واقعاً نشان داده و با چه "
            "فرآورده‌ای، در بخش کارآزمایی ببینید.",
        )
    if harm_cases and not reviews:
        return (
            "No human efficacy trial was retrieved. The only human record retrieved is "
            "of harm — a published adverse reaction. This plant is not a treatment.",
            "هیچ کارآزمایی اثربخشی انسانی بازیابی نشد. تنها رکورد انسانی بازیابی‌شده، "
            "گزارش آسیب است — یک واکنش نامطلوب منتشرشده. این گیاه درمان نیست.",
        )
    if reviews and harm_cases:
        return (
            "A systematic review was retrieved, and so were published reports of harm. "
            "Both are shown; neither cancels the other, and the review does not "
            "establish efficacy strongly enough to outweigh a documented sensitisation "
            "risk in a topical product.",
            "یک مرور نظام‌مند و همچنین گزارش‌های منتشرشدهٔ آسیب بازیابی شد. هر دو نشان داده "
            "می‌شوند؛ هیچ‌کدام دیگری را باطل نمی‌کند، و مرور اثربخشی را به‌قدری قوی اثبات "
            "نمی‌کند که بر خطر مستند حساسیت‌زایی در یک فرآوردهٔ موضعی سوار شود.",
        )
    if reviews:
        return (
            "A systematic review was retrieved, but no trial-level row within it: the "
            "review's subject is mechanistic or formulation work. It does not establish "
            "clinical efficacy.",
            "مرور نظام‌مند بازیابی شد اما هیچ ردیف کارآزمایی در آن نبود: موضوع مرور کار "
            "مکانیسمی یا فرآورده است. اثربخشی بالینی را اثبات نمی‌کند.",
        )
    return (
        "No human trial evidence was retrieved for this plant. It is recorded as "
        "traditional use only and must not be read as an effective treatment.",
        "هیچ شاهد کارآزمایی انسانی برای این گیاه بازیابی نشد. تنها به‌عنوان مصرف سنتی ثبت "
        "شده و نباید درمان مؤثر خوانده شود.",
    )


def plant(slug: str) -> dict[str, Any] | None:
    """One plant with all five evidence levels and its contradictions."""
    p = next((x for x in plants() if x["slug"] == slug), None)
    if p is None:
        return None

    buckets = _bucketed(p)

    # A systematic review is human evidence only when it is a review *of* human
    # trials. Curcumin has a wide review whose subject is mechanistic and
    # formulation work; Nigella has a meta-analysis of randomised controlled
    # trials. Both are "systematic_review" rows, and treating them alike either
    # overstates curcumin or, as it did, understates Nigella by reporting that no
    # human evidence existed when a pooled RCT analysis did. The seed now
    # declares `review_of` on each review row rather than leaving it to be
    # guessed from prose.
    trial_rows = buckets["human"]["count"]
    review_rows = buckets["systematic"]["count"]
    reviews_of_trials = [
        e for e in p.get("evidence", [])
        if e.get("evidence") == "systematic_review"
        and e.get("review_of") in {"randomised_controlled_trials", "clinical_trials"}
    ]
    reviews_unclassified = [
        e for e in p.get("evidence", [])
        if e.get("evidence") == "systematic_review"
        and e.get("review_of") in {None, "unclassified"}
    ]

    human_absent = trial_rows == 0 and not reviews_of_trials
    guideline_absent = buckets["guideline"]["count"] == 0

    return {
        **p,
        "evidence_by_level": buckets,
        "human_evidence_absent": human_absent,
        # A review whose subject was mechanism or formulation, standing on its own.
        "review_without_trials": review_rows > 0 and trial_rows == 0 and not reviews_of_trials,
        "reviews_of_trials": len(reviews_of_trials),
        "reviews_unclassified": len(reviews_unclassified),
        # Preclinical-only plants are called out separately from "no evidence at
        # all": the distinction matters when counselling a patient.
        "preclinical_only": human_absent and bool(p.get("evidence")),
        "human_evidence_basis": (
            "pooled_analysis_of_trials" if reviews_of_trials and trial_rows == 0
            else "individual_trials" if trial_rows
            else "none"
        ),
        "case_reports_of_harm": [
            e for e in p.get("evidence", [])
            if e.get("evidence") == "case_report"
        ],
        "guideline_support": not guideline_absent,
        # The sentence a reader needs most often, stated once in code rather
        # than left to each author to remember.
        "standing_en": _standing(human_absent, trial_rows, review_rows, bool(p.get("case_reports_of_harm") if False else [
            e for e in p.get("evidence", []) if e.get("evidence") == "case_report"
        ]))[0],
        "standing_fa": _standing(human_absent, trial_rows, review_rows, [
            e for e in p.get("evidence", []) if e.get("evidence") == "case_report"
        ])[1],
        "contradiction_present": bool(p.get("contradictions_en")),
        "safety_en": {
            "adverse_effects": p.get("adverse_effects_en"),
            "sensitisation": p.get("acd_risk_en"),
            "pregnancy": p.get("pregnancy_en"),
            "breastfeeding": p.get("breastfeeding_en"),
        },
        "safety_fa": {
            "adverse_effects": p.get("adverse_effects_fa"),
            "sensitisation": p.get("acd_risk_fa"),
            "pregnancy": p.get("pregnancy_fa"),
            "breastfeeding": p.get("breastfeeding_fa"),
        },
        "meta": meta(),
    }


def by_indication(indication: str) -> dict[str, Any]:
    """Which plants have any retrieved evidence for a condition.

    Returns the plants plus the caveat that a match here means "studied", not
    "recommended". This is the query the treatment module would use to offer
    herbal options, and it is deliberately not wired into prescribing.
    """
    needle = indication.lower()
    hits = []
    for p in plants():
        studied = [i.lower() for i in p.get("indications_studied", [])]
        if any(needle in s or s in needle for s in studied):
            hits.append(
                {
                    "slug": p["slug"],
                    "name_en": p["name_en"],
                    "name_fa": p["name_fa"],
                    "quality": p["quality"],
                    "human_trials": _bucketed(p)["human"]["count"],
                    "contradictions_en": p.get("contradictions_en"),
                    "contradictions_fa": p.get("contradictions_fa"),
                }
            )
    return {
        "indication": indication,
        "count": len(hits),
        "plants": hits,
        "caveat_en": (
            "These plants were *studied* in this condition. None is a treatment "
            "recommendation, and none substitutes for guideline therapy."
        ),
        "caveat_fa": (
            "این گیاهان در این بیماری *مطالعه* شده‌اند. هیچ‌کدام توصیهٔ درمانی نیست و "
            "هیچ‌کدام جایگزین درمان راهنما نمی‌شود."
        ),
    }


def interaction_flags(plant_slugs: list[str]) -> dict[str, Any]:
    """Cross-check herbs against the curated drug-interaction dataset.

    The dataset is cardiovascular-only, so a clean result here is close to
    meaningless for herbal dermatology and is reported as such. This function
    exists so the absence is *measured* rather than assumed.
    """
    from app.core.knowledge import get_kb

    kb = get_kb()
    known = {p["slug"] for p in plants()}
    paired = {i["drug_a"] for i in kb.interactions} | {i["drug_b"] for i in kb.interactions}

    unknown = [s for s in plant_slugs if s not in known]
    covered = [s for s in plant_slugs if s in paired]
    uncovered = [s for s in plant_slugs if s in known and s not in paired]

    return {
        "requested": plant_slugs,
        "not_in_herbal_database": unknown,
        "in_interaction_dataset": covered,
        "not_in_interaction_dataset": uncovered,
        "caveat_en": (
            "The curated interaction dataset contains no herbal entries, so no "
            "drug-herb interaction can be excluded by this check. A negative result "
            "means the dataset does not cover the herb, not that the combination is safe."
        ),
        "caveat_fa": (
            "مجموعهٔ تداخلات گردآوری‌شده هیچ مدخل گیاهی ندارد، پس با این بررسی نمی‌توان "
            "هیچ تداخل دارو-گیاه را رد کرد. نتیجهٔ منفی یعنی مجموعه گیاه را پوشش نمی‌دهد، "
            "نه اینکه ترکیب ایمن است."
        ),
        "herbs_needing_a_literature_check": uncovered,
    }
