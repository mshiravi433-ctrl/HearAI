"""Structured clinical reasoning over HTTP."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from app.core.knowledge import get_kb
from app.core.reasoning import reason
from app.models.schemas import ReasoningRequest

router = APIRouter(prefix="/reasoning", tags=["reasoning"])


@router.post("/trace")
def reasoning_trace(payload: ReasoningRequest) -> dict[str, Any]:
    """Run the ten-stage reasoning pipeline and return the full trace."""
    result = reason(
        get_kb(),
        payload.symptoms,
        age=payload.age,
        sex=payload.sex,
        risk_factors=payload.risk_factors,
        red_flags=payload.red_flags,
        duration_days=payload.duration_days,
        vitals=payload.vitals,
    )
    if not result["stages"]:
        raise HTTPException(status_code=500, detail="reasoning produced no stages")
    return result


@router.get("/stages")
def stage_catalogue() -> dict[str, Any]:
    """The stage order and what each one is for.

    Published so the pipeline's structure is auditable without running it —
    a clinician reviewing the method should not have to submit a patient case
    to find out what the tool does with it.
    """
    return {
        "order": [
            {"key": "data_quality", "purpose_en": "Establish what is known before reasoning from it."},
            {"key": "problem_representation", "purpose_en": "Restate the presentation as age, course, features and risk."},
            {"key": "syndrome", "purpose_en": "Frame the diagnostic category before naming a diagnosis."},
            {"key": "differential", "purpose_en": "Rank hypotheses with supporting and conflicting evidence."},
            {"key": "aetiology", "purpose_en": "Trace upstream causes from the knowledge graph, with evidence tiers."},
            {"key": "evidence", "purpose_en": "State what supports and what argues against each hypothesis."},
            {"key": "risk", "purpose_en": "Identify validated scores applicable to the leading hypotheses and what they require."},
            {"key": "investigations", "purpose_en": "Recorded tests and expected findings for the leading hypotheses."},
            {"key": "treatment", "purpose_en": "Reference treatment content, explicitly requiring prescriber review."},
            {"key": "follow_up", "purpose_en": "Expected course and what to re-check."},
        ],
        "note_en": "Stages 1 and 8 are the ones that stop the pipeline from overreaching: "
        "it states what it does not know, and it never turns reference content into an order.",
        "note_fa": "مراحل ۱ و ۸ همان‌هایی هستند که مانع بیش‌ازحد پیش رفتن خط لوله می‌شوند: "
        "آنچه نمی‌داند را می‌گوید و هرگز محتوای مرجع را به دستور درمان تبدیل نمی‌کند.",
    }
