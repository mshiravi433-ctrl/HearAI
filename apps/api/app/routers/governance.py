"""Governance and regulatory position over HTTP."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.core.governance import build_governance_report

router = APIRouter(prefix="/governance", tags=["governance"])


@router.get("/report")
def report() -> dict[str, Any]:
    """Data governance, regulatory position and safety rules.

    Every statement is tagged structural, procedural or not_established, so a
    reader can tell a fact about the code from an obligation on the operator from
    a status the platform does not hold.
    """
    return build_governance_report()
