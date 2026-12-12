"""Pharmacology comparison over HTTP."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from app.core.knowledge import get_kb
from app.core.pharmacology import PharmacologyComparison

router = APIRouter(prefix="/pharmacology", tags=["pharmacology"])


@router.get("/compare")
def compare(a: str, b: str) -> dict[str, Any]:
    """Compare two drugs: contraindications first, then interactions, then the rest."""
    try:
        return PharmacologyComparison(get_kb()).compare(a, b)
    except KeyError as missing:
        raise HTTPException(
            status_code=404, detail=f"unknown drug slug '{missing.args[0]}'"
        ) from missing


@router.get("/classes")
def classes() -> dict[str, Any]:
    """Every internal drug class with its members and size."""
    kb = get_kb()
    grouped: dict[str, list[dict[str, Any]]] = {}
    for drug in kb.drugs:
        code = drug.get("class_code") or "unclassified"
        grouped.setdefault(code, []).append(
            {
                "slug": drug["slug"],
                "name": drug.get("generic_name") or drug.get("name_en"),
                "high_alert": bool(drug.get("high_alert")),
            }
        )
    return {
        "classes": [
            {"class_code": code, "count": len(members), "members": members}
            for code, members in sorted(grouped.items(), key=lambda pair: -len(pair[1]))
        ],
        "total_classes": len(grouped),
        "note_en": "Class codes are this platform's internal grouping, not a formal "
        "pharmacologic classification system.",
        "note_fa": "کدهای کلاس، گروه‌بندی داخلی این پلتفرم هستند، نه یک نظام رده‌بندی دارویی رسمی.",
    }


@router.get("/classes/{class_code}")
def class_members(class_code: str) -> dict[str, Any]:
    result = PharmacologyComparison(get_kb()).class_members(class_code)
    if result["count"] == 0:
        raise HTTPException(status_code=404, detail=f"unknown or empty class '{class_code}'")
    return result
