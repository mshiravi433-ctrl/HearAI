"""Multi-agent orchestration API (mock/sandbox engine)."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.agents.orchestrator import orchestrate
from app.core.knowledge import get_kb
from app.models.schemas import AgentRequest

router = APIRouter(tags=["agents"])


@router.get("/agents")
def list_agents() -> dict:
    return {
        "agents": [
            {"name": "Cardio Brain", "role": "orchestration"},
            {"name": "Symptom Agent", "role": "symptom analysis & triage"},
            {"name": "Emergency Agent", "role": "red-flag escalation"},
            {"name": "Diagnosis Agent", "role": "differential hypothesis list"},
            {"name": "ECG Agent", "role": "interval rules"},
            {"name": "Arrhythmia Agent", "role": "rhythm screening rules"},
            {"name": "Drug Agent", "role": "pharmacology lookup"},
            {"name": "Interaction Agent", "role": "drug–drug interaction check"},
            {"name": "Risk Agent", "role": "deterministic calculators"},
            {"name": "Guidelines Agent", "role": "curated guideline references"},
            {"name": "Laboratory Agent", "role": "lab threshold interpretation"},
            {"name": "Education Agent", "role": "learning content"},
        ],
        "engine": "mock-orchestrator",
        "llm_used": False,
        "note": "Deterministic mock implementation of the 18-agent contract; no external LLM is called.",
    }


@router.post("/agents/consult")
def consult(req: AgentRequest, request: Request) -> dict:
    payload = req.model_dump(exclude_none=True)
    result = orchestrate(get_kb(), req.task, payload)
    audit = getattr(request.app.state, "audit", None)
    if audit is not None:
        audit.record("agents.consult", {"task": req.task, "agents": result["routed_agents"]})
    return result
