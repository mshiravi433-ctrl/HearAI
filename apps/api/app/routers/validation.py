"""Validation centre: what is checked, and what cannot be claimed."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.core.knowledge import get_kb
from app.core.knowledge_graph import get_graph
from app.core.validation import DECLARED_ABSENCES, build_report
from app.scripts import clinical_eval

router = APIRouter(prefix="/validation", tags=["validation"])


@router.get("/report")
def validation_report() -> dict[str, Any]:
    """Internal consistency checks alongside declared, unmeasured absences.

    The two halves are deliberately returned together. A caller that renders only
    the checks would produce a dashboard of green ticks that implies a
    validated system, which is the specific misreading this endpoint exists to
    prevent.
    """
    return build_report(get_kb(), get_graph())


@router.get("/differential-eval")
def differential_evaluation() -> dict[str, Any]:
    """
    The differential engine's own harness, with its limitations attached.

    Served rather than kept in a script because the numbers are meaningless
    without the `what_this_does_not_measure` block beside them, and a reader who
    sees them rendered will not have to take a commit message's word for it.
    """
    return clinical_eval.run()


@router.get("/claims")
def claims_register() -> dict[str, Any]:
    """The platform's position on each claim a medical AI tool is asked to make."""
    return {
        "claims": DECLARED_ABSENCES,
        "note_en": "Every entry marked not_established or none is a claim this platform does "
        "not make. Publishing the refusals is as important as publishing the measurements.",
        "note_fa": "هر مورد با وضعیت «احراز نشده» یا «وجود ندارد» ادعایی است که این پلتفرم مطرح نمی‌کند. "
        "انتشار نپذیرفتن‌ها به‌اندازه انتشار اندازه‌گیری‌ها مهم است.",
    }
