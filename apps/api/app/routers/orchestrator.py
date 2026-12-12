"""Chat API — one endpoint for the whole product.

The web client calls `/chat` and renders the response. It does not choose an
agent, a model, a tool or a prompt; that is the brief's core requirement, and the
way to honour it in an API is to make the alternative unrepresentable — there is
no parameter for any of those things.

Two endpoints deserve comment:

* `POST /chat/stream` is server-sent events. It emits the plan *as it executes*
  rather than at the end, which is what makes the activity indicator honest: the
  client cannot display a step that has not been sent, and every step that is sent
  has already run.

* `POST /chat/feedback` writes a rating to a separate file. Feedback is how the
  brief's evaluation section gets real data, so it is a first-class endpoint
  rather than an afterthought — but it stores the rating, the intent and the
  specialty, never the question or the answer.
"""

from __future__ import annotations

import json
import time
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.core.config import settings
from app.orchestrator import chat as orchestrator
from app.orchestrator import models as model_registry
from app.orchestrator import router as router_mod
from app.orchestrator import safety, specialties, store, tools

router = APIRouter(tags=["orchestrator"])


def _audit(request: Request, action: str, detail: dict | None = None) -> None:
    log = getattr(request.app.state, "audit", None)
    if log is not None:
        log.record(action, detail or {})


# --------------------------------------------------------------------- schemas


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=20000)
    conversation_id: str | None = None
    language: str | None = Field(default=None, pattern="^(en|fa)$")
    patient_id: str | None = None
    #: A minimal, explicit clinical context. Not a full patient record: the chat
    #: sends exactly what the physician chose to attach, and the pipeline records
    #: that a sensitive request was made without logging its contents.
    patient_context: dict[str, Any] | None = None
    #: When false, the turn is not persisted. Used by the "private question" toggle.
    persist: bool = True


class ChatResponse(BaseModel):
    answer_markdown: str
    engine: str
    language: str
    conversation_id: str | None = None
    intent: dict[str, Any]
    plan: dict[str, Any]
    steps: list[dict[str, Any]]
    steps_ran: list[str]
    route: dict[str, Any]
    computed: dict[str, Any]
    citations: list[dict[str, Any]]
    external_evidence: list[dict[str, Any]] = []
    external_status: dict[str, Any] = {}
    abstained: bool
    safety: dict[str, Any]
    missing: list[str]
    clarify_en: str
    clarify_fa: str
    not_available: list[dict[str, str]]
    # The disease this turn named and its seven sections. `None` rather than an
    # empty list, because "no disease named" and "disease named but every section
    # empty" are different facts and the UI shows them differently.
    disease: dict[str, Any] | None = None
    dossier: dict[str, Any] | None = None
    dossier_route: dict[str, Any] | None = None
    model: dict[str, Any]
    latency_ms: int
    disclaimer: dict[str, str]
    note_en: str
    note_fa: str


class FeedbackRequest(BaseModel):
    conversation_id: str | None = None
    message_index: int | None = None
    rating: str = Field(pattern="^(helpful|not_helpful|unsafe|wrong)$")
    intent: str = ""
    specialty: str = ""
    engine: str = ""
    comment: str = Field(default="", max_length=1000)
    # Never accepted: `question` and `answer` are deliberately absent. A feedback
    # row must not become a shadow copy of the clinical record.


# ---------------------------------------------------------------------- routes


@router.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, request: Request):
    """One conversational turn. The whole product is behind this endpoint."""
    started = time.perf_counter()
    result = orchestrator.respond(
        payload.message,
        lang=payload.language,
        patient_context=payload.patient_context or (
            {"id": payload.patient_id} if payload.patient_id else None
        ),
        conversation_id=payload.conversation_id,
        persist=payload.persist,
    )
    _audit(
        request,
        "chat.turn",
        {
            "conversation_id": result.get("conversation_id"),
            "intent": result["intent"]["intent"],
            "specialty": result["intent"]["specialty"],
            "engine": result["engine"],
            "emergency": result["safety"]["emergency"],
            "steps_ran": result["steps_ran"],
            "latency_ms": int((time.perf_counter() - started) * 1000),
            # Deliberately no message text and no answer text.
        },
    )
    return result


@router.post("/chat/stream")
def chat_stream(payload: ChatRequest, request: Request):
    """Same turn, streamed as server-sent events.

    Event order is the plan order: `intent`, then one `step` per executed step,
    then `answer`, then `done`. A step event is only emitted after its work is
    finished, so a client that renders them is rendering facts.
    """

    def events():
        def emit(event: str, data: dict[str, Any]) -> str:
            return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

        result = orchestrator.respond(
            payload.message,
            lang=payload.language,
            patient_context=payload.patient_context or (
                {"id": payload.patient_id} if payload.patient_id else None
            ),
            conversation_id=payload.conversation_id,
            persist=payload.persist,
        )

        yield emit("intent", {
            "intent": result["intent"],
            "specialty": result["intent"]["specialty"],
            "route": result["route"],
            "emergency": result["safety"]["emergency"],
            "conversation_id": result.get("conversation_id"),
        })
        if result["safety"]["emergency"]:
            # Arrives before any synthesis, by design.
            yield emit("emergency", result["safety"])
        for step in result["steps"]:
            if step["ran"]:
                yield emit("step", step)
        yield emit("answer", {
            "answer_markdown": result["answer_markdown"],
            "computed": result["computed"],
            "citations": result["citations"],
            "not_available": result["not_available"],
            "missing": result["missing"],
            "clarify_en": result["clarify_en"],
            "clarify_fa": result["clarify_fa"],
            "engine": result["engine"],
            "latency_ms": result["latency_ms"],
        })
        yield emit("done", {"ok": True})

    _audit(request, "chat.stream", {"conversation_id": payload.conversation_id})
    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------- conversations


@router.get("/chat/conversations")
def list_conversations(request: Request):
    _audit(request, "chat.conversations.list", {})
    return {"conversations": store.conversation_store.list(), "storage": store.storage_facts()}


@router.post("/chat/conversations", status_code=201)
def create_conversation(request: Request, language: str = "en"):
    record = store.conversation_store.create(language=language)
    _audit(request, "chat.conversations.create", {"id": record["id"]})
    return record


@router.get("/chat/conversations/{conversation_id}")
def get_conversation(conversation_id: str, request: Request):
    record = store.conversation_store.get(conversation_id)
    if record is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "conversation_not_found", "id": conversation_id},
        )
    _audit(request, "chat.conversations.get", {"id": conversation_id})
    return record


@router.get("/chat/search")
def search_conversations(q: str, request: Request):
    _audit(request, "chat.search", {"query_length": len(q)})
    return {"query": q, "results": store.conversation_store.search(q)}


@router.delete("/chat/conversations/{conversation_id}")
def delete_conversation(conversation_id: str, request: Request):
    result = store.conversation_store.delete(conversation_id)
    if result is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "conversation_not_found", "id": conversation_id},
        )
    _audit(request, "chat.conversations.delete", {"id": conversation_id})
    return result


@router.get("/chat/conversations/{conversation_id}/export")
def export_conversation(conversation_id: str, request: Request):
    record = store.conversation_store.export(conversation_id)
    if record is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "conversation_not_found", "id": conversation_id},
        )
    _audit(request, "chat.conversations.export", {"id": conversation_id})
    return record


# -------------------------------------------------------------------- feedback


_FEEDBACK_FILE = settings.runtime_var_dir / "chat_feedback.jsonl"


@router.post("/chat/feedback", status_code=201)
def submit_feedback(payload: FeedbackRequest, request: Request):
    """Record a rating. Stores no question and no answer text."""
    _FEEDBACK_FILE.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "id": f"f_{uuid.uuid4().hex[:10]}",
        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        **payload.model_dump(),
    }
    with _FEEDBACK_FILE.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    _audit(request, "chat.feedback", {"rating": payload.rating})
    return record


@router.get("/chat/feedback/summary")
def feedback_summary():
    rows: list[dict[str, Any]] = []
    if _FEEDBACK_FILE.exists():
        for line in _FEEDBACK_FILE.read_text(encoding="utf-8").splitlines():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    counts: dict[str, int] = {}
    by_intent: dict[str, dict[str, int]] = {}
    for r in rows:
        counts[r["rating"]] = counts.get(r["rating"], 0) + 1
        intent = r.get("intent") or "unknown"
        by_intent.setdefault(intent, {}).setdefault(r["rating"], 0)
        by_intent[intent][r["rating"]] += 1
    return {
        "total": len(rows),
        "by_rating": counts,
        "by_intent": by_intent,
        "note_en": (
            "Ratings only. Questions and answers are not stored here, so this is a "
            "satisfaction signal, not a correctness measurement. Correctness needs a "
            "labelled evaluation set, which does not exist yet."
        ),
        "note_fa": (
            "فقط امتیازها ذخیره می‌شوند. متن پرسش و پاسخ اینجا نگه داشته نمی‌شود، پس این "
            "یک سیگنال رضایت است، نه سنجش درستی. درستی به مجموعهٔ ارزیابی برچسب‌خورده "
            "نیاز دارد که هنوز وجود ندارد."
        ),
    }


# ------------------------------------------------------------------ meta views


@router.get("/orchestrator/capabilities")
def capabilities(request: Request):
    _audit(request, "orchestrator.capabilities", {})
    return orchestrator.capabilities()


@router.get("/orchestrator/status")
def status(request: Request):
    """Everything an operator needs to understand why the system answers as it does."""
    _audit(request, "orchestrator.status", {})
    return {
        "routing": router_mod.status(),
        "models": model_registry.registry_summary(),
        "tools": tools.registry_summary(),
        "specialties": specialties.coverage(),
        "safety": safety.capabilities(),
        "storage": store.storage_facts(),
        "note_en": (
            "This endpoint is the honest inventory. Anything reported as unavailable "
            "here is unavailable everywhere in the product."
        ),
        "note_fa": (
            "این نقطهٔ پایانی فهرست صادقانهٔ توانایی‌ها است. هر چیزی که اینجا در دسترس "
            "نیست، در کل محصول در دسترس نیست."
        ),
    }


# -------------------------------------------------------------------- evidence


class EvidenceQuery(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    limit: int = Field(default=5, ge=1, le=20)
    sources: list[str] = Field(default_factory=lambda: ["europepmc", "pubmed"])


@router.post("/evidence/search")
def evidence_search(payload: EvidenceQuery):
    """Search PubMed / Europe PMC / ClinicalTrials.gov directly.

    No language model is in this path. A summary step that runs before the caller
    sees the records would be able to invent a trial, so the records are returned
    verbatim and any synthesis happens later and separately.
    """
    from app import evidence

    valid = set(evidence.SOURCES)
    chosen = tuple(s for s in payload.sources if s in valid) or ("europepmc", "pubmed")
    return evidence.search(payload.query, limit=payload.limit, sources=chosen)


@router.get("/evidence/health")
def evidence_health():
    """Which external sources are reachable from this deployment, right now."""
    from app import evidence

    return evidence.health()


@router.get("/evidence/drug-label")
def evidence_drug_label(name: str):
    from app import evidence

    try:
        records = evidence.drug_label(name)
    except evidence.EvidenceUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "error": "evidence_source_unavailable",
                "source": "openfda",
                "reason": str(exc),
                "note_en": "The label source is unreachable; no label text was retrieved.",
                "note_fa": "منبع برچسب در دسترس نیست؛ هیچ متنی بازیابی نشد.",
            },
        ) from exc
    return {"drug": name, "count": len(records), "records": [r.to_dict() for r in records]}
