"""Simulation lab over HTTP. Educational, labelled as such."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.core.knowledge import get_kb
from app.core.knowledge_graph import get_graph
from app.core.simulation import SimulationLab

router = APIRouter(prefix="/simulation", tags=["simulation"])


def _lab() -> SimulationLab:
    return SimulationLab(get_kb(), get_graph())


@router.get("/scenarios")
def scenarios() -> dict[str, Any]:
    return _lab().catalogue()


@router.get("/scenarios/{slug}")
def scenario(slug: str) -> dict[str, Any]:
    try:
        return _lab().scenario(slug)
    except KeyError as missing:
        raise HTTPException(
            status_code=404, detail=f"no disease scenario for '{missing.args[0]}'"
        ) from missing


@router.get("/scenarios/{slug}/explore")
def explore(
    slug: str, withhold: list[str] = Query(default_factory=list)
) -> dict[str, Any]:
    """The scenario with some treatment classes withheld.

    No patient variable changes because there is no patient. The endpoint
    returns `no_outcome_prediction` on every response.
    """
    try:
        return _lab().explore(slug, withhold)
    except KeyError as missing:
        raise HTTPException(
            status_code=404, detail=f"no disease scenario for '{missing.args[0]}'"
        ) from missing
