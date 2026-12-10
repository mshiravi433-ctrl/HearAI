"""The validation centre: what can be checked, and what cannot.

This module is unusual in that the most important thing it does is decline to
produce a number.

A "validation centre" is an invitation to fabricate. The name promises accuracy,
and the easiest way to satisfy the promise is to show a dashboard with 94% on
it. That number would have to come from somewhere, and for this platform there
is nowhere for it to come from: no labelled cohort has been run through the
differential engine, no outcome data exists, and no regulator has reviewed
anything. Any accuracy figure here would be invented.

So the centre is split in two, and the split is the point:

MEASUREMENTS (computed, checkable, reproducible)
    Whether every disease in the knowledge base has a guideline source.
    Whether every edge in the graph carries evidence. Whether every calculator
    is flagged as validated or unvalidated. Whether the reference ranges in use
    are laboratory ranges or illustrative defaults. These are facts about the
    artefact and they can be verified by anyone with the repository.

ABSENCES (declared, not scored)
    Diagnostic accuracy, calibration, prospective validation, regulatory status.
    These are listed with an explicit "not established" and the reason. They are
    not measured because they cannot be measured honestly at this stage, and the
    centre says so in the same place it shows the measurements, so the gap is
    not hidden behind the green ticks.

The distinction between "we have not measured this" and "we measured it and it
was bad" is the difference between an honest tool and a deceptive one, and this
module is built around keeping it visible.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.core.knowledge import KnowledgeBase
from app.core.knowledge_graph import KnowledgeGraph

#: Claims a medical AI platform is routinely asked to make, and this platform's
#: position on each. Kept in code rather than a doc because a regulatory reviewer
#: reads what the software emits, not the repository's markdown.
DECLARED_ABSENCES: list[dict[str, Any]] = [
    {
        "id": "diagnostic_accuracy",
        "claim": {"en": "Diagnostic accuracy (sensitivity, specificity)", "fa": "دقت تشخیصی (حساسیت، ویژگی)"},
        "status": "not_established",
        "why_en": "The differential engine has not been tested against a labelled cohort. "
        "No sensitivity or specificity can be reported because no study has been run.",
        "why_fa": "موتور تشخیص افتراقی در برابر یک کوهورت برچسب‌خورده آزموده نشده است. "
        "هیچ حساسیت یا ویژگی گزارش نمی‌شود چون هیچ مطالعه‌ای انجام نشده است.",
    },
    {
        "id": "calibration",
        "claim": {"en": "Probability calibration", "fa": "کالیبراسیون احتمال"},
        "status": "not_established",
        "why_en": "Ranking scores are heuristic shares of a weighted evidence sum. They are "
        "not probabilities and have not been calibrated against observed frequencies.",
        "why_fa": "امتیازها سهم ابتکاری از مجموع شواهد وزنی هستند. آن‌ها احتمال نیستند و "
        "در برابر فراوانی مشاهده‌شده کالیبره نشده‌اند.",
    },
    {
        "id": "prospective_validation",
        "claim": {"en": "Prospective clinical validation", "fa": "اعتبارسنجی بالینی آینده‌نگر"},
        "status": "not_established",
        "why_en": "No prospective study has been conducted. Nothing in this platform has been "
        "evaluated in a real clinical workflow.",
        "why_fa": "هیچ مطالعه آینده‌نگری انجام نشده است. هیچ بخشی از این پلتفرم در یک جریان "
        "بالینی واقعی ارزیابی نشده است.",
    },
    {
        "id": "regulatory_status",
        "claim": {"en": "Regulatory approval or certification", "fa": "تأیید یا گواهی نظارتی"},
        "status": "none",
        "why_en": "This software holds no medical device certification, CE mark, FDA clearance or "
        "equivalent authorisation in any jurisdiction. It is not a regulated medical device.",
        "why_fa": "این نرم‌افزار هیچ گواهی تجهیزات پزشکی، نشان CE، مجوز FDA یا مجوز معادلی در هیچ "
        "حوزه قضایی ندارد. یک تجهیز پزشکی تحت نظارت نیست.",
    },
    {
        "id": "outcome_impact",
        "claim": {"en": "Improved patient outcomes", "fa": "بهبود پیامد بیمار"},
        "status": "not_established",
        "why_en": "No trial has shown that using this platform improves any patient outcome. "
        "No such claim is made.",
        "why_fa": "هیچ کارآزمایی نشان نداده است که استفاده از این پلتفرم پیامد بیمار را بهبود می‌دهد. "
        "چنین ادعایی مطرح نمی‌شود.",
    },
    {
        "id": "expert_review",
        "claim": {"en": "Expert clinical sign-off of content", "fa": "تأیید کارشناس بالینی محتوا"},
        "status": "pending",
        "why_en": "The knowledge base and knowledge graph are seeded and await clinical sign-off. "
        "Every record carries this review status. None of it has been reviewed by a "
        "credentialed cardiologist.",
        "why_fa": "پایگاه دانش و گراف دانش بذرگذاری شده‌اند و منتظر تأیید بالینی هستند. هر رکورد این "
        "وضعیت بازبینی را حمل می‌کند. هیچ‌کدام توسط متخصص قلب دارای مجوز بازبینی نشده است.",
    },
]

STATUS_STYLE = {
    "not_established": {"en": "Not established", "fa": "احراز نشده"},
    "none": {"en": "None held", "fa": "وجود ندارد"},
    "pending": {"en": "Pending", "fa": "در انتظار"},
}


@dataclass
class Check:
    """One measurable property of the artefact."""

    id: str
    label: dict[str, str]
    passed: bool
    detail_en: str
    detail_fa: str
    numerator: int | None = None
    denominator: int | None = None
    severity: str = "information"  # information | warning | blocker

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "passed": self.passed,
            "detail_en": self.detail_en,
            "detail_fa": self.detail_fa,
            "numerator": self.numerator,
            "denominator": self.denominator,
            "severity": self.severity,
            "ratio": (
                round(self.numerator / self.denominator, 3)
                if self.numerator is not None and self.denominator
                else None
            ),
        }


class ValidationCentre:
    def __init__(self, kb: KnowledgeBase, graph: KnowledgeGraph):
        self.kb = kb
        self.graph = graph

    # ------------------------------------------------------- evidence trail

    def _evidence_coverage(self) -> list[Check]:
        checks: list[Check] = []

        with_guideline = sum(1 for disease in self.kb.diseases if disease.get("guidelines"))
        checks.append(
            Check(
                id="disease_guideline_sources",
                label={
                    "en": "Every disease names a guideline source",
                    "fa": "هر بیماری یک منبع راهنما ذکر می‌کند",
                },
                passed=with_guideline == len(self.kb.diseases),
                numerator=with_guideline,
                denominator=len(self.kb.diseases),
                detail_en=f"{with_guideline} of {len(self.kb.diseases)} diseases carry a guideline reference.",
                detail_fa=f"{with_guideline} از {len(self.kb.diseases)} بیماری ارجاع راهنما دارند.",
                severity="warning",
            )
        )

        edges_with_evidence = sum(1 for edge in self.graph.edges if edge.sources)
        total_edges = len(self.graph.edges)
        checks.append(
            Check(
                id="graph_edges_evidenced",
                label={
                    "en": "Every graph relationship carries evidence",
                    "fa": "هر رابطه گراف شواهد دارد",
                },
                passed=edges_with_evidence == total_edges,
                numerator=edges_with_evidence,
                denominator=total_edges,
                detail_en=f"{edges_with_evidence} of {total_edges} relationships cite at least one registered document.",
                detail_fa=f"{edges_with_evidence} از {total_edges} رابطه حداقل یک سند ثبت‌شده را ارجاع می‌دهند.",
                severity="blocker",
            )
        )

        registered = len(self.graph.evidence)
        unverified = [
            doc.id for doc in self.graph.evidence.values() if not doc.verified_on
        ]
        checks.append(
            Check(
                id="evidence_verified",
                label={
                    "en": "Every evidence document has been verified",
                    "fa": "هر سند شواهد راستی‌آزمایی شده است",
                },
                passed=not unverified,
                numerator=registered - len(unverified),
                denominator=registered,
                detail_en=(
                    f"{registered} documents registered; {len(unverified)} lack a verification date"
                    + (f" ({', '.join(unverified)})" if unverified else "")
                    + "."
                ),
                detail_fa=f"{registered} سند ثبت شده؛ {len(unverified)} فاقد تاریخ راستی‌آزمایی هستند.",
                severity="warning",
            )
        )
        return checks

    # ---------------------------------------------------------- honesty

    def _honesty_checks(self) -> list[Check]:
        checks: list[Check] = []

        validated = sum(
            1 for c in self.kb.calculators if c.get("source_status") == "standard-of-care"
        )
        unvalidated = sum(
            1 for c in self.kb.calculators if c.get("source_status") == "demo-unvalidated"
        )
        total = len(self.kb.calculators)
        checks.append(
            Check(
                id="calculator_validation_flagged",
                label={
                    "en": "Unvalidated calculators are labelled as such",
                    "fa": "ماشین‌حساب‌های اعتبارسنجی‌نشده به همین عنوان برچسب دارند",
                },
                passed=(validated + unvalidated) == total,
                numerator=validated + unvalidated,
                denominator=total,
                detail_en=(
                    f"{validated} calculators are flagged standard-of-care, {unvalidated} are flagged "
                    f"demo-unvalidated, and {total - validated - unvalidated} carry no flag."
                ),
                detail_fa=(
                    f"{validated} ماشین‌حساب با برچسب استاندارد درمان، {unvalidated} با برچسب "
                    f"اعتبارسنجی‌نشده و {total - validated - unvalidated} بدون برچسب."
                ),
                severity="blocker",
            )
        )

        # A demo-unvalidated calculator presented without a flag is the single
        # most likely way this platform misleads someone, so the check is a
        # blocker rather than a warning.
        flagged_ids = {
            c.get("key")
            for c in self.kb.calculators
            if c.get("source_status") == "demo-unvalidated"
        }
        checks.append(
            Check(
                id="unvalidated_calculators_named",
                label={
                    "en": "The unvalidated calculators are identifiable",
                    "fa": "ماشین‌حساب‌های اعتبارسنجی‌نشده قابل شناسایی هستند",
                },
                passed=bool(flagged_ids),
                numerator=len(flagged_ids),
                denominator=total,
                detail_en=(
                    "Unvalidated: " + ", ".join(sorted(flagged_ids)) if flagged_ids else "None flagged."
                ),
                detail_fa=(
                    "اعتبارسنجی‌نشده: " + ", ".join(sorted(flagged_ids)) if flagged_ids else "هیچ‌کدام."
                ),
                severity="information",
            )
        )

        review_status = self.graph.raw.get("review_status", "")
        checks.append(
            Check(
                id="graph_review_status_declared",
                label={
                    "en": "The graph declares its own review status",
                    "fa": "گراف وضعیت بازبینی خود را اعلام می‌کند",
                },
                passed=bool(review_status),
                detail_en=f"Declared: {review_status!r}.",
                detail_fa=f"اعلام‌شده: {review_status!r}.",
                severity="warning",
            )
        )
        return checks

    # --------------------------------------------------------- coverage

    def _coverage(self) -> list[Check]:
        checks: list[Check] = []

        documented = sum(
            1 for drug in self.kb.drugs if drug.get("mechanism_en") and drug.get("indications")
        )
        checks.append(
            Check(
                id="drug_core_fields",
                label={
                    "en": "Every drug has a mechanism and indications",
                    "fa": "هر دارو مکانیسم و موارد مصرف دارد",
                },
                passed=documented == len(self.kb.drugs),
                numerator=documented,
                denominator=len(self.kb.drugs),
                detail_en=f"{documented} of {len(self.kb.drugs)} drugs carry both fields.",
                detail_fa=f"{documented} از {len(self.kb.drugs)} دارو هر دو فیلد را دارند.",
            )
        )

        with_monitoring = sum(1 for drug in self.kb.drugs if drug.get("monitoring"))
        checks.append(
            Check(
                id="drug_monitoring",
                label={"en": "Every drug has monitoring guidance", "fa": "هر دارو راهنمای پایش دارد"},
                passed=with_monitoring == len(self.kb.drugs),
                numerator=with_monitoring,
                denominator=len(self.kb.drugs),
                detail_en=f"{with_monitoring} of {len(self.kb.drugs)} drugs carry monitoring guidance.",
                detail_fa=f"{with_monitoring} از {len(self.kb.drugs)} دارو راهنمای پایش دارند.",
            )
        )

        graph_problems = self.graph.validate()
        edges_checked = len(self.graph.edges)
        checks.append(
            Check(
                id="graph_integrity",
                label={"en": "The knowledge graph passes its own validator", "fa": "گراف دانش اعتبارسنج خود را می‌گذراند"},
                passed=not graph_problems,
                numerator=edges_checked,
                denominator=edges_checked,
                detail_en=(
                    f"{edges_checked} relationships checked; "
                    + ("no integrity problems." if not graph_problems else f"problems: {graph_problems}")
                ),
                detail_fa=(
                    f"{edges_checked} رابطه بررسی شد؛ "
                    + ("هیچ مشکل یکپارچگی نیست." if not graph_problems else f"مشکلات: {graph_problems}")
                ),
                severity="blocker",
            )
        )

        bilingual = sum(
            1
            for disease in self.kb.diseases
            if disease.get("summary_fa") and disease.get("summary_en")
        )
        checks.append(
            Check(
                id="bilingual_content",
                label={"en": "Clinical summaries exist in both languages", "fa": "خلاصه‌های بالینی به هر دو زبان وجود دارد"},
                passed=bilingual == len(self.kb.diseases),
                numerator=bilingual,
                denominator=len(self.kb.diseases),
                detail_en=f"{bilingual} of {len(self.kb.diseases)} diseases have both English and Persian summaries.",
                detail_fa=f"{bilingual} از {len(self.kb.diseases)} بیماری خلاصه انگلیسی و فارسی دارند.",
            )
        )
        return checks

    # ------------------------------------------------------------- report

    def report(self) -> dict[str, Any]:
        checks = (
            self._evidence_coverage() + self._honesty_checks() + self._coverage()
        )
        passed = sum(1 for check in checks if check.passed)
        blockers = [check.id for check in checks if check.severity == "blocker" and not check.passed]

        return {
            "summary": {
                "checks_total": len(checks),
                "checks_passed": passed,
                "checks_failed": len(checks) - passed,
                "blockers_open": blockers,
                "headline_en": (
                    f"{passed} of {len(checks)} internal consistency checks pass. "
                    "These check the artefact, not the medicine: they say the data is "
                    "well-formed and honestly labelled, not that it is clinically correct."
                ),
                "headline_fa": (
                    f"{passed} از {len(checks)} بررسی سازگاری داخلی قبول است. این بررسی‌ها خودِ ساخته را "
                    "می‌سنجند نه پزشکی را: می‌گویند داده ساختارمند و صادقانه برچسب‌خورده است، نه اینکه از نظر بالینی درست است."
                ),
            },
            "checks": [check.to_dict() for check in checks],
            "not_established": [
                {
                    **absence,
                    "status_label": STATUS_STYLE.get(absence["status"], STATUS_STYLE["not_established"]),
                }
                for absence in DECLARED_ABSENCES
            ],
            "interpretation": {
                "en": "A passing internal check means the record is complete and labelled. A blank "
                "where an accuracy figure would go means no such figure exists. The two are "
                "reported separately because conflating them is how unvalidated software comes "
                "to look validated.",
                "fa": "بررسی داخلی قبول یعنی رکورد کامل و برچسب‌خورده است. جای خالی جایی که باید رقم دقت باشد "
                "یعنی چنین رقمی وجود ندارد. این دو جدا گزارش می‌شوند چون درهم‌آمیختن آن‌ها همان راهی است که "
                "نرم‌افزار اعتبارسنجی‌نشده، اعتبارسنجی‌شده به نظر می‌رسد.",
            },
            "review_status": self.graph.raw.get("review_status"),
        }


def build_report(kb: KnowledgeBase, graph: KnowledgeGraph) -> dict[str, Any]:
    return ValidationCentre(kb, graph).report()
