"""Central Cardio Brain — mock multi-agent orchestrator.

This implements the *contract* described in Master Spec §4: task routing,
parallel agent invocation, evidence aggregation, contradiction detection and
a safety layer. It uses deterministic engines instead of an LLM so that the
whole flow can be tested offline.

Swapping in real LLM agents later means implementing the same `AgentResponse`
contract in `app/agents/llm_agents.py` and changing `settings.llm_engine`.
"""

from __future__ import annotations

from typing import Any

from app.agents.base import AgentResponse, Timer, evidence
from app.core.i18n import DISCLAIMER
from app.core.knowledge import KnowledgeBase
from app.engines import calculators as calc
from app.engines.differential import diagnose
from app.engines.ecg import analyse_ecg
from app.engines.interactions import check_interactions
from app.engines.triage import triage

TASK_TO_AGENTS = {
    "diagnosis": ["symptom", "diagnosis", "risk", "guidelines"],
    "symptoms": ["symptom", "emergency", "diagnosis"],
    "ecg": ["ecg", "arrhythmia", "emergency"],
    "drugs": ["drug", "interaction"],
    "interactions": ["interaction", "drug"],
    "risk": ["risk", "guidelines", "laboratory"],
    "emergency": ["emergency", "symptom"],
    "education": ["education"],
    "general": ["diagnosis", "guidelines"],
}


def _agent_symptom(payload: dict[str, Any]) -> AgentResponse:
    with Timer() as t:
        result = triage(payload.get("symptoms", []), payload.get("age"), payload.get("conditions"))
    return AgentResponse(
        agent="symptom-agent",
        task="symptom-analysis",
        content_en=result["advice_en"],
        content_fa=result["advice_fa"],
        confidence=0.7 if result["level"] in {"emergency", "urgent"} else 0.5,
        evidence=[
            evidence("CardioAI triage rules", f"{len(result['fired_rules'])} rule(s) fired", kind="rules")
        ],
        safety={
            "triage_level": result["level"],
            "requires_clinician": True,
            "emergency_notice": result["level"] == "emergency",
        },
        latency_ms=t.ms,
        data=result,
    )


def _agent_emergency(payload: dict[str, Any]) -> AgentResponse:
    triage_result = triage(payload.get("symptoms", []), payload.get("age"), payload.get("conditions"))
    is_emergency = triage_result["level"] == "emergency"
    with Timer() as t:
        pass
    return AgentResponse(
        agent="emergency-agent",
        task="emergency-screen",
        content_en="Emergency red flags detected — escalate immediately."
        if is_emergency
        else "No emergency red flag matched; continue evaluation and reassess if symptoms change.",
        content_fa="علامت هشدار اورژانسی شناسایی شد — فوراً ارجاع دهید."
        if is_emergency
        else "هیچ علامت هشدار اورژانسی مطابقت نداشت؛ ارزیابی را ادامه دهید و در صورت تغییر علائم بازبینی کنید.",
        confidence=0.8,
        confidence_type="rule-deterministic",
        evidence=[evidence("CardioAI emergency rules", "rule set v0.1", kind="rules")],
        safety={"requires_clinician": True, "emergency_notice": is_emergency},
        latency_ms=t.ms,
        data={"level": triage_result["level"], "fired_rules": triage_result["fired_rules"]},
    )


def _agent_diagnosis(kb: KnowledgeBase, payload: dict[str, Any]) -> AgentResponse:
    with Timer() as t:
        result = diagnose(
            kb,
            payload.get("symptoms", []),
            payload.get("age"),
            payload.get("sex"),
            payload.get("risk_factors"),
            payload.get("red_flags"),
            payload.get("duration_days"),
        )
    top = result["differential"][0] if result["differential"] else None
    if top:
        content_en = f"Leading hypothesis (heuristic): {top['name_en']} — confidence {top['heuristic_confidence']}% (uncalibrated)."
        content_fa = (
            f"فرضیه اصلی (ابتکاری): {top['name_fa']} — اطمینان {top['heuristic_confidence']}٪ (کالیبره‌نشده)."
        )
        conf = top["heuristic_confidence"] / 100
    else:
        content_en = "No candidate diagnosis matched the supplied symptoms."
        content_fa = "هیچ فرضیه تشخیصی با علائم ارائه‌شده مطابقت نداشت."
        conf = 0.0
    return AgentResponse(
        agent="diagnosis-agent",
        task="differential-diagnosis",
        content_en=content_en,
        content_fa=content_fa,
        confidence=conf,
        evidence=[
            evidence(
                "CardioAI disease knowledge base",
                f"{len(kb.diseases)} curated diseases",
                kind="knowledge-base",
            )
        ],
        safety={"requires_clinician": True, "not_a_diagnosis": True},
        latency_ms=t.ms,
        data=result,
    )


def _agent_ecg(payload: dict[str, Any]) -> AgentResponse:
    with Timer() as t:
        result = analyse_ecg(payload.get("ecg", {}))
    critical = result["status"] == "emergency-flag"
    return AgentResponse(
        agent="ecg-agent",
        task="ecg-analysis",
        content_en=result.get("next_steps_en", ""),
        content_fa=result.get("next_steps_fa", ""),
        confidence=result.get("confidence", 0.0),
        confidence_type="rule-based",
        evidence=[evidence("CardioAI ECG rules", "interval rules v0", kind="rules")],
        safety={"requires_clinician": True, "emergency_notice": critical, "validated_model": False},
        latency_ms=t.ms,
        data=result,
    )


def _agent_arrhythmia(payload: dict[str, Any]) -> AgentResponse:
    ecg = payload.get("ecg", {})
    with Timer() as t:
        result = analyse_ecg(ecg)
    rhythm_flags = [
        f["code"] for f in result.get("findings", []) if f["code"] in {"wide-qrs", "long-qt", "borderline-qt"}
    ]
    rhythm_flags += [r["code"] for r in result.get("rhythms", []) if r["code"] == "irregular"]
    return AgentResponse(
        agent="arrhythmia-agent",
        task="rhythm-screening",
        content_en=f"Rhythm findings: {', '.join(rhythm_flags) or 'none detected by rules'}.",
        content_fa=f"یافته‌های ریتم: {', '.join(rhythm_flags) or 'طبق قواعد چیزی یافت نشد'}.",
        confidence=result.get("confidence", 0.0) * 0.8,
        confidence_type="rule-based",
        evidence=[evidence("CardioAI ECG rules", "rhythm subset", kind="rules")],
        safety={"requires_clinician": True, "validated_model": False},
        latency_ms=t.ms,
        data={"rhythm_flags": rhythm_flags},
    )


def _agent_drug(kb: KnowledgeBase, payload: dict[str, Any]) -> AgentResponse:
    slugs = payload.get("drugs", [])
    found = [kb.drug_by_slug(s) for s in slugs]
    found = [f for f in found if f]
    with Timer() as t:
        high_alert = [d["generic_name"] for d in found if d.get("high_alert")]
    return AgentResponse(
        agent="drug-agent",
        task="pharmacology-review",
        content_en=f"{len(found)} drug(s) resolved; high-alert drugs: {', '.join(high_alert) if high_alert else 'none'}.",
        content_fa=f"{len(found)} دارو شناسایی شد؛ داروهای پرخطر: {', '.join(high_alert) if high_alert else 'ندارد'}.",
        confidence=0.95,
        confidence_type="rule-deterministic",
        evidence=[
            evidence("CardioAI drug knowledge base", f"{len(kb.drugs)} curated drugs", kind="knowledge-base")
        ],
        safety={"requires_clinician": True},
        latency_ms=t.ms,
        data={"resolved": [d["slug"] for d in found], "high_alert": high_alert},
    )


def _agent_interaction(kb: KnowledgeBase, payload: dict[str, Any]) -> AgentResponse:
    with Timer() as t:
        result = check_interactions(kb, payload.get("drugs", []))
    sev = result["max_severity"]
    return AgentResponse(
        agent="interaction-agent",
        task="drug-interaction-check",
        content_en=result["summary_en"],
        content_fa=result["summary_fa"],
        confidence=0.9 if result["interactions"] else 0.6,
        confidence_type="rule-deterministic" if result["interactions"] else "dataset-coverage-limited",
        evidence=[
            evidence(
                "CardioAI interaction dataset", f"{len(kb.interactions)} curated pairs", kind="knowledge-base"
            )
        ],
        safety={
            "requires_clinician": True,
            "contraindicated_pair": sev == "contraindicated",
            "emergency_notice": False,
        },
        latency_ms=t.ms,
        data=result,
    )


def _agent_risk(payload: dict[str, Any]) -> AgentResponse:
    key = payload.get("calculator")
    inputs = payload.get("inputs", {})
    with Timer() as t:
        fn = calc.REGISTRY.get(key or "")
        if fn is None:
            result = None
        else:
            try:
                result = fn(**inputs)
            except TypeError as exc:
                return AgentResponse(
                    agent="risk-agent",
                    task="risk-calculation",
                    content_en=f"Invalid calculator inputs: {exc}",
                    content_fa=f"ورودی محاسبه‌گر نامعتبر است: {exc}",
                    confidence=0.0,
                    safety={"requires_clinician": True},
                    latency_ms=t.ms,
                )
    if result is None:
        return AgentResponse(
            agent="risk-agent",
            task="risk-calculation",
            content_en="Unknown calculator.",
            content_fa="محاسبه‌گر ناشناخته است.",
            confidence=0.0,
            safety={"requires_clinician": True},
            latency_ms=t.ms,
        )
    return AgentResponse(
        agent="risk-agent",
        task="risk-calculation",
        content_en=result.interpretation,
        content_fa=result.interpretation_fa,
        confidence=0.95 if result.source_status == "standard-of-care" else 0.5,
        confidence_type="deterministic-formula"
        if result.source_status == "standard-of-care"
        else "demo-unvalidated",
        evidence=[evidence(result.source, result.display_score, result.source_url, kind="calculator")],
        safety={"requires_clinician": True, "validated": result.source_status == "standard-of-care"},
        latency_ms=t.ms,
        data=result.as_dict(),
    )


def _agent_guidelines(kb: KnowledgeBase, payload: dict[str, Any]) -> AgentResponse:
    with Timer() as t:
        topics = payload.get("diseases") or []
        refs: list[dict[str, Any]] = []
        for slug in topics:
            d = kb.disease_by_slug(slug)
            if d:
                for g in d.get("guidelines", []):
                    refs.append({"disease": slug, **g})
    return AgentResponse(
        agent="guidelines-agent",
        task="guideline-retrieval",
        content_en=f"{len(refs)} guideline reference(s) retrieved from the curated knowledge base.",
        content_fa=f"{len(refs)} ارجاع گایدلاین از پایگاه دانش بازیابی شد.",
        confidence=0.85,
        confidence_type="curated-reference",
        evidence=[evidence(r["source"], r.get("ref", ""), kind="guideline") for r in refs],
        safety={"requires_clinician": True, "check_current_version": True},
        latency_ms=t.ms,
        data={"references": refs},
    )


def _agent_laboratory(payload: dict[str, Any]) -> AgentResponse:
    labs = payload.get("labs", {})
    notes: list[str] = []
    notes_fa: list[str] = []
    trop = labs.get("troponin_ng_l")
    if trop is not None:
        elevated = trop > 14  # hs-cTnI sex-neutral demo cut-off — flagged
        notes.append(
            f"Troponin {trop} ng/L: {'elevated (verify sex-specific 99th percentile URL)' if elevated else 'below demo cut-off'}."
        )
        notes_fa.append(
            f"تروپونین {trop} نانوگرم/لیتر: {'بالا (مرجع ۹۹٪ جنسیت‌محور را بررسی کنید)' if elevated else 'زیر حد نمایشی'}."
        )
    bnp = labs.get("nt_probnp_pg_ml")
    if bnp is not None:
        notes.append(
            f"NT-proBNP {bnp} pg/mL: {'elevated — supports heart failure evaluation' if bnp > 300 else 'not elevated by demo cut-off'}."
        )
        notes_fa.append(
            f"NT-proBNP {bnp} پیکوگرم/میلی‌لیتر: {'بالا — به نفع ارزیابی نارسایی قلبی' if bnp > 300 else 'زیر حد نمایشی'}."
        )
    k = labs.get("potassium_mmol_l")
    if k is not None and (k < 3.5 or k > 5.0):
        notes.append(
            f"Potassium {k} mmol/L is abnormal — arrhythmia risk; correct before attributing rhythm changes to the heart."
        )
        notes_fa.append(
            f"پتاسیم {k} غیرطبیعی است — خطر آریتمی؛ پیش از انتساب تغییرات ریتم به قلب، اصلاح شود."
        )
    return AgentResponse(
        agent="laboratory-agent",
        task="lab-interpretation",
        content_en=" ".join(notes) or "No laboratory values supplied.",
        content_fa=" ".join(notes_fa) or "هیچ مقدار آزمایشگاهی ارائه نشد.",
        confidence=0.6,
        confidence_type="rule-threshold",
        evidence=[evidence("CardioAI laboratory thresholds", "demo cut-offs", kind="rules")],
        safety={"requires_clinician": True, "validated_model": False},
        data={"notes": notes},
    )


def _agent_education(kb: KnowledgeBase, payload: dict[str, Any]) -> AgentResponse:
    topic = payload.get("topic", "")
    disease = kb.disease_by_slug(topic)
    if disease:
        content_en = f"{disease['name_en']}: {disease['summary_en']}"
        content_fa = f"{disease['name_fa']}: {disease['summary_fa']}"
    else:
        content_en = "Education agent: pick a disease from the atlas to generate a lesson outline."
        content_fa = "عامل آموزش: برای ساخت طرح درس، یک بیماری را از اطلس انتخاب کنید."
    return AgentResponse(
        agent="education-agent",
        task="education",
        content_en=content_en,
        content_fa=content_fa,
        confidence=0.8,
        confidence_type="curated-content",
        evidence=[evidence("CardioAI knowledge base", topic or "n/a", kind="knowledge-base")],
        safety={"requires_clinician": False},
        data={"topic": topic},
    )


AGENT_IMPLS = {
    "symptom": lambda kb, p: _agent_symptom(p),
    "emergency": lambda kb, p: _agent_emergency(p),
    "diagnosis": lambda kb, p: _agent_diagnosis(kb, p),
    "ecg": lambda kb, p: _agent_ecg(p),
    "arrhythmia": lambda kb, p: _agent_arrhythmia(p),
    "drug": lambda kb, p: _agent_drug(kb, p),
    "interaction": lambda kb, p: _agent_interaction(kb, p),
    "risk": lambda kb, p: _agent_risk(p),
    "guidelines": lambda kb, p: _agent_guidelines(kb, p),
    "laboratory": lambda kb, p: _agent_laboratory(p),
    "education": lambda kb, p: _agent_education(kb, p),
}


def detect_contradictions(responses: list[AgentResponse]) -> list[dict[str, Any]]:
    contradictions: list[dict[str, Any]] = []
    emergency = next((r for r in responses if r.agent == "emergency-agent"), None)
    diagnosis = next((r for r in responses if r.agent == "diagnosis-agent"), None)
    if emergency and diagnosis:
        if emergency.safety.get("emergency_notice") and diagnosis.data and diagnosis.data.get("differential"):
            top = diagnosis.data["differential"][0]
            if top.get("category") not in {"acute-coronary-syndrome", "vascular-disease"}:
                contradictions.append(
                    {
                        "type": "triage-vs-differential",
                        "message_en": "Emergency triage fired but the leading differential is a non-acute category — treat the emergency escalation as dominant.",
                        "message_fa": "تریاژ اورژانسی فعال شد اما فرضیه اصلی از دسته حاد نیست — ارجاع اورژانسی اولویت دارد.",
                    }
                )
    if emergency and not emergency.safety.get("emergency_notice"):
        low_conf = [r.agent for r in responses if r.confidence < 0.4]
        if low_conf:
            contradictions.append(
                {
                    "type": "low-confidence-supporting-agents",
                    "message_en": f"Supporting agents returned low confidence ({', '.join(low_conf)}); overall confidence capped.",
                    "message_fa": f"عوامل پشتیبان اطمینان پایینی برگرداندند ({', '.join(low_conf)})؛ اطمینان کلی محدود شد.",
                }
            )
    return contradictions


def orchestrate(kb: KnowledgeBase, task: str, payload: dict[str, Any]) -> dict[str, Any]:
    agents = TASK_TO_AGENTS.get(task, TASK_TO_AGENTS["general"])
    responses: list[AgentResponse] = []
    for name in agents:
        impl = AGENT_IMPLS.get(name)
        if impl:
            try:
                responses.append(impl(kb, payload))
            except Exception as exc:  # never let one agent break the report
                responses.append(
                    AgentResponse(
                        agent=f"{name}-agent",
                        task=task,
                        content_en=f"Agent failed: {exc.__class__.__name__}",
                        content_fa=f"خطای عامل: {exc.__class__.__name__}",
                        confidence=0.0,
                        safety={"requires_clinician": True, "error": True},
                    )
                )

    contradictions = detect_contradictions(responses)
    emergency_flag = any(r.safety.get("emergency_notice") for r in responses)
    confidences = [r.confidence for r in responses if r.confidence > 0]
    overall = round(sum(confidences) / len(confidences), 2) if confidences else 0.0
    if contradictions:
        overall = round(overall * 0.8, 2)
    if emergency_flag:
        overall = max(overall, 0.75)

    return {
        "task": task,
        "routed_agents": agents,
        "engine": "mock-orchestrator",
        "llm_used": False,
        "confidence": overall,
        "confidence_type": "heuristic-uncalibrated",
        "emergency": emergency_flag,
        "contradictions": contradictions,
        "agents": [r.as_dict() for r in responses],
        "evidence": [e for r in responses for e in r.evidence],
        "disclaimer": DISCLAIMER,
        "limitations_en": (
            "Mock orchestrator: deterministic engines only, no LLM reasoning. "
            "Report generation for real conversations requires the production "
            "LLM stack described in the Master Spec §4.3."
        ),
        "limitations_fa": (
            "ارکستراتور نمایشی: فقط موتورهای قطعی، بدون استدلال مدل زبانی. "
            "تولید گزارش در محیط واقعی نیازمند ساختار LLM تولیدی است (بخش ۴.۳ سند جامع)."
        ),
    }
