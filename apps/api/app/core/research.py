"""Research centre: PICO structuring and honest statistics.

The brief's requirement is precise and it is the whole design:

    distinguish assistance from verified statistics.

That means a tool may help a researcher frame a question, name the design, and
list the statistics a study of that design would report. It may NOT compute a
pooled effect, a heterogeneity figure, or a confidence interval from data it does
not have, and it may not present a computed number as though a meta-analysis had
been performed.

So this module does three things and refuses a fourth.

    PICO STRUCTURING — given a free-text question, it separates what can be
    identified as population, intervention, comparison and outcome, and reports
    which components are absent. Absence is the useful output: a PICO missing its
    comparison is a question that cannot be answered by a comparative study.

    DESIGN GUIDANCE — which study designs can answer this question, and what each
    design's characteristic statistics are. That is textbook knowledge and it is
    correct to provide it.

    REPORTING CHECKLIST — the items a report of this question would need, drawn
    from the design.

    REFUSED — pooled effects, I², risk-of-bias judgements on specific studies,
    and any statement that a synthesis has been performed. Those require the
    underlying trials, which this platform does not hold.

Every response carries `synthesis_performed: false` and a statement of what would
be needed to perform one.
"""

from __future__ import annotations

from typing import Any

#: Words that usually mark each PICO component. Deliberately shallow: this is a
#: structuring aid, not a natural-language understanding system, and claiming
#: otherwise would produce confidently wrong PICO splits.
PICO_MARKERS: dict[str, list[str]] = {
    "population": [
        "patients", "adults", "children", "men", "women", "people", "those",
        "with", "undergoing", "after", "post-", "elderly", "pregnant",
    ],
    "intervention": [
        "versus", "vs", "compared", "treatment", "therapy", "drug", "dose",
        "statin", "beta-blocker", "anticoagulant", "pci", "tavr", "surgery",
        "exercise", "diet",
    ],
    "comparison": ["versus", "vs", "compared with", "compared to", "placebo", "standard care"],
    "outcome": [
        "mortality", "morbidity", "stroke", "bleeding", "hospitalisation", "hospitalization",
        "rehospitalisation", "quality of life", "ejection fraction", "readmission",
        "major adverse", "mace", "survival", "outcome",
    ],
}

DESIGNS: list[dict[str, Any]] = [
    {
        "id": "rct",
        "name": {"en": "Randomised controlled trial", "fa": "کارآزمایی تصادفی‌شده کنترل‌شده"},
        "answers": {
            "en": "Efficacy and safety of an intervention against a comparator, when randomisation is ethical.",
            "fa": "اثربخشی و ایمنی یک مداخله در برابر مقایسه‌گر، وقتی تصادفی‌سازی اخلاقی باشد.",
        },
        "statistics": [
            {"name": "Relative risk / risk ratio", "name_fa": "خطر نسبی"},
            {"name": "Absolute risk reduction", "name_fa": "کاهش خطر مطلق"},
            {"name": "Number needed to treat", "name_fa": "تعداد لازم برای درمان"},
            {"name": "Hazard ratio for time-to-event", "name_fa": "نسبت خطر برای زمان تا رویداد"},
        ],
        "when": {"en": "Requires equipoise and a comparator that can be withheld.", "fa": "نیازمند تعادل و مقایسه‌گری که بتوان از آن صرف‌نظر کرد."},
    },
    {
        "id": "cohort",
        "name": {"en": "Prospective or retrospective cohort", "fa": "کوهورت آینده‌نگر یا گذشته‌نگر"},
        "answers": {
            "en": "Incidence and association over time in an observed population.",
            "fa": "بروز و ارتباط در طول زمان در یک جمعیت مشاهده‌شده.",
        },
        "statistics": [
            {"name": "Adjusted hazard ratio", "name_fa": "نسبت خطر تعدیل‌شده"},
            {"name": "Incidence rate ratio", "name_fa": "نسبت نرخ بروز"},
            {"name": "Standardised mortality ratio", "name_fa": "نسبت مرگ استانداردشده"},
        ],
        "when": {"en": "When randomisation is not possible. Confounding must be addressed explicitly.", "fa": "وقتی تصادفی‌سازی ممکن نیست. مخدوش‌کنندگی باید صریحاً بررسی شود."},
    },
    {
        "id": "case_control",
        "name": {"en": "Case-control study", "fa": "مطالعه مورد-شاهدی"},
        "answers": {
            "en": "Association between an exposure and a rare outcome, efficiently.",
            "fa": "ارتباط میان یک مواجهه و یک پیامد نادر، به‌صورت کارآمد.",
        },
        "statistics": [
            {"name": "Odds ratio", "name_fa": "نسبت شانس"},
        ],
        "when": {"en": "Outcome is rare or takes decades to accrue.", "fa": "پیامد نادر است یا دهه‌ها طول می‌کشد."},
    },
    {
        "id": "diagnostic_accuracy",
        "name": {"en": "Diagnostic accuracy study", "fa": "مطالعه دقت تشخیصی"},
        "answers": {
            "en": "How well an index test discriminates against a reference standard.",
            "fa": "یک آزمون شاخص تا چه اندازه در برابر استاندارد مرجع تمایز می‌دهد.",
        },
        "statistics": [
            {"name": "Sensitivity and specificity", "name_fa": "حساسیت و ویژگی"},
            {"name": "Positive and negative likelihood ratios", "name_fa": "نسبت درست‌نمایی مثبت و منفی"},
            {"name": "Area under the ROC curve", "name_fa": "سطح زیر منحنی ROC"},
        ],
        "when": {"en": "The question is about a test, not a treatment.", "fa": "پرسش درباره یک آزمون است، نه یک درمان."},
    },
    {
        "id": "systematic_review",
        "name": {"en": "Systematic review / meta-analysis", "fa": "مرور نظام‌مند / فراتحلیل"},
        "answers": {
            "en": "A pooled estimate across studies, with heterogeneity quantified.",
            "fa": "برآورد تجمیع‌شده در مطالعات، با کمّی‌سازی ناهمگونی.",
        },
        "statistics": [
            {"name": "Pooled effect estimate with confidence interval", "name_fa": "برآورد اثر تجمیع‌شده با فاصله اطمینان"},
            {"name": "I-squared and tau-squared for heterogeneity", "name_fa": "I² و τ² برای ناهمگونی"},
            {"name": "Prediction interval", "name_fa": "فاصله پیش‌بینی"},
        ],
        "when": {
            "en": "Only after a systematic search is complete. This platform cannot perform one: it holds no trial-level data.",
            "fa": "تنها پس از تکمیل جست‌وجوی نظام‌مند. این پلتفرم نمی‌تواند انجام دهد: هیچ داده سطح کارآزمایی ندارد.",
        },
    },
]

#: Reporting items that apply to any study of this question.
BASE_CHECKLIST = [
    {"en": "The PICO question, stated explicitly", "fa": "پرسش PICO به‌صراحت بیان‌شده"},
    {"en": "The design and its justification", "fa": "طرح مطالعه و توجیه آن"},
    {"en": "Eligibility criteria, both inclusion and exclusion", "fa": "معیارهای ورود و خروج"},
    {"en": "The primary outcome, pre-specified", "fa": "پیامد اولیه، پیش‌تعیین‌شده"},
    {"en": "Sample size justification", "fa": "توجیه حجم نمونه"},
    {"en": "Handling of missing data", "fa": "نحوه برخورد با داده‌های غایب"},
    {"en": "Confounders adjusted for, and why those", "fa": "مخدوش‌کننده‌های تعدیل‌شده و دلیل آن‌ها"},
    {"en": "Adverse events and how they were ascertained", "fa": "رویدادهای ناخواسته و نحوه احراز آن‌ها"},
    {"en": "Limitations, including those that cannot be fixed by analysis", "fa": "محدودیت‌ها، از جمله آن‌هایی که با تحلیل رفع نمی‌شوند"},
]


class ResearchAssistant:
    # --------------------------------------------------------------- PICO

    def structure(self, question: str) -> dict[str, Any]:
        """Split a question into PICO as far as it genuinely can be split."""
        text = question.strip()
        lowered = text.lower()

        components: dict[str, dict[str, Any]] = {}
        for component, markers in PICO_MARKERS.items():
            found = [marker for marker in markers if marker in lowered]
            components[component] = {
                "present": bool(found),
                "markers": found[:5],
                "note_en": (
                    f"Terms suggesting a {component}: {', '.join(found[:4])}. "
                    "This is a keyword indication, not a semantic parse."
                    if found
                    else f"No term suggesting a {component} was found. If the question has one, "
                    "state it explicitly — the structuring aid works from wording."
                ),
                "note_fa": (
                    f"واژه‌هایی که به {component} اشاره می‌کنند: {', '.join(found[:4])}. این یک نشانه "
                    "کلیدواژه‌ای است، نه تجزیه معنایی."
                    if found
                    else f"هیچ واژه‌ای که به {component} اشاره کند یافت نشد. اگر پرسش یکی دارد، آن را "
                    "صریح بیان کنید — این ابزار از wording کار می‌کند."
                ),
            }

        missing = [name for name, data in components.items() if not data["present"]]
        complete = len(missing) == 0

        return {
            "question": text,
            "components": components,
            "missing": missing,
            "complete": complete,
            "assessment": {
                "en": (
                    "All four PICO components have a keyword indication. That does not make the "
                    "question answerable; it means the wording identifies each part."
                    if complete
                    else f"{len(missing)} of 4 components have no keyword indication "
                    f"({', '.join(missing)}). A comparative question without an explicit "
                    "comparison cannot be answered by a comparative design."
                ),
                "fa": (
                    "هر چهار جزء PICO نشانه کلیدواژه‌ای دارند. این پرسش را پاسخ‌پذیر نمی‌کند؛ یعنی "
                    "wording هر بخش را مشخص می‌کند."
                    if complete
                    else f"{len(missing)} از ۴ جزء نشانه کلیدواژه‌ای ندارند ({', '.join(missing)}). "
                    "پرسش مقایسه‌ای بدون مقایسه‌گر صریح با طرح مقایسه‌ای پاسخ‌پذیر نیست."
                ),
            },
            "method": {
                "en": "Components are identified from keyword markers, in both languages. This is a "
                "structuring aid for the researcher's own thinking, not an extraction engine, and "
                "it does not read the question for meaning.",
                "fa": "اجزا از نشانه‌های کلیدواژه‌ای در هر دو زبان شناسایی می‌شوند. این ابزاری برای "
                "ساختاردهی به تفکر خود پژوهشگر است، نه موتور استخراج، و پرسش را بر پایه معنا نمی‌خواند.",
            },
            "synthesis_performed": False,
            "synthesis_statement": {
                "en": "No synthesis has been performed. No pooled effect, heterogeneity statistic or "
                "confidence interval is computed here. Those require the underlying studies, which "
                "this platform does not hold.",
                "fa": "هیچ سنتزی انجام نشده است. هیچ اثر تجمیع‌شده، آماره ناهمگونی یا فاصله اطمینانی "
                "اینجا محاسبه نمی‌شود. آن‌ها به مطالعات زیربنایی نیاز دارند که این پلتفرم ندارد.",
            },
        }

    # -------------------------------------------------------------- design

    def designs_for(self, question: str) -> dict[str, Any]:
        """Which designs could answer this question, and what each reports."""
        lowered = question.lower()
        treatment = any(
            word in lowered
            for word in ("versus", "vs", "compared", "effective", "efficacy", "better", "reduce")
        )
        diagnostic = any(
            word in lowered for word in ("sensitiv", "specific", "diagnos", "accuracy", "predict")
        )

        scored: list[dict[str, Any]] = []
        for design in DESIGNS:
            score = 0
            if design["id"] == "diagnostic_accuracy" and diagnostic:
                score += 2
            if design["id"] in {"rct", "cohort", "case_control"} and treatment:
                score += 1
            if design["id"] == "systematic_review":
                score += 1  # always worth naming, never first
            scored.append({**design, "fit": score})

        scored.sort(key=lambda item: item["fit"], reverse=True)
        return {
            "designs": scored,
            "note_en": "These are designs that could address a question of this shape. The ranking is "
            "a heuristic on wording and is not a recommendation for a specific study.",
            "note_fa": "این‌ها طرح‌هایی هستند که می‌توانند پرسشی با این شکل را پاسخ دهند. رتبه‌بندی "
            "یک ابتکار بر پایه wording است و توصیه‌ای برای یک مطالعه خاص نیست.",
            "synthesis_performed": False,
        }

    # ----------------------------------------------------------- checklist

    def checklist(self, design_id: str | None = None) -> dict[str, Any]:
        items = list(BASE_CHECKLIST)
        design = next((d for d in DESIGNS if d["id"] == design_id), None)
        design_items: list[dict[str, str]] = []

        if design_id == "rct":
            design_items = [
                {"en": "Randomisation method and allocation concealment", "fa": "روش تصادفی‌سازی و پنهان‌سازی تخصیص"},
                {"en": "Blinding: who was blinded and who was not", "fa": "کورسازی: چه کسی کور بود و چه کسی نبود"},
                {"en": "Pre-specified analysis plan and any deviations", "fa": "برنامه تحلیل پیش‌تعیین‌شده و هر انحراف"},
                {"en": "Intention-to-treat and per-protocol analyses both reported", "fa": "گزارش هر دو تحلیل قصد-درمان و پروتکل"},
            ]
        elif design_id == "cohort":
            design_items = [
                {"en": "How the cohort was assembled and followed", "fa": "نحوه تشکیل و پیگیری کوهورت"},
                {"en": "Loss to follow-up and how it was handled", "fa": "از دست رفتن پیگیری و نحوه برخورد"},
                {"en": "Confounder selection, stated before analysis", "fa": "انتخاب مخدوش‌کننده، پیش از تحلیل بیان‌شده"},
            ]
        elif design_id == "diagnostic_accuracy":
            design_items = [
                {"en": "Reference standard and whether it was applied to all", "fa": "استاندارد مرجع و اعمال آن بر همه"},
                {"en": "Spectrum of patients and spectrum bias", "fa": "طیف بیماران و سوگیری طیف"},
                {"en": "Blinding between index test and reference standard", "fa": "کورسازی میان آزمون شاخص و استاندارد مرجع"},
            ]
        elif design_id == "systematic_review":
            design_items = [
                {"en": "Search strategy, databases and date of search", "fa": "راهبرد جست‌وجو، پایگاه‌ها و تاریخ جست‌وجو"},
                {"en": "Risk-of-bias assessment method for included studies", "fa": "روش ارزیابی خطر سوگیری مطالعات وارد‌شده"},
                {"en": "Heterogeneity assessment and pre-specified subgroup analyses", "fa": "ارزیابی ناهمگونی و تحلیل‌های زیرگروهی پیش‌تعیین‌شده"},
            ]

        return {
            "design": design,
            "base_items": items,
            "design_items": design_items,
            "note_en": "A reporting checklist, not a quality score. The platform does not grade a study.",
            "note_fa": "سیاهه گزارش‌دهی، نه امتیاز کیفیت. پلتفرم به مطالعه نمره نمی‌دهد.",
            "synthesis_performed": False,
        }

    # -------------------------------------------------------------- refusals

    def capabilities(self) -> dict[str, Any]:
        return {
            "assists_with": [
                {"en": "Structuring a question into PICO and naming what is missing", "fa": "ساختاردهی پرسش به PICO و نام‌بردن از آنچه غایب است"},
                {"en": "Naming designs that could answer a question of this shape", "fa": "نام‌بردن از طرح‌هایی که می‌توانند چنین پرسشی را پاسخ دهند"},
                {"en": "Listing the statistics those designs report", "fa": "فهرست آماره‌هایی که آن طرح‌ها گزارش می‌کنند"},
                {"en": "Listing reporting items a study would need", "fa": "فهرست اقلام گزارش‌دهی که یک مطالعه نیاز دارد"},
            ],
            "does_not": [
                {"en": "Pool an effect across studies", "fa": "تجمیع اثر در مطالعات"},
                {"en": "Compute heterogeneity statistics", "fa": "محاسبه آماره ناهمگونی"},
                {"en": "Judge the risk of bias of a specific study", "fa": "داوری خطر سوگیری یک مطالعه خاص"},
                {"en": "Retrieve trial-level data", "fa": "بازیابی داده در سطح کارآزمایی"},
                {"en": "Search the literature", "fa": "جست‌وجوی متون"},
            ],
            "reason": {
                "en": "The platform holds guideline-level evidence documents, not trial-level datasets. A "
                "synthesis without the underlying trials would be an invented number, and an invented "
                "I² is indistinguishable from a computed one to anyone reading the output.",
                "fa": "پلتفرم اسناد شواهد در سطح راهنما دارد، نه مجموعه‌داده در سطح کارآزمایی. سنتزی بدون "
                "کارآزمایی‌های زیربنایی یک عدد ساختگی خواهد بود، و I² ساختگی برای هر خواننده خروجی از "
                "محاسبه‌شده قابل تشخیص نیست.",
            },
        }
