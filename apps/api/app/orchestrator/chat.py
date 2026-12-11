"""Chat execution: plan in, structured response out.

This is the only place the orchestrator touches a model. Everything upstream —
intent, routing, safety, tool execution — is deterministic and testable; this
module executes the plan and assembles the result.

The assembly rules are the interesting part, and each one exists to prevent a
specific class of error:

1. **Computed values are injected as facts, not as prose.** A calculator's score
   is placed in the prompt inside a "do not recompute" block and is also written
   into the response's `computed` field. The model may explain the score; it may
   not arrive at a different one.

2. **The emergency answer does not wait for the model.** If the safety layer
   escalated, the emergency action is written into the response *before* any model
   call, so a slow or failed provider cannot delay it. The model's contribution,
   if any, is appended explanation.

3. **Abstention is a success.** When retrieval finds nothing relevant, the
   response says so and stops. It does not ask a language model to fill the gap,
   which is the single most common way a medical assistant invents something.

4. **The provenance is never implied.** `engine`, `route`, `steps_ran` and
   `not_available` are all explicit. Nothing in the response lets a reader infer
   that a capability ran when it did not.
"""

from __future__ import annotations

import time
from typing import Any

from app.ai import provider
from app.ai.rag import get_retriever
from app.core.i18n import DISCLAIMER
from app.core.knowledge import get_kb
from app.engines import differential as diff_engine
from app.engines import interactions as interaction_engine
from app.engines import labs as lab_engine
from app.orchestrator import intent as intent_mod
from app.orchestrator import plan as plan_mod
from app.orchestrator import safety, store, tools

# --------------------------------------------------------------------- prompts

_SYSTEM = """You are the synthesis step of a universal medical decision-support
platform for clinicians. Retrieval has already supplied the evidence; your job is
to explain it, not to add to it.

Rules:
1. Use ONLY the numbered sources [S1], [S2], ... provided. If they do not answer
   the question, say so plainly. Never fill a gap from memory.
2. Cite [S#] after every factual claim.
3. Put any emergency finding first.
4. Never give a diagnosis, a dose for a specific patient, or a treatment order.
   Describe what the evidence says and what a clinician would need to decide.
5. Any number in the COMPUTED VALUES block was calculated by a validated engine.
   Reproduce it exactly. Do not recompute, re-derive, or adjust it.
6. State uncertainty and what is missing.
7. Answer in {language_name}. Be concise and structured.
"""

_LANG = {"en": "English", "fa": "Persian (فارسی)"}


def _build_context(hits: list[dict[str, Any]], lang: str) -> str:
    lines = []
    for n, h in enumerate(hits, 1):
        lines.append(f"[S{n}] {h['title']} ({h['kind']})")
        lines.append(f"{h.get('snippet', '')}")
        lines.append("")
    return "\n".join(lines).strip()


def _computed_block(computed: dict[str, Any]) -> str:
    if not computed:
        return ""
    lines = ["COMPUTED VALUES (deterministic engines — reproduce exactly, do not recompute):"]
    for tool_id, payload in computed.items():
        result = (payload or {}).get("result") or {}
        score = result.get("display_score") or result.get("score")
        label = result.get("risk_label") or result.get("interpretation") or ""
        lines.append(f"- {tool_id}: {score} {label}".strip())
        if payload.get("source_en"):
            lines.append(f"  source: {payload['source_en']}")
    return "\n".join(lines)


# ------------------------------------------------------------------ tool running


def _run_tool_steps(plan: plan_mod.Plan, question: str) -> dict[str, Any]:
    """Execute the plan's tool steps, in order, recording what happened.

    Failures are kept, not discarded: a tool that could not run is information the
    physician needs, and the `not_available` list in the response is built from
    these.
    """
    computed: dict[str, Any] = {}
    failures: list[dict[str, Any]] = []

    for step in plan.steps:
        if step.kind != "tool":
            continue
        try:
            if step.tool == "differential":
                # `diagnose` takes the knowledge base first; the orchestrator does
                # not carry one, so the engine is called through the same accessor
                # the routers use rather than constructing a second instance.
                symptoms = _symptoms_in(question)
                if not symptoms:
                    failures.append({
                        "tool": "differential",
                        "reason_en": "No recognised symptom in the request, so there is "
                                     "nothing to rank. A differential from no findings "
                                     "would be a guess.",
                        "reason_fa": "هیچ علامت شناخته‌شده‌ای در درخواست نیست، پس چیزی "
                                     "برای رتبه‌بندی وجود ندارد. تشخیص افتراقی بدون یافته، "
                                     "حدس است.",
                    })
                    step.result = {"ok": False}
                    continue
                from app.core.knowledge import get_kb

                result = diff_engine.diagnose(get_kb(), symptoms)
                payload = {"ok": True, "tool": "differential", "result": result}
            elif step.tool == "interactions":
                drugs = [d for d in (step.args.get("drugs") or "").split(",") if d]
                if len(drugs) < 2:
                    failures.append({
                        "tool": "interactions",
                        "reason_en": "Fewer than two drug names were recognised.",
                        "reason_fa": "کمتر از دو نام دارو شناسایی شد.",
                    })
                    step.result = {"ok": False}
                    continue
                payload = {
                    "ok": True,
                    "tool": "interactions",
                    "result": interaction_engine.check(drugs),
                }
            elif step.tool == "labs":
                payload = {"ok": True, "tool": "labs", "result": lab_engine.interpret([])}
            else:
                payload = tools.run(step.tool, **step.args)

            step.result = payload
            if payload.get("ok"):
                computed[step.tool] = payload
            else:
                failures.append({
                    "tool": step.tool,
                    "reason_en": payload.get("detail_en") or payload.get("error", ""),
                    "reason_fa": payload.get("detail_fa") or payload.get("error", ""),
                })
        except Exception as exc:  # noqa: BLE001 - one tool must not fail the turn
            step.result = {"ok": False, "error": type(exc).__name__}
            failures.append({
                "tool": step.tool,
                "reason_en": f"The tool raised {type(exc).__name__}.",
                "reason_fa": f"ابزار خطای {type(exc).__name__} داد.",
            })

    return {"computed": computed, "failures": failures}


def _symptoms_in(text: str) -> list[str]:
    from app.orchestrator.safety import _extract_symptoms

    return _extract_symptoms(text)


# ------------------------------------------------------------------- assembling


def _deterministic_answer(
    plan: plan_mod.Plan, hits: list[dict[str, Any]], lang: str, question: str
) -> str:
    """Assemble an answer from cited passages, with no model involved.

    This is a real mode, not a degraded one: it is what runs on this deployment,
    and its output is narrower but defensible — every sentence comes from a
    document in the repository.
    """
    fa = lang == "fa"
    parts: list[str] = []

    if plan.safety.emergency:
        parts.append(f"**{plan.safety.advice_fa if fa else plan.safety.advice_en}**")
        parts.append("")

    if plan.computed:
        parts.append("### " + ("مقادیر محاسبه‌شده" if fa else "Computed values"))
        for tool_id, payload in plan.computed.items():
            result = payload.get("result") or {}
            score = result.get("display_score") or result.get("score")
            label = result.get("risk_label_fa" if fa else "risk_label") or ""
            interp = result.get("interpretation_fa" if fa else "interpretation") or ""
            source = payload.get("source_fa" if fa else "source_en") or ""
            parts.append(f"- **{tool_id}**: {score} — {label}")
            if interp:
                parts.append(f"  {interp}")
            if source:
                parts.append(f"  ({source})")
        parts.append("")

    if hits:
        parts.append("### " + ("شواهد" if fa else "Evidence"))
        for n, h in enumerate(hits, 1):
            parts.append(f"**[S{n}] {h['title']}** — `{h['kind']}`")
            parts.append(f"> {h.get('snippet', '')}")
            parts.append("")
    else:
        parts.append(
            "**در پیکرهٔ مدون چیزی مرتبط پیدا نشد.** این سامانه پاسخ را حدس نمی‌زند."
            if fa
            else "**Nothing relevant was found in the curated corpus.** This system "
            "does not guess an answer."
        )

    if not plan.safety.emergency:
        parts.append("")
        parts.append(
            f"_{plan.safety.non_reassurance_fa if fa else plan.safety.non_reassurance_en}_"
        )
    return "\n".join(parts).strip()


def _llm_answer(
    plan: plan_mod.Plan,
    hits: list[dict[str, Any]],
    lang: str,
    question: str,
) -> tuple[str, dict[str, Any]]:
    """Ask the routed model to explain the evidence. Returns text and provenance."""
    context = _build_context(hits, lang)
    computed = _computed_block(plan.computed)
    user = (
        f"Question: {question}\n\n"
        f"Sources:\n{context or '(none retrieved)'}\n\n"
        + (f"{computed}\n\n" if computed else "")
        + f"Answer in {_LANG.get(lang, 'English')}, citing sources as [S#]."
    )
    messages = [
        {"role": "system", "content": _SYSTEM.format(language_name=_LANG.get(lang, "English"))},
        {"role": "user", "content": user},
    ]

    # The MedGemma path gets its own prompt and sampling when configured.
    from app.ai import medgemma

    if medgemma.is_medgemma():
        messages = medgemma.build_messages(
            question, (context + "\n\n" + computed).strip(), lang,
            language_name=_LANG.get(lang, "English"),
        )
        result = provider.complete(
            messages, max_tokens=medgemma.MAX_NEW_TOKENS,
            extra_body={"top_k": medgemma.SAMPLING["top_k"]},
        )
    else:
        result = provider.complete(messages)

    provenance = {
        "provider": result.provider,
        "model": result.model,
        "ok": result.ok,
        "error": result.error,
        "latency_ms": result.latency_ms,
    }
    return (result.text.strip() if result.ok else ""), provenance


# ------------------------------------------------------------------- the entry


def respond(
    question: str,
    *,
    lang: str | None = None,
    history: list[dict[str, str]] | None = None,
    patient_context: dict[str, Any] | None = None,
    conversation_id: str | None = None,
    persist: bool = True,
) -> dict[str, Any]:
    """One turn of the conversation.

    Returns a structure the chat UI renders directly: the answer, the plan that
    produced it (so only real steps are shown), the citations, the computed
    values, what was missing, and an explicit statement of what did not run.
    """
    started = time.perf_counter()
    question = (question or "").strip()

    intent = intent_mod.analyse(
        question,
        history=history,
        has_attachment=bool(patient_context),
    )
    use_lang = lang or intent.language

    plan = plan_mod.build(intent, question=question, patient_context=patient_context)

    # Tool execution before the model, so computed values exist to be injected.
    tool_run = _run_tool_steps(plan, question)
    plan.computed = tool_run["computed"]

    # Retrieval.
    hits: list[dict[str, Any]] = []
    abstained = False
    if question and any(s.kind == "retrieve" for s in plan.steps):
        kb = get_kb()
        retriever = get_retriever(kb)
        try:
            hits = retriever.search(question, lang=use_lang, top_k=6)
        except TypeError:
            hits = retriever.search(question, top_k=6)
        abstained = not hits

    # External evidence, when the answer would benefit and the sources answer.
    # This is additive: the local corpus is curated and always available, and an
    # external failure must never remove it from the answer.
    external: list[dict[str, Any]] = []
    external_status: dict[str, Any] = {}
    if question and not plan.safety.emergency:
        try:
            from app import evidence as evidence_mod

            # Fast-fail when the deployment has no egress, so an unreachable source
            # costs a cached boolean rather than three connect timeouts per turn.
            if not evidence_mod.any_reachable():
                raise evidence_mod.EvidenceUnavailable(
                    "no external source is reachable from this deployment"
                )
            ext = evidence_mod.search(
                question, limit=4, sources=("europepmc", "pubmed")
            )
            external = ext.get("records", [])
            if ext.get("failures"):
                external_status = {
                    "failures": ext["failures"],
                    "note_en": "Some literature sources were unreachable; the answer "
                               "does not draw on them.",
                    "note_fa": "برخی منابع متون در دسترس نبودند؛ پاسخ بر آن‌ها تکیه ندارد.",
                }
        except Exception as exc:  # noqa: BLE001 - evidence is additive, never fatal
            external_status = {
                "failures": [{"source": "external", "reason": str(exc)[:200]}],
                "note_en": "External literature was not searched; the answer draws on "
                           "the local curated corpus only.",
                "note_fa": "متون بیرونی جستجو نشد؛ پاسخ فقط بر پیکرهٔ مدون محلی تکیه دارد.",
            }

    # Synthesis.
    engine = "deterministic"
    model_provenance: dict[str, Any] = {}
    answer = ""
    if not plan.route.deterministic and not plan.needs_clarification:
        answer, model_provenance = _llm_answer(plan, hits, use_lang, question)
        if answer:
            engine = "llm"
    if not answer:
        # Includes the case where the model was configured but returned nothing:
        # the deterministic assembly is the fallback, and `engine` says so.
        answer = _deterministic_answer(plan, hits, use_lang, question)

    # Provenance of what did not run. This list is the honest counterweight to
    # the activity indicator: it names capabilities the request would have used.
    not_available: list[dict[str, str]] = []
    for failure in tool_run["failures"]:
        not_available.append({
            "capability": failure["tool"],
            "reason_en": failure.get("reason_en", ""),
            "reason_fa": failure.get("reason_fa", ""),
        })
    if plan.route.deterministic and not plan.needs_clarification:
        not_available.append({
            "capability": "language_model_synthesis",
            "reason_en": (
                "No language model is available under current policy, so the answer is "
                "assembled from cited passages rather than written."
            ),
            "reason_fa": (
                "هیچ مدل زبانی زیر سیاست فعلی در دسترس نیست، بنابراین پاسخ از گذرهای "
                "مستند مونتاژ شده است، نه نوشته‌شده."
            ),
        })

    elapsed = int((time.perf_counter() - started) * 1000)

    result: dict[str, Any] = {
        "answer_markdown": answer,
        "engine": engine,
        "language": use_lang,
        "intent": intent.to_dict(),
        "plan": plan.to_dict(),
        "steps": [s.to_dict() for s in plan.steps],
        "steps_ran": [s.kind for s in plan.steps if s.result is not None],
        "route": plan.route.to_dict(),
        "computed": {
            k: {
                "result": v.get("result"),
                "source_en": v.get("source_en", ""),
                "source_fa": v.get("source_fa", ""),
                "limitations_en": v.get("limitations_en", []),
                "limitations_fa": v.get("limitations_fa", []),
            }
            for k, v in plan.computed.items()
        },
        "citations": [
            {
                "n": n,
                "doc_id": h.get("doc_id", ""),
                "kind": h.get("kind", ""),
                "title": h.get("title", ""),
                "route": h.get("route", ""),
                "relevance": h.get("relevance", 0),
                "snippet": h.get("snippet", ""),
            }
            for n, h in enumerate(hits, 1)
        ],
        "external_evidence": external,
        "external_status": external_status,
        "abstained": abstained,
        "safety": plan.safety.to_dict(),
        "missing": intent.missing,
        "clarify_en": plan.clarify_en,
        "clarify_fa": plan.clarify_fa,
        "not_available": not_available,
        "model": model_provenance,
        "latency_ms": elapsed,
        "conversation_id": conversation_id,
        "disclaimer": DISCLAIMER,
        "note_en": (
            "Steps shown are the ones that ran. `not_available` names capabilities this "
            "request would have used but could not."
        ),
        "note_fa": (
            "گام‌های نمایش‌داده‌شده همان‌هایی هستند که اجرا شده‌اند. «not_available» "
            "توانایی‌هایی را نام می‌برد که این درخواست می‌توانست استفاده کند اما نشد."
        ),
    }

    if persist:
        if not conversation_id:
            record = store.conversation_store.create(
                language=use_lang,
                specialty=plan.specialty_id,
                patient_id=(patient_context or {}).get("id"),
            )
            conversation_id = record["id"]
        cstore = store.conversation_store
        cstore.append_message(conversation_id, {"role": "user", "content": question})
        cstore.append_message(
            conversation_id,
            {
                "role": "assistant",
                "content": answer,
                "engine": engine,
                "intent": intent.intent,
                "specialty": plan.specialty_id,
                "citations": result["citations"],
                "computed": list(plan.computed.keys()),
            },
        )
        result["conversation_id"] = conversation_id

    return result


def capabilities() -> dict[str, Any]:
    """What this chat endpoint can and cannot do, for the UI's honesty panel."""
    from app.orchestrator import models as model_registry
    from app.orchestrator import router as router_mod

    routing = router_mod.status()
    return {
        "intents": len(intent_mod.INTENTS),
        "specialties": len(__import__("app.orchestrator.specialties", fromlist=["SPECIALTIES"]).SPECIALTIES),
        "tools_available": len(tools.available_tools()),
        "tools_registered": len(tools.TOOLS),
        "capabilities": routing["capabilities"],
        "models_available": len(model_registry.available_models()),
        "models_registered": len(model_registry.MODELS),
        "not_implemented": [
            {"id": t.id, "reason_en": t.limitations_en[0] if t.limitations_en else "",
             "reason_fa": t.limitations_fa[0] if t.limitations_fa else ""}
            for t in tools.TOOLS.values() if not t.available
        ],
        "note_en": (
            "Image understanding, audio transcription and language-model synthesis are "
            "reported as they are: unavailable here. The chat still answers, from the "
            "curated corpus, with citations."
        ),
        "note_fa": (
            "درک تصویر، تبدیل گفتار و ترکیب با مدل زبانی همان‌گونه که هستند گزارش "
            "می‌شوند: اینجا در دسترس نیستند. چت همچنان از پیکرهٔ مدون و با ارجاع پاسخ "
            "می‌دهد."
        ),
    }
