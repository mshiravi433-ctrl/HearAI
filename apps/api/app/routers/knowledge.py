"""Knowledge base API: diseases and drugs.

Serialisation is localisation-aware: `?lang=fa` returns Persian fields with an
English fallback, and every item keeps the `_en`/`_fa` pair so the web client
can switch language without a refetch.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

from app.core.i18n import pick
from app.core.knowledge import get_kb
from app.engines import interactions as ix

router = APIRouter(tags=["knowledge"])


def _audit(request: Request, action: str, detail: dict[str, Any] | None = None) -> None:
    log = getattr(request.app.state, "audit", None)
    if log is not None:
        log.record(action, detail or {})


@router.get("/diseases")
def list_diseases(
    request: Request,
    lang: str = Query("en", pattern="^(en|fa)$"),
    q: str | None = Query(None, max_length=120),
    category: str | None = Query(None, max_length=60),
) -> dict[str, Any]:
    kb = get_kb()
    items = kb.diseases
    if q:
        needle = q.lower()
        items = [
            d
            for d in items
            if needle in d["name_en"].lower() or needle in d["name_fa"] or needle in d["slug"]
        ]
    if category:
        items = [d for d in items if d["category"] == category]
    _audit(request, "diseases.list", {"count": len(items), "lang": lang, "q": q})
    return {
        "count": len(items),
        "categories": sorted({d["category"] for d in kb.diseases}),
        "items": [
            {
                "slug": d["slug"],
                "name": pick(d, "name", lang),
                "name_en": d["name_en"],
                "name_fa": d["name_fa"],
                "category": d["category"],
                "icd10": d.get("icd10"),
                "summary": pick(d, "summary", lang),
            }
            for d in items
        ],
    }


@router.get("/diseases/{slug}")
def get_disease(slug: str, request: Request, lang: str = Query("en", pattern="^(en|fa)$")) -> dict[str, Any]:
    kb = get_kb()
    d = kb.disease_by_slug(slug)
    if d is None:
        raise HTTPException(status_code=404, detail={"error": "disease_not_found", "slug": slug})
    _audit(request, "diseases.get", {"slug": slug})
    return {
        "slug": d["slug"],
        "name": pick(d, "name", lang),
        "name_en": d["name_en"],
        "name_fa": d["name_fa"],
        "category": d["category"],
        "icd10": d.get("icd10"),
        "summary": pick(d, "summary", lang),
        "pathophysiology": pick(d, "pathophysiology", lang),
        "symptoms": [
            {"en": s.get("en"), "fa": s.get("fa"), "key": bool(s.get("key"))} for s in d.get("symptoms", [])
        ],
        "red_flags": d.get("red_flags", []),
        "diagnostics": d.get("diagnostics", []),
        "treatment": d.get("treatment", []),
        "guidelines": d.get("guidelines", []),
        "related_drugs": d.get("related_drugs", []),
        "prognosis": pick(d, "prognosis", lang),
        "pearls": d.get("pearls", []),
        "disclaimer": "Educational content — verify against the current official guideline before clinical use.",
    }


@router.get("/drugs")
def list_drugs(
    request: Request,
    lang: str = Query("en", pattern="^(en|fa)$"),
    q: str | None = Query(None, max_length=120),
    drug_class: str | None = Query(None, max_length=60),
    high_alert: bool | None = None,
) -> dict[str, Any]:
    kb = get_kb()
    items = kb.drugs
    if q:
        needle = q.lower()
        items = [
            d
            for d in items
            if needle in d["generic_name"].lower()
            or needle in d["slug"]
            or any(needle in b.lower() for b in d.get("brand_names", []))
        ]
    if drug_class:
        items = [d for d in items if d["class_code"] == drug_class]
    if high_alert is not None:
        items = [d for d in items if bool(d.get("high_alert")) is high_alert]
    _audit(request, "drugs.list", {"count": len(items), "q": q})
    return {
        "count": len(items),
        "classes": sorted({d["class_code"] for d in kb.drugs}),
        "items": [
            {
                "slug": d["slug"],
                "name": d["generic_name"],
                "drug_class": d["drug_class"],
                "class_code": d["class_code"],
                "high_alert": bool(d.get("high_alert")),
            }
            for d in items
        ],
    }


@router.get("/drugs/{slug}")
def get_drug(slug: str, request: Request, lang: str = Query("en", pattern="^(en|fa)$")) -> dict[str, Any]:
    kb = get_kb()
    d = kb.drug_by_slug(slug)
    if d is None:
        raise HTTPException(status_code=404, detail={"error": "drug_not_found", "slug": slug})
    _audit(request, "drugs.get", {"slug": slug})
    return {
        "slug": d["slug"],
        "name": d["generic_name"],
        "brand_names": d.get("brand_names", []),
        "drug_class": d["drug_class"],
        "class_code": d["class_code"],
        "high_alert": bool(d.get("high_alert")),
        "mechanism": pick(d, "mechanism", lang),
        "indications": d.get("indications", []),
        "contraindications": d.get("contraindications", []),
        "adult_dosage": pick(d, "adult_dosage", lang),
        "pediatric_dosage": d.get("pediatric_dosage", ""),
        "renal_adjustment": d.get("renal_adjustment", ""),
        "hepatic_adjustment": d.get("hepatic_adjustment", ""),
        "adverse_effects": d.get("adverse_effects", []),
        "pregnancy": d.get("pregnancy", ""),
        "monitoring": d.get("monitoring", []),
        "toxicity": d.get("toxicity", ""),
        "overdose": d.get("overdose", ""),
        "interactions": ix.interactions_for_drug(kb, slug).get("interactions", []),
        "disclaimer": "Verify dosing against the current product label and local formulary.",
    }


@router.get("/drugs/{slug}/interactions")
def get_drug_interactions(slug: str) -> dict[str, Any]:
    kb = get_kb()
    result = ix.interactions_for_drug(kb, slug)
    if "error" in result:
        raise HTTPException(status_code=404, detail={"error": "drug_not_found", "slug": slug})
    return result
