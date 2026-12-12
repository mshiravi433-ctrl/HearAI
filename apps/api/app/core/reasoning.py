"""Structured clinical reasoning pipeline.

This module does not diagnose. It assembles a reasoning trace a clinician can
audit, in the order a clinician actually reasons, and it is explicit at every
step about what it does not know.

    data quality -> problem representation -> syndrome -> differential
    -> aetiology -> evidence -> risk -> investigations -> treatment -> follow-up

Two design commitments shape everything below.

FIRST: the pipeline is an orchestrator, not a new brain. `diagnose()` already
produces the differential with per-candidate supporting and conflicting
evidence. The knowledge graph already knows what causes a disease and what it
causes. The calculators already encode validated scores. This module pulls those
together and never re-implements them, so there is one place where the
differential logic lives and one place where the graph lives, and fixing either
fixes every caller.

SECOND: absence of data is a finding, not a blank. "Do not assume missing = normal"
is the brief's requirement and it is met here by carrying an explicit
`missing_information` list through every stage, and by refusing to compute a
risk score whose inputs are absent. A CHA2DS2-VA score computed from a guessed
age would be worse than no score at all, because it would look authoritative.

The pipeline also refuses to emit a treatment plan from the reasoning engine.
It surfaces treatments the knowledge base records for the leading hypothesis,
each with its source document and class where available, and states plainly that
this is educational content requiring prescriber review. Nothing here writes an
order.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.core.knowledge import KnowledgeBase
from app.core.knowledge_graph import KnowledgeGraph, get_graph
from app.engines.differential import diagnose

# ----------------------------------------------------------------------------
# Symptom aliases. The differential engine already normalises a set of these;
# this module adds the phrases people actually type, so "shortness of breath"
# and "dyspnea" and "breathlessness" all land on the same canonical key.
# ----------------------------------------------------------------------------

INPUT_ALIASES: dict[str, str] = {
    "shortness of breath": "dyspnoea",
    "short of breath": "dyspnoea",
    "breathless": "dyspnoea",
    "breathlessness": "dyspnoea",
    "sob": "dyspnoea",
    "dyspnea": "dyspnoea",
    "chest tightness": "chest_pain",
    "chest pressure": "chest_pain",
    "chest discomfort": "chest_pain",
    "crushing chest pain": "chest_pain",
    "palpitations": "palpitations",
    "racing heart": "palpitations",
    "fainting": "syncope",
    "passed out": "syncope",
    "blackout": "syncope",
    "loss of consciousness": "syncope",
    "swollen legs": "oedema",
    "leg swelling": "oedema",
    "ankle swelling": "oedema",
    "edema": "oedema",
    "fatigue": "fatigue",
    "tiredness": "fatigue",
    "dizziness": "dizziness",
    "lightheadedness": "dizziness",
    "sweating": "diaphoresis",
    "sweaty": "diaphoresis",
    "nausea": "nausea",
    "vomiting": "vomiting",
    "cough": "cough",
    "wheeze": "wheeze",
    "high blood pressure": "hypertension",
    "hypertension": "hypertension",
    "diabetes": "diabetes",
    "smoker": "smoking",
    "smoking": "smoking",
    "high cholesterol": "hyperlipidaemia",
    "hyperlipidemia": "hyperlipidaemia",
    "family history": "family_history",
}

# ----------------------------------------------------------------------------
# Syndrome framing. Derived from the disease category, which is curated data,
# rather than from a second hand-written table that could drift out of sync.
# ----------------------------------------------------------------------------

CATEGORY_SYNDROME: dict[str, dict[str, str]] = {
    "acute-coronary-syndrome": {
        "en": "Acute coronary syndrome",
        "fa": "سندرم حاد کرونری",
        "framing_en": "A time-critical presentation in which myocardial ischaemia must be confirmed or excluded within minutes, not days.",
        "framing_fa": "یک تظاهر وابسته به زمان که در آن ایسکمی میوکارد باید در عرض دقیقه تأیید یا رد شود، نه روز.",
    },
    "heart-failure": {
        "en": "Heart failure syndrome",
        "fa": "سندرم نارسایی قلب",
        "framing_en": "A congestion/hypoperfusion syndrome. The diagnostic question is not only whether it is heart failure, but which phenotype drives it.",
        "framing_fa": "سندرم احتقان/کاهش خون‌رسانی. پرسش تشخیصی فقط این نیست که نارسایی قلب هست یا نه، بلکه این است که کدام فنوتیپ آن را می‌راند.",
    },
    "arrhythmia": {
        "en": "Arrhythmia / conduction disorder",
        "fa": "آریتمی / اختلال هدایت",
        "framing_en": "A rhythm or conduction disorder. The immediate question is haemodynamic stability, followed by mechanism and duration.",
        "framing_fa": "اختلال ریتم یا هدایت. پرسش فوری پایداری همودینامیک است و سپس مکانیسم و مدت.",
    },
    "valvular-heart-disease": {
        "en": "Valvular heart disease",
        "fa": "بیماری دریچه‌ای قلب",
        "framing_en": "A structural valve lesion. Severity, symptoms and ventricular response together decide timing, not severity alone.",
        "framing_fa": "ضایعه ساختاری دریچه. شدت، علائم و پاسخ بطن با هم زمان‌بندی را تعیین می‌کنند، نه شدت به‌تنها.",
    },
    "cardiomyopathy": {
        "en": "Cardiomyopathy",
        "fa": "کاردیومیوپاتی",
        "framing_en": "A myocardial disorder with structural or functional abnormality. Phenotype and family history guide the aetiological search.",
        "framing_fa": "اختلال میوکارد با ناهنجاری ساختاری یا عملکردی. فنوتیپ و سابقه خانوادگی جست‌وجوی علت‌شناسی را هدایت می‌کنند.",
    },
    "vascular-disease": {
        "en": "Acute vascular syndrome",
        "fa": "سندرم حاد عروقی",
        "framing_en": "A vascular emergency in which the diagnosis itself carries mortality, so the investigation must not delay definitive management.",
        "framing_fa": "اورژانس عروقی که خود تشخیص مرگ‌ومیر دارد، بنابراین بررسی نباید درمان قطعی را به تأخیر بیندازد.",
    },
    "pericardial-disease": {
        "en": "Pericardial syndrome",
        "fa": "سندرم پریکارد",
        "framing_en": "Pericardial inflammation or effusion. The immediate question is whether tamponade physiology is present.",
        "framing_fa": "التهاب یا افیوژن پریکارد. پرسش فوری وجود فیزیولوژی تامپوناد است.",
    },
    "pulmonary-vascular-disease": {
        "en": "Pulmonary vascular syndrome",
        "fa": "سندرم عروق ریوی",
        "framing_en": "A pulmonary vascular occlusion or hypertension process. Pre-test probability determines whether imaging is the next step.",
        "framing_fa": "انسداد یا فشار بالای عروق ریوی. احتمال پیش‌آزمون تعیین می‌کند که تصویربرداری گام بعدی است یا نه.",
    },
}

# ----------------------------------------------------------------------------
# Validated scores and the inputs each one actually needs. If an input is
# missing the score is not computed. This is the core of "missing is not normal".
# ----------------------------------------------------------------------------

SCORE_REQUIREMENTS: dict[str, dict[str, Any]] = {
    "cha2ds2-va": {
        "label": {"en": "CHA2DS2-VA (stroke risk in AF)", "fa": "CHA2DS2-VA (خطر سکته در AF)"},
        "requires": ["age", "sex"],
        "applies_to_categories": ["arrhythmia"],
        "why": {
            "en": "Used to decide whether anticoagulation is indicated in atrial fibrillation.",
            "fa": "برای تصمیم درباره ضدانعقاد در فیبریلاسیون دهلیزی استفاده می‌شود.",
        },
    },
    "has-bled": {
        "label": {"en": "HAS-BLED (bleeding risk)", "fa": "HAS-BLED (خطر خونریزی)"},
        "requires": ["age"],
        "applies_to_categories": ["arrhythmia"],
        "why": {
            "en": "Used alongside stroke risk to identify modifiable bleeding risk factors.",
            "fa": "در کنار خطر سکته برای شناسایی عوامل خطر خونریزی قابل اصلاح استفاده می‌شود.",
        },
    },
    "heart": {
        "label": {"en": "HEART score (chest pain)", "fa": "امتیاز HEART (درد قفسه سینه)"},
        "requires": ["age"],
        "applies_to_categories": ["acute-coronary-syndrome"],
        "why": {
            "en": "Stratifies short-term risk in undifferentiated chest pain.",
            "fa": "خطر کوتاه‌مدت در درد قفسه سینه را طبقه‌بندی می‌کند.",
        },
    },
    "wells-pe": {
        "label": {"en": "Wells score (pulmonary embolism)", "fa": "امتیاز Wells (آمبولی ریه)"},
        "requires": [],
        "applies_to_categories": ["pulmonary-vascular-disease"],
        "why": {
            "en": "Estimates pre-test probability of pulmonary embolism.",
            "fa": "احتمال پیش‌آزمون آمبولی ریه را برآورد می‌کند.",
        },
    },
    "h2fpef": {
        "label": {"en": "H2FPEF (HFpEF probability)", "fa": "H2FPEF (احتمال HFpEF)"},
        "requires": ["age"],
        "applies_to_categories": ["heart-failure"],
        "why": {
            "en": "Estimates the probability that heart failure is due to a preserved ejection fraction.",
            "fa": "احتمال اینکه نارسایی قلب با کسر جهشی حفظ‌شده باشد را برآورد می‌کند.",
        },
    },
}

# ----------------------------------------------------------------------------
# Data quality rules. Each rule is a statement about the input that changes how
# much weight the rest of the pipeline deserves.
# ----------------------------------------------------------------------------

ACUITY_CATEGORIES = {
    "acute-coronary-syndrome",
    "vascular-disease",
    "pulmonary-vascular-disease",
    "pericardial-disease",
}
CHRONIC_CATEGORIES = {"heart-failure", "cardiomyopathy", "valvular-heart-disease"}


def canonicalise(items: list[str]) -> list[str]:
    out: list[str] = []
    for raw in items:
        key = re.sub(r"[\s\-_]+", " ", raw.strip().lower())
        key = INPUT_ALIASES.get(key, key.replace(" ", "_"))
        if key and key not in out:
            out.append(key)
    return out


@dataclass
class Stage:
    """One step of the reasoning trace."""

    key: str
    label: dict[str, str]
    status: str  # complete | partial | missing | not_applicable
    summary_en: str
    summary_fa: str
    items: list[dict[str, Any]] = field(default_factory=list)
    caveat_en: str = ""
    caveat_fa: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "status": self.status,
            "summary_en": self.summary_en,
            "summary_fa": self.summary_fa,
            "items": self.items,
            "caveat_en": self.caveat_en,
            "caveat_fa": self.caveat_fa,
        }


class ReasoningPipeline:
    def __init__(self, kb: KnowledgeBase, graph: KnowledgeGraph | None = None):
        self.kb = kb
        self.graph = graph or get_graph()

    # ----------------------------------------------------------- stage 1

    def _data_quality(
        self,
        symptoms: list[str],
        age: int | None,
        sex: str | None,
        risk_factors: list[str],
        duration_days: int | None,
        vitals: dict[str, Any] | None,
    ) -> Stage:
        items: list[dict[str, Any]] = []
        cautions: list[str] = []
        cautions_fa: list[str] = []

        if len(symptoms) < 2:
            cautions.append(
                "Fewer than two symptoms entered. The differential is led by the one symptom "
                "present and will over-represent diagnoses whose presentation it matches loosely."
            )
            cautions_fa.append(
                "کمتر از دو علامت وارد شده است. تشخیص افتراقی با همان یک علامت هدایت می‌شود و "
                "تشخیص‌هایی را که به‌طور سطحی با آن تطبیق دارند بیش از حد نشان می‌دهد."
            )
        if age is None:
            cautions.append(
                "Age not provided. Age-dependent prior adjustments were skipped and no "
                "age-dependent score was computed."
            )
            cautions_fa.append(
                "سن وارد نشده است. تنظیمات پیشین وابسته به سن انجام نشد و هیچ امتیاز وابسته به سن محاسبه نشد."
            )
        if sex is None:
            cautions.append(
                "Sex not provided. Sex-specific priors and scores were not applied."
            )
            cautions_fa.append("جنسیت وارد نشده است. پیشین‌ها و امتیازهای وابسته به جنسیت اعمال نشد.")
        if duration_days is None:
            cautions.append(
                "Symptom duration not provided. The pipeline cannot separate an acute from a "
                "chronic presentation, and will not guess."
            )
            cautions_fa.append(
                "مدت علائم وارد نشده است. خط لوله نمی‌تواند تظاهر حاد را از مزمن جدا کند و حدس هم نمی‌زند."
            )
        critical_vitals = {"sbp", "hr", "spo2", "rr", "temp"}
        if not vitals:
            cautions.append(
                "No vital signs recorded. Haemodynamic stability — the first question in any "
                "acute cardiac presentation — has not been assessed by this input."
            )
            cautions_fa.append(
                "هیچ علامت حیاتی ثبت نشده است. پایداری همودینامیک — نخستین پرسش در هر تظاهر قلبی حاد — "
                "با این ورودی بررسی نشده است."
            )
        else:
            missing_vitals = [v for v in critical_vitals if v not in vitals]
            if missing_vitals:
                cautions.append(
                    f"Vital signs missing: {', '.join(sorted(missing_vitals))}. These are not assumed normal."
                )
                cautions_fa.append(
                    f"علائم حیاتی غایب: {', '.join(sorted(missing_vitals))}. فرض نمی‌شود که طبیعی باشند."
                )

        completeness = (
            int(age is not None)
            + int(sex is not None)
            + int(duration_days is not None)
            + int(bool(vitals))
            + int(len(symptoms) >= 2)
            + int(bool(risk_factors))
        )
        status = "complete" if completeness >= 5 else ("partial" if completeness >= 3 else "missing")

        items.append(
            {
                "field": "symptom_count",
                "value": len(symptoms),
                "present": True,
            }
        )
        for name, value in (
            ("age", age),
            ("sex", sex),
            ("duration_days", duration_days),
            ("risk_factors", risk_factors or None),
            ("vitals", vitals or None),
        ):
            items.append({"field": name, "value": value, "present": value is not None})

        return Stage(
            key="data_quality",
            label={"en": "Data quality", "fa": "کیفیت داده"},
            status=status,
            summary_en=(
                f"{completeness} of 6 core data elements present. "
                + ("No material gaps." if not cautions else f"{len(cautions)} gap(s) below change the confidence of everything that follows.")
            ),
            summary_fa=(
                f"{completeness} از ۶ عنصر داده اصلی موجود است. "
                + ("شکاف مهمی نیست." if not cautions else f"{len(cautions)} شکاف، اطمینان همه مراحل بعدی را تغییر می‌دهد.")
            ),
            items=items,
            caveat_en=" ".join(cautions),
            caveat_fa=" ".join(cautions_fa),
        )

    # ----------------------------------------------------------- stage 2

    def _problem_representation(
        self,
        present: list[str],
        age: int | None,
        sex: str | None,
        risk_factors: list[str],
        duration_days: int | None,
        differential: list[dict[str, Any]],
    ) -> Stage:
        age_band = "unknown age"
        if age is not None:
            if age < 18:
                age_band = "paediatric"
            elif age < 40:
                age_band = "young adult"
            elif age < 65:
                age_band = "middle-aged"
            else:
                age_band = "older adult"

        course = "unspecified time course"
        if duration_days is not None:
            if duration_days <= 1:
                course = "hyperacute (≤24 h)"
            elif duration_days <= 7:
                course = "acute (≤1 week)"
            elif duration_days <= 42:
                course = "subacute (≤6 weeks)"
            else:
                course = "chronic (>6 weeks)"

        top_category = differential[0]["category"] if differential else None
        syndrome_hint = CATEGORY_SYNDROME.get(top_category or "", {}).get("en", "")

        sentence_en = (
            f"{age_band.capitalize()}"
            + (f" {sex}" if sex else "")
            + f" with {course} of {', '.join(s.replace('_', ' ') for s in present[:6])}"
            + (f"; risk factors: {', '.join(risk_factors)}" if risk_factors else "; no risk factors entered")
            + (f". Leading syndrome category: {syndrome_hint}" if syndrome_hint else ".")
        )
        sentence_fa = (
            f"{'بزرگسال' if age is None or age >= 18 else 'کودک'}"
            + (f" {sex}" if sex else "")
            + f" با سیر {course} از {', '.join(s.replace('_', ' ') for s in present[:6])}"
            + (f"؛ عوامل خطر: {', '.join(risk_factors)}" if risk_factors else "؛ عامل خطری وارد نشده")
            + "."
        )

        return Stage(
            key="problem_representation",
            label={"en": "Problem representation", "fa": "بازنمایی مسئله"},
            status="complete" if age is not None and duration_days is not None else "partial",
            summary_en=sentence_en,
            summary_fa=sentence_fa,
            items=[
                {"field": "age_band", "value": age_band},
                {"field": "time_course", "value": course},
                {"field": "symptoms", "value": present},
                {"field": "risk_factors", "value": risk_factors},
            ],
            caveat_en="A problem representation built from an incomplete history is a hypothesis about the patient, not a description of them.",
            caveat_fa="بازنمایی مسئله‌ای که از شرح حال ناقص ساخته شود، فرضیه‌ای درباره بیمار است، نه توصیف او.",
        )

    # ----------------------------------------------------------- stage 3

    def _syndrome(self, differential: list[dict[str, Any]]) -> Stage:
        if not differential:
            return Stage(
                key="syndrome",
                label={"en": "Syndrome", "fa": "سندرم"},
                status="missing",
                summary_en="No syndrome could be framed: no symptom matched the knowledge base.",
                summary_fa="هیچ سندرمی قاب‌بندی نشد: هیچ علامتی با پایگاه دانش تطبیق نیافت.",
            )

        categories: list[str] = []
        for candidate in differential:
            if candidate["category"] not in categories:
                categories.append(candidate["category"])

        primary = CATEGORY_SYNDROME.get(categories[0], {})
        items = [
            {
                "category": category,
                "label_en": CATEGORY_SYNDROME.get(category, {}).get("en", category),
                "label_fa": CATEGORY_SYNDROME.get(category, {}).get("fa", category),
                "framing_en": CATEGORY_SYNDROME.get(category, {}).get("framing_en", ""),
                "framing_fa": CATEGORY_SYNDROME.get(category, {}).get("framing_fa", ""),
            }
            for category in categories
        ]

        return Stage(
            key="syndrome",
            label={"en": "Syndrome", "fa": "سندرم"},
            status="complete",
            summary_en=primary.get("en", categories[0]),
            summary_fa=primary.get("fa", categories[0]),
            items=items,
            caveat_en=(
                primary.get("framing_en", "")
                + " The syndrome is a frame for the differential, not a diagnosis in itself."
            ),
            caveat_fa=(
                primary.get("framing_fa", "")
                + " سندرم چارچوبی برای تشخیص افتراقی است، نه خودِ تشخیص."
            ),
        )

    # ----------------------------------------------------------- stage 4

    def _differential(self, raw: dict[str, Any]) -> Stage:
        candidates = raw["differential"]
        items = [
            {
                "rank": c["rank"],
                "slug": c["slug"],
                "name_en": c["name_en"],
                "name_fa": c["name_fa"],
                "category": c["category"],
                "confidence": c["heuristic_confidence"],
                "confidence_type": c["confidence_type"],
                "supporting": c["supporting_evidence"],
                "conflicting": c["conflicting_evidence"],
                "missing": c["missing_data"],
            }
            for c in candidates
        ]
        return Stage(
            key="differential",
            label={"en": "Differential diagnosis", "fa": "تشخیص افتراقی"},
            status="complete" if candidates else "missing",
            summary_en=(
                f"{len(candidates)} candidate diagnoses ranked by weighted evidence. "
                "Confidence figures are heuristic shares of the total score, not probabilities."
                if candidates
                else "No candidate reached the evidence threshold."
            ),
            summary_fa=(
                f"{len(candidates)} تشخیص کاندید بر پایه شواهد وزنی رتبه‌بندی شد. "
                "اعداد اطمینان سهمی از امتیاز کل هستند، نه احتمال."
                if candidates
                else "هیچ کاندیدی به آستانه شواهد نرسید."
            ),
            items=items,
            caveat_en=(
                "The scores are uncalibrated. A rank order is meaningful; the percentages are not "
                "probabilities and must not be read as such."
            ),
            caveat_fa=(
                "امتیازها کالیبره نشده‌اند. ترتیب رتبه معنا دارد؛ درصدها احتمال نیستند و نباید چنین خوانده شوند."
            ),
        )

    # ----------------------------------------------------------- stage 5

    def _aetiology(self, differential: list[dict[str, Any]]) -> Stage:
        """What causes the leading hypotheses, taken from the graph with evidence."""
        if not differential:
            return Stage(
                key="aetiology",
                label={"en": "Aetiology", "fa": "علت‌شناسی"},
                status="missing",
                summary_en="No leading hypothesis to trace a cause for.",
                summary_fa="فرضیه پیشرویی برای ردیابی علت وجود ندارد.",
            )

        items: list[dict[str, Any]] = []
        for candidate in differential[:3]:
            node = self.graph.by_slug(candidate["slug"])
            if node is None:
                items.append(
                    {
                        "slug": candidate["slug"],
                        "name_en": candidate["name_en"],
                        "name_fa": candidate["name_fa"],
                        "causes": [],
                        "graph_linked": False,
                        "note_en": "This diagnosis is not in the knowledge graph, so its upstream causes are not traced here.",
                        "note_fa": "این تشخیص در گراف دانش نیست، بنابراین علل بالادستی آن ردیابی نمی‌شود.",
                    }
                )
                continue

            # `incoming()` relabels edges so they read from this node's own
            # point of view: the node under inspection is `source`, and the
            # thing acting on it is `target`. Getting this backwards produces a
            # graph trace that says a disease caused its own risk factor.
            causes: list[dict[str, Any]] = []
            seen: set[str] = set()
            for edge in self.graph.incoming(
                node.id, kinds={"causes", "caused_by", "results_from", "has_risk_factor"}
            ):
                source = self.graph.node(edge.target)
                if source is None or source.id in seen or source.kind == "disease":
                    continue
                seen.add(source.id)
                causes.append(
                    {
                        "id": source.id,
                        "kind": source.kind,
                        "label_en": source.en,
                        "label_fa": source.fa,
                        "relation": edge.kind,
                        "tier": edge.tier,
                        "evidence_count": len(edge.sources),
                        "evidence": [
                            self.graph.evidence[e].citation()
                            for e in edge.sources
                            if e in self.graph.evidence
                        ],
                    }
                )

            # Second hop: the causes behind the causes. A risk factor one step
            # removed from the diagnosis is still aetiologically relevant, and
            # it is exactly what a mechanistic workup is looking for.
            for first in list(causes):
                for edge in self.graph.incoming(
                    first["id"], kinds={"causes", "has_risk_factor"}
                ):
                    grandparent = self.graph.node(edge.target)
                    if (
                        grandparent is None
                        or grandparent.id in seen
                        or grandparent.kind == "disease"
                    ):
                        continue
                    seen.add(grandparent.id)
                    causes.append(
                        {
                            "id": grandparent.id,
                            "kind": grandparent.kind,
                            "label_en": grandparent.en,
                            "label_fa": grandparent.fa,
                            "relation": edge.kind,
                            "tier": edge.tier,
                            "evidence_count": len(edge.sources),
                            "via": first["label_en"],
                            "evidence": [
                                self.graph.evidence[e].citation()
                                for e in edge.sources
                                if e in self.graph.evidence
                            ],
                        }
                    )

            causes.sort(key=lambda c: (c["evidence_count"], c["tier"]), reverse=True)
            items.append(
                {
                    "slug": candidate["slug"],
                    "name_en": candidate["name_en"],
                    "name_fa": candidate["name_fa"],
                    "causes": causes,
                    "graph_linked": True,
                }
            )

        total_causes = sum(len(i["causes"]) for i in items)
        return Stage(
            key="aetiology",
            label={"en": "Aetiology", "fa": "علت‌شناسی"},
            status="complete" if total_causes else "missing",
            summary_en=(
                f"{total_causes} upstream causes traced across the leading hypotheses, "
                "each with its evidence tier and source."
                if total_causes
                else "No upstream cause is recorded for the leading hypotheses."
            ),
            summary_fa=(
                f"{total_causes} علت بالادستی برای فرضیه‌های پیشرو ردیابی شد، هر یک با رتبه شواهد و منبع."
                if total_causes
                else "هیچ علت بالادستی برای فرضیه‌های پیشرو ثبت نشده است."
            ),
            items=items,
            caveat_en="A cause appearing in the graph means the relationship is documented in the guideline literature, not that it is present in this patient.",
            caveat_fa="ظهور یک علت در گراف یعنی رابطه در متون راهنما مستند شده است، نه اینکه در این بیمار وجود دارد.",
        )

    # ----------------------------------------------------------- stage 6

    def _evidence(self, differential: list[dict[str, Any]], raw: dict[str, Any]) -> Stage:
        items = [
            {
                "slug": c["slug"],
                "name_en": c["name_en"],
                "name_fa": c["name_fa"],
                "supporting": c["supporting_evidence"],
                "conflicting": c["conflicting_evidence"],
                "supporting_count": len(c["supporting_evidence"]),
                "conflicting_count": len(c["conflicting_evidence"]),
            }
            for c in differential
        ]
        conflicts = sum(i["conflicting_count"] for i in items)
        return Stage(
            key="evidence",
            label={"en": "Evidence for and against", "fa": "شواهد موافق و مخالف"},
            status="complete" if items else "missing",
            summary_en=(
                f"For each candidate, both supporting and conflicting evidence is listed. "
                f"{conflicts} conflicting observation(s) were recorded — these are as important as the supporting ones."
            ),
            summary_fa=(
                f"برای هر کاندید، شواهد موافق و مخالف هر دو فهرست شده‌اند. "
                f"{conflicts} مشاهده مخالف ثبت شد — این‌ها به‌اندازه شواهد موافق مهم‌اند."
            ),
            items=items,
            caveat_en="Evidence here means a matched feature in the curated knowledge base, not a test result in this patient.",
            caveat_fa="شواهد در اینجا یعنی یک ویژگی تطبیق‌یافته در پایگاه دانش، نه نتیجه آزمایش در این بیمار.",
        )

    # ----------------------------------------------------------- stage 7

    def _risk(
        self,
        differential: list[dict[str, Any]],
        present: list[str],
        age: int | None,
        sex: str | None,
        risk_factors: list[str],
    ) -> Stage:
        if not differential:
            return Stage(
                key="risk",
                label={"en": "Risk stratification", "fa": "طبقه‌بندی خطر"},
                status="missing",
                summary_en="No leading hypothesis against which to stratify risk.",
                summary_fa="فرضیه پیشرویی برای طبقه‌بندی خطر وجود ندارد.",
            )

        top_categories = {c["category"] for c in differential[:3]}
        items: list[dict[str, Any]] = []

        for score_id, spec in SCORE_REQUIREMENTS.items():
            if not top_categories & set(spec["applies_to_categories"]):
                continue
            missing = [r for r in spec["requires"] if (r == "age" and age is None) or (r == "sex" and sex is None)]
            items.append(
                {
                    "score": score_id,
                    "label": spec["label"],
                    "computable": not missing,
                    "missing_inputs": missing,
                    "why": spec["why"],
                    "note_en": (
                        "Ready to compute — enter the score inputs on the calculators page."
                        if not missing
                        else f"Not computed. Missing: {', '.join(missing)}. A score from guessed inputs would be worse than none."
                    ),
                    "note_fa": (
                        "آماده محاسبه — ورودی امتیاز را در صفحه ماشین‌حساب‌ها وارد کنید."
                        if not missing
                        else f"محاسبه نشد. غایب: {', '.join(missing)}. امتیاز از ورودی حدسی بدتر از نبودن آن است."
                    ),
                }
            )

        red_flags_present = any(
            keyword in present
            for keyword in ("syncope", "severe_pain", "diaphoresis")
        )
        return Stage(
            key="risk",
            label={"en": "Risk stratification", "fa": "طبقه‌بندی خطر"},
            status="partial" if any(i["computable"] for i in items) else "missing",
            summary_en=(
                f"{sum(1 for i in items if i['computable'])} of {len(items)} applicable validated scores "
                "have all their inputs and can be computed. None is computed here, because this "
                "pipeline does not invent inputs."
            ),
            summary_fa=(
                f"{sum(1 for i in items if i['computable'])} از {len(items)} امتیاز معتبر قابل اعمال، "
                "همه ورودی‌ها را دارند. هیچ‌کدام اینجا محاسبه نمی‌شود، چون این خط لوله ورودی نمی‌سازد."
            ),
            items=items,
            caveat_en=(
                
                    "High-acuity features were entered (syncope, severe pain or diaphoresis). "
                    "These are not a validated score and do not replace one; they are a prompt to "
                    "assess stability now."
                    if red_flags_present
                    else ""
                
            ),
            caveat_fa=(
                
                    "ویژگی‌های پرخطر وارد شده‌اند (سنکوپ، درد شدید یا تعریق). این‌ها امتیاز معتبر نیستند و "
                    "جایگزین آن نمی‌شوند؛ هشداری برای ارزیابی فوری پایداری هستند."
                    if red_flags_present
                    else ""
                
            ),
        )

    # ----------------------------------------------------------- stage 8

    def _investigations(self, differential: list[dict[str, Any]]) -> Stage:
        if not differential:
            return Stage(
                key="investigations",
                label={"en": "Investigations", "fa": "بررسی‌ها"},
                status="missing",
                summary_en="No hypothesis to investigate.",
                summary_fa="فرضیه‌ای برای بررسی وجود ندارد.",
            )

        items: list[dict[str, Any]] = []
        for candidate in differential[:3]:
            disease = self.kb.disease_by_slug(candidate["slug"])
            if not disease:
                continue
            diagnostics = disease.get("diagnostics") or []
            items.append(
                {
                    "slug": candidate["slug"],
                    "name_en": candidate["name_en"],
                    "name_fa": candidate["name_fa"],
                    "tests": [
                        {
                            "test": d.get("test"),
                            "finding": d.get("finding"),
                            "note": d.get("note"),
                        }
                        for d in diagnostics
                    ],
                }
            )

        return Stage(
            key="investigations",
            label={"en": "Investigations", "fa": "بررسی‌ها"},
            status="complete" if items else "missing",
            summary_en=(
                f"Recorded investigations for the {len(items)} leading hypotheses, as the knowledge "
                "base documents them. The expected finding is educational, not a result."
            ),
            summary_fa=(
                f"بررسی‌های ثبت‌شده برای {len(items)} فرضیه پیشرو، همان‌گونه که پایگاه دانش مستند کرده است. "
                "یافته مورد انتظار آموزشی است، نه نتیجه بیمار."
            ),
            items=items,
        )

    # ----------------------------------------------------------- stage 9

    def _treatment(self, differential: list[dict[str, Any]]) -> Stage:
        if not differential:
            return Stage(
                key="treatment",
                label={"en": "Treatment considerations", "fa": "ملاحظات درمانی"},
                status="missing",
                summary_en="No hypothesis to treat.",
                summary_fa="فرضیه‌ای برای درمان وجود ندارد.",
            )

        top = differential[0]
        disease = self.kb.disease_by_slug(top["slug"]) or {}
        treatment = disease.get("treatment") or []
        guidelines = disease.get("guidelines") or []

        lines = [
            {"line": t.get("line"), "items": t.get("items", []), "note": t.get("note")}
            for t in treatment
        ]
        sources = [
            {"source": g.get("source"), "year": g.get("year"), "ref": g.get("ref")}
            for g in guidelines
        ]

        summary_en = (
            f"This is what the knowledge base documents for {top['name_en']}. It is reference "
            "material requiring prescriber review, not an order, and not personalised to this patient."
            if lines
            else "No treatment content is recorded for the leading hypothesis."
        )
        summary_fa = (
            f"محتوای مستندشده پایگاه دانش برای {top['name_fa']}. محتوای مرجع است، نیازمند بازبینی تجویزکننده، "
            "نه دستور درمان و نه شخصی‌سازی‌شده برای این بیمار."
            if lines
            else "هیچ محتوای درمانی برای فرضیه پیشرو ثبت نشده است."
        )
        caveat_en = (
            "Contraindications, renal dosing, drug interactions and patient preferences are not "
            "evaluated here. Do not act on this list without that review. In an emergency, "
            "follow the local protocol."
            if lines
            else ""
        )
        caveat_fa = (
            "منع مصرف، دوز کلیوی، تداخلات دارویی و ترجیحات بیمار در اینجا ارزیابی نمی‌شود. "
            "بدون آن بازبینی، بر اساس این فهرست اقدام نکنید. در اورژانس، پروتکل محلی را دنبال کنید."
            if lines
            else ""
        )

        return Stage(
            key="treatment",
            label={"en": "Treatment considerations", "fa": "ملاحظات درمانی"},
            status="complete" if lines else "missing",
            summary_en=summary_en,
            summary_fa=summary_fa,
            items=[
                {"type": "treatment", "lines": lines},
                {"type": "guideline_sources", "sources": sources},
            ],
            caveat_en=caveat_en,
            caveat_fa=caveat_fa,
        )

    # ---------------------------------------------------------- stage 10

    def _follow_up(self, differential: list[dict[str, Any]], missing: list[str]) -> Stage:
        items: list[dict[str, Any]] = []
        if differential:
            top = differential[0]
            disease = self.kb.disease_by_slug(top["slug"]) or {}
            prognosis = disease.get("prognosis_en")
            if prognosis:
                items.append(
                    {
                        "kind": "expected_course",
                        "en": prognosis,
                        "fa": disease.get("prognosis_fa", prognosis),
                    }
                )
            pearls = disease.get("pearls") or []
            if pearls:
                items.append({"kind": "pearls", "en": pearls})

        if missing:
            items.append(
                {
                    "kind": "revisit_when_missing",
                    "en": f"Re-assess if any of the missing features below appear: {', '.join(missing[:8])}.",
                    "fa": f"در صورت بروز هر یک از ویژگی‌های غایب زیر دوباره ارزیابی کنید: {', '.join(missing[:8])}.",
                }
            )

        return Stage(
            key="follow_up",
            label={"en": "Follow-up", "fa": "پیگیری"},
            status="complete" if items else "partial",
            summary_en="What the knowledge base records about the expected course, and what to re-check.",
            summary_fa="آنچه پایگاه دانش درباره سیر مورد انتظار ثبت کرده و آنچه باید دوباره بررسی شود.",
            items=items,
        )

    # ------------------------------------------------------------- run

    def run(
        self,
        symptoms: list[str],
        age: int | None = None,
        sex: str | None = None,
        risk_factors: list[str] | None = None,
        red_flags: list[str] | None = None,
        duration_days: int | None = None,
        vitals: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        risk_factors = risk_factors or []
        present = canonicalise(symptoms)
        canonical_rf = canonicalise(risk_factors)
        canonical_flags = canonicalise(red_flags or [])

        raw = diagnose(
            self.kb,
            symptoms,
            age=age,
            sex=sex,
            risk_factors=risk_factors,
            red_flags=red_flags,
            duration_days=duration_days,
        )
        differential = raw["differential"]

        stages = [
            self._data_quality(present, age, sex, canonical_rf, duration_days, vitals),
            self._problem_representation(present, age, sex, canonical_rf, duration_days, differential),
            self._syndrome(differential),
            self._differential(raw),
            self._aetiology(differential),
            self._evidence(differential, raw),
            self._risk(differential, present + canonical_flags, age, sex, canonical_rf),
            self._investigations(differential),
            self._treatment(differential),
            self._follow_up(differential, raw["missing_information"]),
        ]

        gaps = [
            {
                "stage": stage.key,
                "issue_en": stage.caveat_en,
                "issue_fa": stage.caveat_fa,
            }
            for stage in stages
            if stage.caveat_en and stage.status in {"partial", "missing"}
        ]

        return {
            "engine": "reasoning-pipeline-v1",
            "intended_use": {
                "en": "Educational reasoning trace for clinicians and trainees. Not a diagnosis, "
                "not a treatment plan, and not a substitute for clinical assessment.",
                "fa": "ردیابی استدلال آموزشی برای پزشکان و دستیاران. تشخیص نیست، برنامه درمان نیست و "
                "جایگزین ارزیابی بالینی نمی‌شود.",
            },
            "input": {
                "symptoms_raw": symptoms,
                "symptoms_canonical": present,
                "age": age,
                "sex": sex,
                "risk_factors": canonical_rf,
                "red_flags": canonical_flags,
                "duration_days": duration_days,
                "vitals": vitals,
            },
            "stages": [stage.to_dict() for stage in stages],
            "missing_information": raw["missing_information"],
            "data_gaps": gaps,
            "confidence": {
                "type": "heuristic-uncalibrated",
                "note_en": "No part of this trace has been calibrated against an outcome. The "
                "ranking is a weighted-evidence heuristic; treat the order as the useful output.",
                "note_fa": "هیچ بخشی از این ردیابی در برابر پیامد بالینی کالیبره نشده است. رتبه‌بندی یک "
                "ابتکار شواهد وزنی است؛ ترتیب را خروجی مفید بدانید.",
            },
            "review_status": "seeded — awaiting clinical sign-off",
        }


def reason(
    kb: KnowledgeBase,
    symptoms: list[str],
    age: int | None = None,
    sex: str | None = None,
    risk_factors: list[str] | None = None,
    red_flags: list[str] | None = None,
    duration_days: int | None = None,
    vitals: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return ReasoningPipeline(kb).run(
        symptoms,
        age=age,
        sex=sex,
        risk_factors=risk_factors,
        red_flags=red_flags,
        duration_days=duration_days,
        vitals=vitals,
    )
