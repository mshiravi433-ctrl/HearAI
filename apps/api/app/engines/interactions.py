"""Drug–drug interaction engine (deterministic, data-driven).

The engine is deliberately dumb and auditable: severity comes from the
curated dataset, never from a language model. An optional `lexicon` layer
can later plug in DrugBank/FDB/AHNFS-licensed data behind the same interface.
"""

from __future__ import annotations

from itertools import combinations
from typing import Any

from app.core.knowledge import KnowledgeBase

SEVERITY_ORDER = {"contraindicated": 4, "major": 3, "moderate": 2, "minor": 1}

SEVERITY_LABEL_FA = {
    "contraindicated": "منع مصرف",
    "major": "شدید",
    "moderate": "متوسط",
    "minor": "خفیف",
}


def check_interactions(kb: KnowledgeBase, slugs: list[str]) -> dict[str, Any]:
    unique = list(dict.fromkeys(s for s in slugs if s))
    pairs = set(combinations(sorted(unique), 2))
    found: list[dict[str, Any]] = []
    for i in kb.interactions:
        a, b = sorted((i["drug_a"], i["drug_b"]))
        if (a, b) in pairs:
            found.append(i)

    found.sort(key=lambda x: SEVERITY_ORDER.get(x["severity"], 0), reverse=True)

    counts = {"contraindicated": 0, "major": 0, "moderate": 0, "minor": 0}
    for f in found:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1

    unknown = [s for s in unique if kb.drug_by_slug(s) is None]
    max_sev = found[0]["severity"] if found else None

    summary_en = (
        "No known interaction in the CardioAI curated dataset."
        if not found
        else f"{len(found)} interaction(s) found; highest severity: {max_sev}."
    )
    summary_fa = (
        "تداخل شناخته‌شده‌ای در پایگاه داده CardioAI یافت نشد."
        if not found
        else f"{len(found)} تداخل یافت شد؛ بالاترین شدت: {SEVERITY_LABEL_FA.get(max_sev or '', '')}."
    )

    return {
        "checked_drugs": unique,
        "unknown_slugs": unknown,
        "interactions": found,
        "counts": counts,
        "max_severity": max_sev,
        "summary_en": summary_en,
        "summary_fa": summary_fa,
        "coverage_note": (
            "CardioAI dataset covers curated high-risk cardiovascular pairs only; "
            "absence of a pair here does not prove safety. Production must use a "
            "licensed interaction database (see Master Spec §6.4)."
        ),
    }


def interactions_for_drug(kb: KnowledgeBase, slug: str) -> dict[str, Any]:
    drug = kb.drug_by_slug(slug)
    if drug is None:
        return {"error": "not_found", "slug": slug}
    rows = [i for i in kb.interactions if slug in (i["drug_a"], i["drug_b"])]
    rows.sort(key=lambda x: SEVERITY_ORDER.get(x["severity"], 0), reverse=True)
    partners = []
    for row in rows:
        other = row["drug_b"] if row["drug_a"] == slug else row["drug_a"]
        partner = kb.drug_by_slug(other) or {}
        partners.append(
            {
                "interaction_id": row["id"],
                "slug": other,
                "name": partner.get("generic_name", other),
                "severity": row["severity"],
                "summary_en": row["mechanism_en"],
                "summary_fa": row["mechanism_fa"],
                "management_en": row["management_en"],
                "management_fa": row["management_fa"],
            }
        )
    return {
        "drug": drug.get("generic_name", slug),
        "slug": slug,
        "count": len(partners),
        "interactions": partners,
    }
