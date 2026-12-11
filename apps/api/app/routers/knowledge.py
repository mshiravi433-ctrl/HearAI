"""Knowledge base API: diseases and drugs.

Serialisation is localisation-aware: `?lang=fa` returns Persian fields with an
English fallback, and every item keeps the `_en`/`_fa` pair so the web client
can switch language without a refetch.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

from app.core.i18n import pick
from app.core.iran_brands import get_iran_brands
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
    # Slug-to-name, the same shape /procedures already returns. The page used to
    # print the raw slug with its dashes replaced by spaces, so "tacrolimus-topical"
    # rendered as "tacrolimus topical" instead of the drug's actual name.
    drug_names = {x["slug"]: x.get("generic_name") or x["slug"] for x in kb.drugs}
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
        "related_drugs": [
            {"slug": s, "name": drug_names.get(s, s)} for s in d.get("related_drugs", [])
        ],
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
                "origin": d.get("origin", "synthetic"),
                "brand_names": d.get("brand_names", [])[:3],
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
    book = get_iran_brands()
    iran = [b.model_dump(exclude_none=True) for b in book.for_drug(slug)]
    return {
        "slug": d["slug"],
        "name": d["generic_name"],
        "name_fa": d.get("name_fa"),
        "brand_names": d.get("brand_names", []),
        # The Iranian list is separate from the international one on purpose: a
        # reader deciding what is in the pharmacy needs to know which names are
        # registered here, not which names exist somewhere.
        "brand_names_fa": [b["brand_fa"] for b in iran],
        "iran_brands": iran,
        "iran_brands_status": {
            "populated": book.populated,
            "listed": len(iran),
            "note_en": book.status()["note_en"] if not iran else "",
            "note_fa": book.status()["note_fa"] if not iran else "",
        },
        "drug_class": d["drug_class"],
        "class_code": d["class_code"],
        "high_alert": bool(d.get("high_alert")),
        "origin": d.get("origin", "synthetic"),
        "otc": bool(d.get("otc")),
        "herbal_name": d.get("herbal_name"),
        "pregnancy_risk": d.get("pregnancy_risk"),
        "cost_tier": d.get("cost_tier"),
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


# ---------------------------------------------------------------- procedures
_PROC_SUMMARY_FIELDS = (
    "slug", "name_en", "name_fa", "category", "icd9", "cpt",
    "summary_en", "summary_fa", "duration_min", "hospital_days", "anesthesia",
)


@router.get("/procedures")
def list_procedures(
    request: Request,
    lang: str = Query("en", pattern="^(en|fa)$"),
    q: str | None = Query(None, max_length=120),
    category: str | None = Query(None, max_length=60),
) -> dict[str, Any]:
    kb = get_kb()
    items = kb.procedures
    if q:
        needle = q.lower()
        items = [
            p
            for p in items
            if needle in p["name_en"].lower() or needle in p["name_fa"] or needle in p["slug"]
        ]
    if category:
        items = [p for p in items if p["category"] == category]
    _audit(request, "procedures.list", {"count": len(items), "q": q})
    return {
        "count": len(items),
        "categories": sorted({p["category"] for p in kb.procedures}),
        "items": [
            {
                "slug": p["slug"],
                "name": pick(p, "name", lang),
                "name_en": p["name_en"],
                "name_fa": p["name_fa"],
                "category": p["category"],
                "icd9": p.get("icd9"),
                "cpt": p.get("cpt"),
                "summary": pick(p, "summary", lang),
                "duration_min": p.get("duration_min"),
                "hospital_days": p.get("hospital_days"),
                "anesthesia": p.get("anesthesia"),
            }
            for p in items
        ],
    }


@router.get("/procedures/{slug}")
def get_procedure(
    slug: str, request: Request, lang: str = Query("en", pattern="^(en|fa)$")
) -> dict[str, Any]:
    kb = get_kb()
    proc = kb.procedure_by_slug(slug)
    if proc is None:
        raise HTTPException(status_code=404, detail={"error": "procedure_not_found", "slug": slug})
    _audit(request, "procedures.get", {"slug": slug})
    drug_names = {d["slug"]: d["generic_name"] for d in kb.drugs}
    disease_names = {d["slug"]: pick(d, "name", lang) for d in kb.diseases}
    return {
        "slug": proc["slug"],
        "name": pick(proc, "name", lang),
        "name_en": proc["name_en"],
        "name_fa": proc["name_fa"],
        "category": proc["category"],
        "icd9": proc.get("icd9"),
        "cpt": proc.get("cpt"),
        "summary": pick(proc, "summary", lang),
        "indications": pick(proc, "indications", lang),
        "contraindications": pick(proc, "contraindications", lang),
        "approach": pick(proc, "approach", lang),
        "anesthesia": proc.get("anesthesia"),
        "duration_min": proc.get("duration_min"),
        "hospital_days": proc.get("hospital_days"),
        "risk": pick(proc, "risk", lang),
        "complications": pick(proc, "complications", lang),
        "followup": pick(proc, "followup", lang),
        "related_drugs": [
            {"slug": s, "name": drug_names.get(s, s)} for s in proc.get("related_drugs", [])
        ],
        "related_diseases": [
            {"slug": s, "name": disease_names.get(s, s)} for s in proc.get("related_diseases", [])
        ],
        "guidelines": proc.get("guidelines", []),
        "pearls": [
            (x.get(lang) or x.get("en") or x.get("fa") or "") if isinstance(x, dict) else x
            for x in proc.get("pearls", [])
        ],
        "disclaimer": "Education only — procedural decisions require a specialist heart team.",
    }


# ---------------------------------------------------------------- monographs
@router.get("/monographs")
def list_monographs(
    request: Request,
    lang: str = Query("en", pattern="^(en|fa)$"),
    topic: str | None = Query(None, max_length=60),
) -> dict[str, Any]:
    kb = get_kb()
    items = kb.monographs
    if topic:
        items = [m for m in items if m["topic"] == topic]
    _audit(request, "monographs.list", {"count": len(items), "topic": topic})
    return {
        "count": len(items),
        "topics": sorted({m["topic"] for m in kb.monographs}),
        "items": [
            {
                "slug": m["slug"],
                "title": pick(m, "title", lang),
                "topic": m["topic"],
                "level": m.get("level"),
                "read_minutes": m.get("read_minutes"),
                "sections": len(m.get("sections", [])),
                "summary": pick(m, "summary", lang),
            }
            for m in items
        ],
    }


@router.get("/monographs/{slug}")
def get_monograph(
    slug: str, request: Request, lang: str = Query("en", pattern="^(en|fa)$")
) -> dict[str, Any]:
    kb = get_kb()
    m = kb.monograph_by_slug(slug)
    if m is None:
        raise HTTPException(status_code=404, detail={"error": "monograph_not_found", "slug": slug})
    _audit(request, "monographs.get", {"slug": slug})
    return {
        "slug": m["slug"],
        "title": pick(m, "title", lang),
        "topic": m["topic"],
        "level": m.get("level"),
        "read_minutes": m.get("read_minutes"),
        "summary": pick(m, "summary", lang),
        "objectives": pick(m, "objectives", lang),
        "sections": [
            {
                "heading": pick(s, "heading", lang),
                "body": pick(s, "body", lang),
                "bullets": (
                    s.get("bullets_fa", [])
                    if lang == "fa" and s.get("bullets_fa")
                    else s.get("bullets", [])
                ),
            }
            for s in m.get("sections", [])
        ],
        "key_points": pick(m, "key_points", lang),
        "exam_questions": m.get("exam_questions", []),
        "references": m.get("references", []),
        "disclaimer": "Study material — not a substitute for clinical guidelines or supervision.",
    }
