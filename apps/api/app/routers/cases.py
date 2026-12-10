"""Case library over HTTP."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from app.core.cases import PROVENANCE_LABELS, REVIEW_LABELS, get_library

router = APIRouter(prefix="/cases", tags=["cases"])


@router.get("")
def list_cases(topic: str | None = None, difficulty: str | None = None) -> dict[str, Any]:
    """Case summaries. Every entry states provenance and review status.

    `is_synthetic` and `is_reviewed` are returned as separate booleans rather
    than a single label, because collapsing them is how a synthetic unreviewed
    case comes to look authoritative.
    """
    library = get_library()
    cases = library.list(topic=topic, difficulty=difficulty)
    return {
        "summary": library.summary(),
        "cases": [case.to_dict(full=False) for case in cases],
        "returned": len(cases),
    }


@router.get("/{case_id}")
def get_case(case_id: str) -> dict[str, Any]:
    library = get_library()
    case = library.get(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"unknown case '{case_id}'")
    return case.to_dict()


@router.get("/meta/labels")
def labels() -> dict[str, Any]:
    """The provenance and review vocabularies, published so the labels mean what they say."""
    return {
        "provenance": PROVENANCE_LABELS,
        "review_status": REVIEW_LABELS,
        "note_en": "A case cannot be expert_reviewed without a named reviewer and a review date; "
        "the loader rejects it. This is enforced in code, not by convention.",
        "note_fa": "یک مورد نمی‌تواند expert_reviewed باشد بدون بازبین نام‌دار و تاریخ بازبینی؛ بارگذار آن را "
        "رد می‌کند. این در کد اعمال می‌شود، نه با قرارداد.",
    }
