"""Precision cardiology: longitudinal observations for a patient."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app.core.precision import PrecisionRecord, build_observation
from app.models.schemas import PrecisionRequest
from app.store import observation_store, patient_store

router = APIRouter(prefix="/patients", tags=["precision"])


def _audit(request: Request, action: str, detail: dict | None = None) -> None:
    log = getattr(request.app.state, "audit", None)
    if log is not None:
        log.record(action, detail or {})


def _require_patient(patient_id: str) -> dict[str, Any]:
    record = patient_store.get(patient_id)
    if record is None:
        raise HTTPException(
            status_code=404, detail={"error": "patient_not_found", "id": patient_id}
        )
    return record


@router.get("/{patient_id}/observations")
def list_observations(patient_id: str, request: Request) -> dict[str, Any]:
    _require_patient(patient_id)
    _audit(request, "observations.list", {"patient_id": patient_id})
    raw = observation_store.list(patient_id)
    observations = [build_observation(item, index) for index, item in enumerate(raw)]
    return {
        "patient_id": patient_id,
        "count": len(observations),
        "observations": [o.to_dict() for o in observations],
    }


@router.post("/{patient_id}/observations", status_code=201)
def add_observations(
    patient_id: str, payload: PrecisionRequest, request: Request
) -> dict[str, Any]:
    """Append observations. Never overwrites: a measurement is a fact about a moment."""
    _require_patient(patient_id)
    records = [
        {**item.model_dump(), "id": f"{patient_id[:8]}-obs-{index}"}
        for index, item in enumerate(payload.observations)
    ]
    observation_store.add_many(patient_id, records)
    _audit(request, "observations.add", {"patient_id": patient_id, "count": len(records)})
    return {"patient_id": patient_id, "added": len(records)}


@router.get("/{patient_id}/precision")
def precision_view(
    patient_id: str, request: Request, expected: str | None = None
) -> dict[str, Any]:
    """The longitudinal view: timeline, trends, gaps, and critical values.

    `expected` is a comma-separated list of labels that ought to be present for
    this patient's condition. Anything in that list without a recorded value is
    reported as absent, never as normal.
    """
    _require_patient(patient_id)
    _audit(request, "precision.view", {"patient_id": patient_id})

    raw = observation_store.list(patient_id)
    observations = [build_observation(item, index) for index, item in enumerate(raw)]
    expected_labels = [part.strip() for part in (expected or "").split(",") if part.strip()]

    result = PrecisionRecord(observations).render(expected_labels)
    result["patient_id"] = patient_id
    return result


@router.delete("/{patient_id}/observations", status_code=200)
def clear_observations(patient_id: str, request: Request) -> dict[str, Any]:
    _require_patient(patient_id)
    removed = observation_store.clear(patient_id)
    _audit(request, "observations.clear", {"patient_id": patient_id, "removed": removed})
    return {"patient_id": patient_id, "removed": removed}
