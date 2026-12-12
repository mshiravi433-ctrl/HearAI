"""The CardioAI Medical Brain.

The brain answers a clinical question by combining three things that are each
individually insufficient:

1. **Retrieval** over the curated, version-controlled knowledge base
   (`app/ai/rag.py`) — this supplies *evidence* and *citations*.
2. **Deterministic engines** — triage rules, ECG interval analysis, interaction
   checking, calculators. These are auditable and never hallucinate.
3. **An LLM**, when and only when one is configured — used to *synthesise* an
   explanation over the retrieved passages, never as the source of facts.

Two execution modes, both labelled honestly in the response:

* `engine="llm"` — a provider was configured and answered. Citations still come
  from retrieval; the model is instructed to use only those sources.
* `engine="deterministic"` — no provider configured, or the provider failed.
  The answer is assembled *from the retrieved documents themselves*, with the
  safety layer's rules applied. Nothing is invented.

The second mode is a real feature, not a stub: it is the mode that runs on this
deployment, and it produces cited, useful, auditable answers.
"""

from __future__ import annotations

from typing import Any

from app.ai import medgemma, provider
from app.ai.rag import get_retriever
from app.agents.base import AgentResponse, Timer, evidence
from app.core.i18n import DISCLAIMER
from app.core.knowledge import KnowledgeBase
from app.engines.triage import triage

# --------------------------------------------------------------------- prompts

_SYSTEM = """You are the CardioAI medical brain, a decision-support assistant for
clinicians. You are NOT a doctor and you do not diagnose or prescribe.

Rules you must follow:
1. Use ONLY the numbered sources [S1], [S2], ... provided. If they do not answer
   the question, say so plainly — never fill the gap from memory.
2. Cite the source number for every factual claim, like [S1].
3. Flag any emergency finding first, before anything else.
4. State uncertainty and what clinical information is missing.
5. Never give a definitive diagnosis, a dose for a specific patient, or
   home-care advice that replaces emergency care.
6. Answer in {language_name}. Be concise and structured.

Answer as JSON with exactly these keys:
{{"answer": "markdown answer with [S#] citations",
  "emergency": true/false,
  "confidence": 0.0-1.0,
  "missing_information": ["..."],
  "caveats": ["..."]}}"""

_LANG_NAME = {"en": "English", "fa": "Persian (فارسی)"}


def _build_user_prompt(question: str, context: str, lang: str) -> str:
    return (
        f"Clinical question:\n{question}\n\n"
        f"Retrieved sources:\n{context or '(none found)'}\n\n"
        "Answer using only these sources."
    )


# ------------------------------------------------------------- deterministic mode


def _assemble_from_sources(
    question: str, hits: list[dict[str, Any]], lang: str
) -> dict[str, Any]:
    """Build an answer out of the retrieved documents themselves.

    This is what runs when no LLM is configured. It deliberately does not
    paraphrase into new claims: it presents the relevant curated passages, names
    them, and points to the full pages. That is honest — the user sees exactly
    what the knowledge base says, with links.
    """
    if not hits:
        return {
            "answer": (
                "هیچ منبعی در پایگاه دانش CardioAI برای این پرسش پیدا نشد."
                if lang == "fa"
                else "No source in the CardioAI knowledge base covers this question."
            ),
            "grounded": False,
            "sections": [],
        }

    lead = (
        "بر پایه منابع مدون CardioAI (بدون استفاده از مدل زبانی):"
        if lang == "fa"
        else "Grounded in the curated CardioAI knowledge base (no language model used):"
    )
    sections = []
    for n, h in enumerate(hits, 1):
        sections.append(
            {
                "source": n,
                "doc_id": h["doc_id"],
                "kind": h["kind"],
                "title": h["title"],
                "route": h["route"],
                "excerpt": h["snippet"],
                "relevance": h["relevance"],
            }
        )

    lines = [lead, ""]
    for s in sections:
        lines.append(f"**[S{s['source']}] {s['title']}** — `{s['kind']}`")
        lines.append(f"> {s['excerpt']}")
        lines.append("")
    body = "\n".join(lines).strip()

    return {"answer": body, "grounded": True, "sections": sections}


# ------------------------------------------------------------------ LLM mode


def _answer_with_llm(
    question: str, context: str, lang: str
) -> tuple[dict[str, Any] | None, provider.LLMResult]:
    language_name = _LANG_NAME.get(lang, "English")

    # MedGemma is a base model with its own documented sampling and its own
    # out-of-scope clause, so it gets its own prompt rather than the generic one.
    # The retrieval contract is identical either way: sources are supplied, and
    # the model may only explain them.
    if medgemma.is_medgemma():
        result = provider.complete(
            medgemma.build_messages(question, context, lang, language_name=language_name),
            json_mode=True,
            max_tokens=medgemma.MAX_NEW_TOKENS,
            extra_body={"top_k": medgemma.SAMPLING["top_k"]},
        )
    else:
        result = provider.complete(
            [
                {
                    "role": "system",
                    "content": _SYSTEM.format(language_name=language_name),
                },
                {"role": "user", "content": _build_user_prompt(question, context, lang)},
            ],
            json_mode=True,
        )
    if not result.ok:
        return None, result
    parsed = provider.parse_json_block(result.text)
    if not parsed or not parsed.get("answer"):
        return None, result
    return parsed, result


# ------------------------------------------------------------------- safety


def _safety_assessment(question: str, lang: str) -> dict[str, Any]:
    """Run the deterministic triage rules over the free-text question.

    The triage engine works on *structured symptom keys*, not prose, so this
    maps recognised phrases onto exactly those keys. It is a deliberately small
    and auditable lexicon: when a phrase does not match, triage cannot fire —
    which is why the response always tells the user that a normal triage result
    is not reassurance, rather than implying the question was cleared.
    """
    lowered = question.lower()
    keys: set[str] = set()
    for phrase, key in _PHRASE_TO_SYMPTOM:
        if phrase in lowered or phrase in question:
            keys.add(key)

    result = triage(sorted(keys), None, None)
    return {
        "triage_level": result["level"],
        "emergency": result["level"] == "emergency",
        "matched_signals": result.get("fired_rules", []),
        "symptoms_recognised": sorted(keys),
        "advice_en": result["advice_en"],
        "advice_fa": result["advice_fa"],
        "limitations_en": result.get("limitations_en", ""),
        "limitations_fa": result.get("limitations_fa", ""),
    }


#: Phrase -> structured symptom key understood by `engines/triage.py`.
#: Both languages, because users type in both.
_PHRASE_TO_SYMPTOM: list[tuple[str, str]] = [
    ("chest pain", "chest_pain"),
    ("درد قفسه", "chest_pain"),
    ("crushing", "chest_pain"),
    ("radiat", "radiating_pain"),
    ("انتشار", "radiating_pain"),
    ("to the arm", "radiating_pain"),
    ("to the jaw", "radiating_pain"),
    ("sweat", "diaphoresis"),
    ("تعریق", "diaphoresis"),
    ("عرق", "diaphoresis"),
    ("nausea", "nausea"),
    ("تهوع", "nausea"),
    ("shortness of breath", "dyspnoea"),
    ("breathless", "dyspnoea"),
    ("تنگی نفس", "dyspnoea"),
    ("syncope", "syncope"),
    ("fainted", "syncope"),
    ("passed out", "syncope"),
    ("غش", "syncope"),
    ("بی‌هوش", "syncope"),
    ("palpitation", "palpitations"),
    ("تپش قلب", "palpitations"),
    ("at rest", "rest_pain"),
    ("severe", "severe_pain"),
    ("شدید", "severe_pain"),
    ("orthopnoea", "orthopnoea"),
    ("orthopnea", "orthopnoea"),
    ("ارتوپنه", "orthopnoea"),
    ("at night", "pnd"),
    ("شبانه", "pnd"),
    ("swelling", "oedema"),
    ("oedema", "oedema"),
    ("edema", "oedema"),
    ("ادم", "oedema"),
    ("weight gain", "weight_gain"),
    ("افزایش وزن", "weight_gain"),
    ("exertion", "exertional"),
    ("فعالیت", "exertional"),
]


def answer(question: str, lang: str = "en", top_k: int | None = None) -> dict[str, Any]:
    """Answer a clinical question with citations, safety and honest provenance."""
    kb = get_kb_safe()
    retriever = get_retriever(kb)

    with Timer() as timer:
        hits = retriever.search(question, lang=lang, top_k=top_k)
        safety = _safety_assessment(question, lang)
        context = retriever.context_block(hits, lang=lang)

        llm_payload: dict[str, Any] | None = None
        llm_result: provider.LLMResult | None = None
        if hits:
            llm_payload, llm_result = _answer_with_llm(question, context, lang)

    used_llm = llm_payload is not None

    if used_llm:
        assembled = {
            "answer": llm_payload["answer"],
            "grounded": True,
            "sections": [
                {
                    "source": n,
                    "doc_id": h["doc_id"],
                    "kind": h["kind"],
                    "title": h["title"],
                    "route": h["route"],
                    "excerpt": h["snippet"],
                    "relevance": h["relevance"],
                }
                for n, h in enumerate(hits, 1)
            ],
        }
        confidence = float(llm_payload.get("confidence") or 0.6)
        confidence_type = "model-self-reported"
        missing = list(llm_payload.get("missing_information") or [])
        caveats = list(llm_payload.get("caveats") or [])
    else:
        assembled = _assemble_from_sources(question, hits, lang)
        # Confidence for retrieval-only answers is about *coverage*, not truth.
        top = hits[0]["relevance"] if hits else 0.0
        confidence = round(min(0.75, 0.35 + 0.4 * top), 2)
        confidence_type = "retrieval-coverage-uncalibrated"
        missing = (
            ["اطلاعات بالینی کافی ارائه نشده است."]
            if lang == "fa" and hits
            else ["Clinical details (age, vitals, history, labs) were not provided."]
            if hits
            else []
        )
        caveats = []

    citations = [
        {
            "n": n,
            "doc_id": h["doc_id"],
            "kind": h["kind"],
            "title": h["title"],
            "route": h["route"],
            "relevance": h["relevance"],
        }
        for n, h in enumerate(hits, 1)
    ]

    engine = "llm" if used_llm else "deterministic"
    fallback_reason = ""
    if not used_llm:
        if not hits:
            # Nothing was retrieved: that is the reason no answer exists, and it
            # is more useful to the caller than "no provider configured".
            fallback_reason = "no_retrieved_sources"
        elif not provider.ai_enabled():
            fallback_reason = "no_provider_configured"
        elif llm_result is not None and not llm_result.ok:
            fallback_reason = llm_result.error or "provider_failed"

    agent = AgentResponse(
        agent="medical-brain",
        task="clinical-question",
        content_en=assembled["answer"] if lang == "en" else "",
        content_fa=assembled["answer"] if lang == "fa" else "",
        confidence=confidence,
        confidence_type=confidence_type,
        evidence=[
            evidence(
                f"{h['kind']}:{h['title']}",
                f"relevance {h['relevance']:.2f}",
                kind=h["kind"],
            )
            for h in hits
        ],
        safety={
            "requires_clinician": True,
            "emergency": safety["emergency"],
            "triage_level": safety["triage_level"],
        },
        engine=engine,
        latency_ms=timer.ms,
    ).as_dict()

    return {
        **agent,
        "question": question,
        "language": lang,
        "answer_markdown": assembled["answer"],
        "grounded": bool(hits) and assembled.get("grounded", False),
        "citations": citations,
        "sources_used": len(citations),
        "safety": {
            **agent["safety"],
            "triage_level": safety["triage_level"],
            "emergency": safety["emergency"],
            "matched_signals": safety["matched_signals"],
            "symptoms_recognised": safety["symptoms_recognised"],
            "limitations_en": safety["limitations_en"],
            "limitations_fa": safety["limitations_fa"],
            "advice_en": safety["advice_en"],
            "advice_fa": safety["advice_fa"],
            "emergency_notice": safety["advice_en"] if safety["emergency"] else "",
        },
        "missing_information": missing,
        "caveats": caveats,
        "engine": engine,
        "fallback_reason": fallback_reason,
        "provider": (
            {"name": llm_result.provider, "model": llm_result.model}
            if used_llm and llm_result
            else None
        ),
        "limitations": [
            "Retrieval covers the project's curated corpus only, not full textbooks.",
            "Relevance scores measure lexical overlap, not clinical validity.",
            "Every output requires review by a qualified clinician.",
        ],
        "disclaimer": DISCLAIMER,
    }


def get_kb_safe() -> KnowledgeBase:
    from app.core.knowledge import get_kb

    return get_kb()
