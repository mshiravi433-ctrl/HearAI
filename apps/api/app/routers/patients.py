"""Patient records API (demo store — see Master Spec §9 for the production design)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.models.schemas import PatientCreate, PatientOut
from app.store import patient_store

router = APIRouter(tags=["patients"])


def _audit(request: Request, action: str, detail: dict | None = None) -> None:
    log = getattr(request.app.state, "audit", None)
    if log is not None:
        log.record(action, detail or {})


@router.get("/patients", response_model=list[PatientOut])
def list_patients(request: Request):
    _audit(request, "patients.list", {})
    return patient_store.list()


@router.post("/patients", response_model=PatientOut, status_code=201)
def create_patient(payload: PatientCreate, request: Request):
    record = patient_store.create(payload)
    _audit(request, "patients.create", {"id": record["id"]})
    return record


@router.get("/patients/{patient_id}", response_model=PatientOut)
def get_patient(patient_id: str, request: Request):
    record = patient_store.get(patient_id)
    if record is None:
        raise HTTPException(status_code=404, detail={"error": "patient_not_found", "id": patient_id})
    _audit(request, "patients.get", {"id": patient_id})
    return record


@router.put("/patients/{patient_id}", response_model=PatientOut)
def update_patient(patient_id: str, payload: PatientCreate, request: Request):
    record = patient_store.update(patient_id, payload)
    if record is None:
        raise HTTPException(status_code=404, detail={"error": "patient_not_found", "id": patient_id})
    _audit(request, "patients.update", {"id": patient_id})
    return record


@router.delete("/patients/{patient_id}", status_code=204)
def delete_patient(patient_id: str, request: Request):
    if not patient_store.delete(patient_id):
        raise HTTPException(status_code=404, detail={"error": "patient_not_found", "id": patient_id})
    _audit(request, "patients.delete", {"id": patient_id})
    return None
