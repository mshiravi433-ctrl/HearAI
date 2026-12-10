"""Research centre over HTTP. Assistance, never a performed synthesis."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from app.core.research import ResearchAssistant

router = APIRouter(prefix="/research", tags=["research"])


@router.post("/pico")
def pico(payload: dict[str, str]) -> dict[str, Any]:
    """Structure a question into PICO and report what is missing.

    Every response carries `synthesis_performed: false`. This endpoint does not
    pool, does not search and does not grade.
    """
    question = (payload.get("question") or "").strip()
    if not question:
        return {
            "error_en": "A question is required.",
            "error_fa": "پرسش لازم است.",
            "synthesis_performed": False,
        }
    return ResearchAssistant().structure(question)


@router.get("/designs")
def designs(q: str = Query(default="")) -> dict[str, Any]:
    """Designs that could answer a question of this shape, with their statistics."""
    return ResearchAssistant().designs_for(q)


@router.get("/checklist")
def checklist(design: str | None = None) -> dict[str, Any]:
    return ResearchAssistant().checklist(design)


@router.get("/capabilities")
def capabilities() -> dict[str, Any]:
    """What the research centre assists with, and what it refuses.

    The refusal list is the more important half: a reader who knows a tool
    cannot pool an effect will not read a pooled-looking number as one.
    """
    return ResearchAssistant().capabilities()
