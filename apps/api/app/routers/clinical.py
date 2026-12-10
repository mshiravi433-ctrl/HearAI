"""Clinical engines API: calculators, interactions, triage, differential, ECG."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app.core.i18n import DISCLAIMER
from app.core.knowledge import get_kb
from app.engines import calculators
from app.engines.differential import diagnose
from app.engines.ecg import analyse_ecg
from app.engines.interactions import check_interactions
from app.engines.triage import triage
from app.models.schemas import (
    DiagnosisRequest,
    ECGRequest,
    InteractionCheckRequest,
    TriageRequest,
)

router = APIRouter(tags=["clinical"])


def _audit(request: Request, action: str, detail: dict[str, Any] | None = None) -> None:
    log = getattr(request.app.state, "audit", None)
    if log is not None:
        log.record(action, detail or {})


@router.get("/calculators")
def list_calculators() -> dict[str, Any]:
    kb = get_kb()
    if kb.calculators:
        return {"count": len(kb.calculators), "items": kb.calculators}
    # Fallback: derive from registry metadata
    items = []
    for key in calculators.REGISTRY:
        items.append({"key": key})
    return {"count": len(items), "items": items}


@router.post("/calculators/{key}")
def run_calculator(key: str, inputs: dict[str, Any], request: Request) -> dict[str, Any]:
    fn = calculators.REGISTRY.get(key)
    if fn is None:
        raise HTTPException(status_code=404, detail={"error": "calculator_not_found", "key": key})
    try:
        result = fn(**inputs)
    except TypeError as exc:
        raise HTTPException(
            status_code=422,
            detail={"error": "invalid_inputs", "message": str(exc)},
        ) from exc
    _audit(request, "calculators.run", {"key": key})
    payload = result.as_dict()
    payload["disclaimer"] = DISCLAIMER
    payload["note"] = (
        "Calculators are decision aids only; the score alone is not a diagnosis or a "
        "treatment authorisation. See Master Spec §5.3."
    )
    return payload


@router.post("/interactions/check")
def interactions_check(req: InteractionCheckRequest, request: Request) -> dict[str, Any]:
    kb = get_kb()
    result = check_interactions(kb, req.drugs)
    _audit(request, "interactions.check", {"drugs": req.drugs, "count": len(result["interactions"])})
    result["disclaimer"] = DISCLAIMER
    return result


@router.post("/triage")
def triage_endpoint(req: TriageRequest, request: Request) -> dict[str, Any]:
    result = triage(req.symptoms, req.age, req.conditions)
    _audit(request, "triage.run", {"level": result["level"]})
    result["disclaimer"] = DISCLAIMER
    return result


@router.post("/diagnosis/differential")
def differential_endpoint(req: DiagnosisRequest, request: Request) -> dict[str, Any]:
    kb = get_kb()
    result = diagnose(
        kb,
        req.symptoms,
        req.age,
        req.sex,
        req.risk_factors,
        req.red_flags,
        req.duration_days,
    )
    _audit(request, "diagnosis.differential", {"symptoms": req.symptoms})
    result["disclaimer_global"] = DISCLAIMER
    return result


@router.post("/ecg/analyse")
def ecg_endpoint(req: ECGRequest, request: Request) -> dict[str, Any]:
    result = analyse_ecg(req.model_dump(exclude_none=True))
    _audit(request, "ecg.analyse", {"status": result.get("status")})
    result["disclaimer_global"] = DISCLAIMER
    return result
