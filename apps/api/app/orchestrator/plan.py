"""The task planner.

Given an intent, decide what actually runs. This is where "multi-agent" stops
being a diagram and becomes ordered work.

The plan is a list of steps, each with a kind, so the UI can show only the agents
that *really ran* — the brief forbids fake agent activity, and a fixed cast of
"agents" appearing on every turn would be exactly that. A plain question produces
two steps; a case with a calculable score produces five, and the difference is
visible.

The rule that shapes everything: **a tool result is a fact, not context.** When
the CHA₂DS₂-VASc score is computed, the number handed to the synthesis step is the
number the engine returned, and the prompt instructs the model not to recompute
it. This is the single largest reduction in hallucinated clinical content
available to a system like this, and it only works if the planner is the one that
decides to call the tool rather than hoping the model does.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.orchestrator import intent as intent_mod
from app.orchestrator import router, safety, specialties, tools

# ------------------------------------------------------------------------ steps

#: Step kinds, in the order they usually appear.
STEP_KINDS = (
    "safety",       # triage / red-flag assessment   (always first)
    "route",        # model selection                (always second)
    "retrieve",     # evidence from the corpus       (when a corpus question)
    "tool",         # a deterministic computation    (when inputs allow)
    "clarify",      # ask one question before answering
    "synthesise",   # the language-model step        (last, or absent)
    "assemble",     # deterministic assembly          (when no model)
)


@dataclass
class Step:
    kind: str
    label_en: str
    label_fa: str
    #: Tool id for `tool` steps.
    tool: str = ""
    #: Arguments already extracted from the message, for `tool` steps.
    args: dict[str, Any] = field(default_factory=dict)
    #: Why this step is in the plan. Shown in the activity indicator.
    why_en: str = ""
    why_fa: str = ""
    #: Result, filled during execution.
    result: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "label_en": self.label_en,
            "label_fa": self.label_fa,
            "tool": self.tool,
            "why_en": self.why_en,
            "why_fa": self.why_fa,
            "ran": self.result is not None,
            "ok": bool(self.result and self.result.get("ok", True)),
        }


@dataclass
class Plan:
    intent: intent_mod.Intent
    safety: safety.SafetyAssessment
    route: router.RouteDecision
    steps: list[Step] = field(default_factory=list)
    #: The specialty whose framing the answer uses.
    specialty_id: str = "general-medicine"
    #: Tools that produced values the answer must use verbatim.
    computed: dict[str, Any] = field(default_factory=dict)
    #: A single clarification question, when one is essential.
    clarify_en: str = ""
    clarify_fa: str = ""

    @property
    def needs_clarification(self) -> bool:
        return bool(self.clarify_en)

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent": self.intent.to_dict(),
            "safety": self.safety.to_dict(),
            "route": self.route.to_dict(),
            "specialty": self.specialty_id,
            "steps": [s.to_dict() for s in self.steps],
            "computed": self.computed,
            "clarify_en": self.clarify_en,
            "clarify_fa": self.clarify_fa,
        }


# ------------------------------------------------------- argument extraction


_NUM = r"(\d+(?:\.\d+)?)"


def _extract_age(text: str) -> int | None:
    m = re.search(rf"\b{_NUM}[- ]?(?:year|yr)s?[- ]?old\b", text, re.I)
    if m:
        return int(float(m.group(1)))
    m = re.search(rf"\bage\s*[:\s]\s*{_NUM}\b", text, re.I)
    if m:
        return int(float(m.group(1)))
    m = re.search(rf"\b{_NUM}\s*(?:ساله|سال)\b", text)
    if m:
        return int(float(m.group(1)))
    return None


def _extract_sex(text: str) -> str | None:
    lowered = text.lower()
    if re.search(r"\b(female|woman|girl)\b", lowered) or "زن" in text or "مؤنث" in text:
        return "female"
    if re.search(r"\b(male|man|boy)\b", lowered) or "مرد" in text or "مذکر" in text:
        return "male"
    return None


def _extract_bp(text: str) -> tuple[float, float] | None:
    m = re.search(rf"\b{_NUM}\s*/\s*{_NUM}\b", text)
    if m:
        return float(m.group(1)), float(m.group(2))
    return None


def _extract_weight_height(text: str) -> tuple[float | None, float | None]:
    w = re.search(rf"\b{_NUM}\s*kg\b", text, re.I)
    h = re.search(rf"\b{_NUM}\s*cm\b", text, re.I)
    return (float(w.group(1)) if w else None, float(h.group(1)) if h else None)


def _extract_creatinine(text: str) -> float | None:
    m = re.search(rf"\bcreatinine\s*(?:of|:|=)?\s*{_NUM}\s*(?:mg/dl|mg per dl)?", text, re.I)
    if m:
        return float(m.group(1))
    m = re.search(rf"\b{_NUM}\s*mg/dl\b", text, re.I)
    return float(m.group(1)) if m else None


#: Which calculator an intent most plausibly wants, by score name in the text.
_SCORE_NAMES: tuple[tuple[str, str], ...] = (
    ("cha2ds2-vasc", r"cha\s*2\s*ds\s*2\s*[- ]?vasc|cha2ds2"),
    ("cha2ds2-va", r"cha\s*2\s*ds\s*2\s*[- ]?va\b"),
    ("has-bled", r"has[- ]?bled"),
    ("heart", r"\bheart score\b"),
    ("grace", r"\bgrace\b"),
    ("timi-nstemi", r"\btimi\b"),
    ("wells-pe", r"\bwells\b"),
    ("h2fpef", r"h\s*2\s*fpef|h2fpef"),
    ("ascvd", r"\bascvd\b"),
    ("egfr", r"\begfr\b|\bckd[- ]epi\b"),
    ("bmi", r"\bbmi\b|body mass index"),
)


def _named_score(text: str) -> str | None:
    lowered = text.lower()
    for score_id, pattern in _SCORE_NAMES:
        if re.search(pattern, lowered):
            return score_id
    return None


# ------------------------------------------------------------- plan building


def build(
    intent: intent_mod.Intent,
    *,
    question: str,
    patient_context: dict[str, Any] | None = None,
    policy: router.Policy | None = None,
) -> Plan:
    """Turn an intent into an ordered, executable plan."""

    assessment = safety.assess(question, patient_context=patient_context)
    sensitive = bool(patient_context and patient_context.get("id"))
    decision = router.route(
        task="reasoning",
        sensitive=sensitive,
        policy=policy,
    )

    plan = Plan(intent=intent, safety=assessment, route=decision, specialty_id=intent.specialty_id)

    # 1. Safety is always first, and its result is already computed.
    plan.steps.append(
        Step(
            kind="safety",
            label_en="Triage and red flags",
            label_fa="سه‌تایی و علائم خطر",
            why_en="Runs before anything else so an emergency is never delayed.",
            why_fa="پیش از هر چیز اجرا می‌شود تا اورژانس هرگز به تأخیر نیفتد.",
            result=assessment.to_dict(),
        )
    )

    # 2. Routing.
    plan.steps.append(
        Step(
            kind="route",
            label_en="Model routing",
            label_fa="مسیریابی مدل",
            why_en=decision.reason_en,
            why_fa=decision.reason_fa,
            result=decision.to_dict(),
        )
    )

    # 3. Clarification: only when a tool cannot run without an input, and only
    #    one question. Asking three things at once in a clinical setting wastes
    #    the physician's turn.
    if intent.intent in {"risk", "dose"} and intent.missing:
        plan.clarify_en = _clarify_for(intent, "en")
        plan.clarify_fa = _clarify_for(intent, "fa")
        plan.steps.append(
            Step(
                kind="clarify",
                label_en="Clarification needed",
                label_fa="نیاز به روشن‌سازی",
                why_en=f"Missing: {', '.join(intent.missing)}",
                why_fa=f"کمبود: {', '.join(intent.missing)}",
            )
        )

    # 4. Tool execution. This is the part that makes the answer defensible.
    tool_steps = _plan_tools(intent, question, patient_context)
    plan.steps.extend(tool_steps)

    # 5. Retrieval always. It is in-process BM25 over a local corpus, so it costs
    #    a millisecond or two, and the alternative — deciding per intent that some
    #    answers "don't need" sources — is how an uncited number ends up on screen.
    #    A computed score is more useful next to the guideline text it comes from.
    plan.steps.append(
        Step(
            kind="retrieve",
            label_en="Evidence retrieval",
            label_fa="بازیابی شواهد",
            why_en="Cited passages from the curated corpus.",
            why_fa="گذرهای مستند از پیکرهٔ مدون.",
        )
    )

    # 6. Synthesis or deterministic assembly.
    plan.steps.append(
        Step(
            kind="synthesise" if not decision.deterministic else "assemble",
            label_en="Response synthesis" if not decision.deterministic else "Deterministic assembly",
            label_fa="ترکیب پاسخ" if not decision.deterministic else "مونتاژ قطعی",
            why_en=(
                f"{decision.model_name} writes the explanation over retrieved evidence."
                if not decision.deterministic
                else "No language model: the answer is assembled from cited passages."
            ),
            why_fa=(
                f"{decision.model_name} توضیح را روی شواهد بازیابی‌شده می‌نویسد."
                if not decision.deterministic
                else "بدون مدل زبانی: پاسخ از گذرهای مستند مونتاژ می‌شود."
            ),
        )
    )

    return plan


def _clarify_for(intent: intent_mod.Intent, lang: str) -> str:
    first = intent.missing[0] if intent.missing else ""
    if lang == "fa":
        return {
            "calculable_inputs": "برای محاسبه، سن، جنس و یافته‌های بالینی مرتبط را بفرمایید.",
            "drug": "نام دقیق دارو را بفرمایید.",
            "age or renal function": "سن و عملکرد کلیه (کراتینین یا eGFR) را بفرمایید.",
            "drug_list": "فهرست کامل داروهای فعلی را بفرمایید.",
            "laboratory_values": "مقادیر آزمایشگاهی با واحد را بفرمایید.",
            "measured_intervals_or_tracing": "فواصل اندازه‌گیری‌شده (PR، QRS، QT) یا نرخ را بفرمایید.",
        }.get(first, "برای پاسخ دقیق‌تر، جزئیات بالینی بیشتری لازم است.")
    return {
        "calculable_inputs": "To compute this I need age, sex, and the relevant clinical findings.",
        "drug": "Which drug exactly?",
        "age or renal function": "What are the patient's age and renal function (creatinine or eGFR)?",
        "drug_list": "Please give the full current medication list.",
        "laboratory_values": "Please give the laboratory values with their units.",
        "measured_intervals_or_tracing": "Please give the measured intervals (PR, QRS, QT) or the rate.",
    }.get(first, "I need a little more clinical detail to answer precisely.")


def _plan_tools(
    intent: intent_mod.Intent, question: str, patient_context: dict[str, Any] | None
) -> list[Step]:
    """Decide which tools to run, and with what arguments.

    A tool is only planned when its inputs are actually present. Planning a step
    that will fail with "bad arguments" wastes a turn and, worse, makes the
    activity indicator show work that did not happen.
    """
    steps: list[Step] = []
    ctx = patient_context or {}

    age = _extract_age(question) or ctx.get("age")
    sex = _extract_sex(question) or ctx.get("sex")
    bp = _extract_bp(question)

    # Named score → run exactly that instrument if its inputs are available.
    named = _named_score(question)
    if named and age and sex:
        args = _args_for(named, question, int(age), str(sex), bp, ctx)
        if args:
            tool = tools.get(named)
            steps.append(
                Step(
                    kind="tool",
                    label_en=tool.name_en if tool else named,
                    label_fa=tool.name_fa if tool else named,
                    tool=named,
                    args=args,
                    why_en="You named this instrument and the inputs are present.",
                    why_fa="این ابزار را نام بردید و ورودی‌ها موجودند.",
                )
            )

    # eGFR is a dependency for almost every dose question, so it is planned
    # whenever a creatinine is available rather than waiting to be asked.
    creat = _extract_creatinine(question) or ctx.get("creatinine")
    if creat and age and sex and intent.intent in {"dose", "drug", "risk", "case"}:
        if named != "egfr":
            steps.append(
                Step(
                    kind="tool",
                    label_en="eGFR (CKD-EPI 2021)",
                    label_fa="eGFR (CKD-EPI 2021)",
                    tool="egfr",
                    args={"creatinine_mg_dl": float(creat), "age": int(age), "sex": str(sex)},
                    why_en="Renal function changes the answer to a dosing question.",
                    why_fa="عملکرد کلیه پاسخ یک پرسش دوز را تغییر می‌دهد.",
                )
            )

    # BMI when both weight and height are given.
    weight, height = _extract_weight_height(question)
    if weight and height:
        steps.append(
            Step(
                kind="tool",
                label_en="Body mass index",
                label_fa="شاخص تودهٔ بدنی",
                tool="bmi",
                args={"weight_kg": weight, "height_cm": height},
                why_en="Both weight and height were supplied.",
                why_fa="هم وزن و هم قد داده شده‌اند.",
            )
        )

    # Interactions: planned when the message names two or more drugs.
    drugs = intent_mod._names_a_drug(question)
    if len(drugs) >= 2 or intent.intent == "interaction":
        steps.append(
            Step(
                kind="tool",
                label_en="Drug interaction check",
                label_fa="بررسی تداخل دارویی",
                tool="interactions",
                args={"drugs": ",".join(dict.fromkeys(drugs))},
                why_en=f"{len(set(drugs))} drug names found in the request.",
                why_fa=f"{len(set(drugs))} نام دارو در درخواست یافت شد.",
            )
        )

    # Laboratory interpretation. Planned whenever the message actually contains
    # a laboratory value; until now the tool existed, was offered as a candidate
    # for `lab` intent, and never received a step, so it could not run at all.
    if intent.intent in {"lab"} or _has_lab_values(question):
        steps.append(
            Step(
                kind="tool",
                label_en="Laboratory interpretation",
                label_fa="تفسیر آزمایشگاه",
                tool="labs",
                args={"lang": intent.language},
                why_en="The message contains laboratory values to interpret.",
                why_fa="پیام مقادیر آزمایشگاهی برای تفسیر دارد.",
            )
        )

    # Differential for case-shaped questions.
    if intent.intent in {"differential", "case"}:
        steps.append(
            Step(
                kind="tool",
                label_en="Differential diagnosis",
                label_fa="تشخیص افتراقی",
                tool="differential",
                args={"symptoms": intent.modified_symptoms if hasattr(intent, "modified_symptoms") else []},
                why_en="The request describes a presentation rather than naming a disease.",
                why_fa="درخواست یک تظاهر را توصیف می‌کند، نه یک بیماری را.",
            )
        )

    return steps



def _has_lab_values(question: str) -> bool:
    """True when the message carries at least one analysable laboratory value."""
    try:
        from app.orchestrator.extract import extract

        return bool(extract(question).labs)
    except Exception:  # noqa: BLE001 - planning must never fail a turn
        return False


def _args_for(
    calc_id: str,
    question: str,
    age: int,
    sex: str,
    bp: tuple[float, float] | None,
    ctx: dict[str, Any],
) -> dict[str, Any]:
    """Build arguments for a specifically named instrument.

    Only the inputs actually present are passed; the engine's own validation is
    what decides whether the set is sufficient. Inventing a default here would be
    exactly the "never invent missing values" failure the brief forbids.
    """
    lowered = question.lower()
    if calc_id in {"cha2ds2-vasc", "cha2ds2-va"}:
        args: dict[str, Any] = {
            "age": age,
            "sex": sex,
            "chf": bool(re.search(r"heart failure|chf|hfref|hfpef|نارسایی قلب", lowered)),
            "hypertension": bool(re.search(r"hypertension|\bhtn\b|فشار خون بالا", lowered)),
            "diabetes": bool(re.search(r"diabet|دیابت", lowered)),
            "stroke_tia": bool(re.search(r"stroke|tia|سکته", lowered)),
            "vascular_disease": bool(re.search(r"vascular disease|pad|mi\b|infarct", lowered)),
        }
        return args
    if calc_id == "has-bled":
        return {
            "age": age,
            "hypertension": bool(re.search(r"hypertension|\bhtn\b", lowered)),
            "abnormal_renal": bool(re.search(r"renal|creatinine|dialysis", lowered)),
            "abnormal_liver": bool(re.search(r"liver|hepatic|cirrhosis", lowered)),
            "stroke": bool(re.search(r"stroke|tia", lowered)),
            "bleeding": bool(re.search(r"bleed|haemorrhage|hemorrhage", lowered)),
            "labile_inr": bool(re.search(r"labile inr|inr", lowered)),
            "elderly": age > 65,
            "drugs": bool(re.search(r"antiplatelet|nsaid|aspirin", lowered)),
            "alcohol": bool(re.search(r"alcohol", lowered)),
        }
    if calc_id == "bmi":
        return {}
    if calc_id == "egfr":
        return {}
    return {"age": age, "sex": sex} if calc_id in {"ascvd"} else {}


# ------------------------------------------------------------------- catalogue


def step_catalogue() -> dict[str, Any]:
    return {
        "kinds": list(STEP_KINDS),
        "note_en": (
            "A plan is built per request. The activity indicator shows only the steps "
            "that actually ran, which is why a plain question and a case analysis look "
            "different in the interface."
        ),
        "note_fa": (
            "برای هر درخواست یک نقشهٔ اجرا ساخته می‌شود. نشانگر فعالیت فقط گام‌هایی را "
            "نشان می‌دهد که واقعاً اجرا شده‌اند؛ به همین دلیل یک پرسش ساده و یک تحلیل "
            "مورد بالینی در رابط کاربری متفاوت دیده می‌شوند."
        ),
    }
