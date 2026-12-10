"""Prognostic model registry over HTTP."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from app.core.prognosis import VALIDATION_LABELS, get_registry

router = APIRouter(prefix="/prognosis", tags=["prognosis"])


@router.get("/models")
def list_models() -> dict[str, Any]:
    """Every model with population, inputs, discrimination, calibration and
    validation status.

    `c_statistic` is returned next to the cohort it came from and is null when
    it could not be confirmed. A caller must not render the number without the
    cohort.
    """
    registry = get_registry()
    return {
        "summary": registry.summary(),
        "models": [model.to_dict() for model in registry.list()],
        "validation_levels": VALIDATION_LABELS,
    }


@router.get("/models/{model_id}")
def get_model(model_id: str) -> dict[str, Any]:
    registry = get_registry()
    model = registry.get(model_id)
    if model is None:
        raise HTTPException(status_code=404, detail=f"unknown model '{model_id}'")
    return model.to_dict()
