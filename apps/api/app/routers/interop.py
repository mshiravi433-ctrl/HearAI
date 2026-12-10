"""Interoperability: FHIR projection and terminology capability."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from app.core.interop import SYSTEM_STATUS, InteropProjector, get_crosswalk
from app.core.knowledge import get_kb

router = APIRouter(prefix="/interop", tags=["interoperability"])


def _projector() -> InteropProjector:
    return InteropProjector(get_kb())


@router.get("/capability")
def capability() -> dict[str, Any]:
    """What an integrator will actually receive.

    The `unmapped` block is the part worth reading first: it states precisely
    which records will import with only a local identifier and a display name,
    so a mapping gap is discovered here rather than in production.
    """
    return _projector().capability()


@router.get("/terminology")
def terminology() -> dict[str, Any]:
    """Per-system status: native, projection, not mapped, or not implemented."""
    return {
        "systems": SYSTEM_STATUS,
        "crosswalk_version": get_crosswalk().version,
        "rule_en": "A terminology system is listed as native only when codes are stored with the "
        "records. Systems listed as not mapped hold no codes at all, and none are generated.",
        "rule_fa": "یک سامانه اصطلاحات فقط وقتی بومی فهرست می‌شود که کدها همراه رکوردها ذخیره شده باشند. "
        "سامانه‌های «نگاشت‌نشده» هیچ کدی ندارند و هیچ کدی تولید نمی‌شود.",
    }


@router.get("/fhir/Condition")
def fhir_conditions() -> dict[str, Any]:
    """Bulk export of knowledge-base diseases as FHIR-shaped `Condition` resources.

    Not a FHIR server. Every resource carries a provenance tag stating it is a
    knowledge-base reference and not a patient's condition.
    """
    return _projector().bundle(_projector().conditions())


@router.get("/fhir/Procedure")
def fhir_procedures() -> dict[str, Any]:
    return _projector().bundle(_projector().procedures())


@router.get("/fhir/Condition/{slug}")
def fhir_condition(slug: str) -> dict[str, Any]:
    kb = get_kb()
    disease = kb.disease_by_slug(slug)
    if disease is None:
        raise HTTPException(status_code=404, detail=f"unknown disease '{slug}'")
    return _projector().condition(disease)
