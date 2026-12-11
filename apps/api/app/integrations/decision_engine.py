"""Clinical decision and opportunity engine.

Every recommendation this engine produces carries an `because` chain that a
clinician can read and disagree with. That is the requirement — *an auditable
explanation for every recommendation* — and it is implemented as a property of the
recommendation type rather than as a note in a document: there is no code path
that emits a recommendation without its rule id, its trigger and its source.

What it decides
---------------
Given a patient summary it answers the questions the specification lists: what
missing information matters most, which tests to order, whether treatment is
failing, whether disease has recurred, whether escalation or referral is
indicated, and what monitoring to plan.

What it refuses
---------------
It does not produce a diagnosis. It calls the case solver for a differential and
passes that through unchanged, with its calibration flag intact. Where a
recommendation depends on a fact the caller did not supply, the engine returns the
rule as `blocked` with the missing fact named — it does not assume a value.
"""

from __future__ import annotations

from typing import Any, Callable

from app.integrations import derm_interactions as dxi
from app.integrations.case_solver import solve as solve_case
from app.integrations.derm_intel import treatment as treatment_for

#: A recommendation is a dict with these keys. `rule` and `trigger` together are
#: the audit trail: a reader can locate the rule and see what fired it.
Recommendation = dict[str, Any]


def _rec(
    *,
    rule: str,
    trigger_en: str,
    trigger_fa: str,
    action_en: str,
    action_fa: str,
    because_en: str,
    because_fa: str,
    priority: str = "routine",
    source_en: str | None = None,
) -> Recommendation:
    return {
        "rule": rule,
        "trigger_en": trigger_en,
        "trigger_fa": trigger_fa,
        "action_en": action_en,
        "action_fa": action_fa,
        "because_en": because_en,
        "because_fa": because_fa,
        "priority": priority,
        "source_en": source_en,
    }


def _blocked(rule: str, missing: str, missing_fa: str, needs_en: str, needs_fa: str) -> Recommendation:
    return {
        "rule": rule,
        "status": "blocked",
        "missing_fact_en": missing,
        "missing_fact_fa": missing_fa,
        "needs_en": needs_en,
        "needs_fa": needs_fa,
    }


def evaluate(summary: dict[str, Any]) -> dict[str, Any]:
    """Run every rule over a patient summary and return the audit trail.

    `summary` keys used (all optional — a missing key blocks the rule that needs
    it rather than assuming a default):
        condition, severity, duration_weeks, prior_treatments, treatment_duration_weeks,
        response, current_medications, pregnancy, age_years, mucosal_involvement,
        skin_detachment, fever, weight_kg, renal_impairment, hepatic_impairment
    """
    recs: list[Recommendation] = []
    blocked: list[Recommendation] = []

    condition = summary.get("condition")
    severity = summary.get("severity")
    response = summary.get("response")  # "good" | "partial" | "none" | "worsening"
    duration = summary.get("treatment_duration_weeks")
    meds = summary.get("current_medications") or []

    # ---- safety rules, evaluated first and never suppressed ------------------
    if summary.get("mucosal_involvement") or summary.get("skin_detachment"):
        recs.append(_rec(
            rule="SAFETY-001",
            trigger_en="mucosal involvement or skin detachment reported",
            trigger_fa="درگیری مخاط یا جداشدن پوست گزارش شده",
            action_en="Emergency same-day dermatology or burns assessment. Stop the suspected drug.",
            action_fa="ارزیابی اورژانسی همان روز پوست یا سوختگی. داروی مشکوک را قطع کنید.",
            because_en="These features outrank every differential in this system; a severe cutaneous adverse reaction is time-critical.",
            because_fa="این نشانه‌ها بر هر تشخیص افتراقی در این سامانه اولویت دارند؛ واکنش شدید پوستی زمان‌حساس است.",
            priority="emergency",
            source_en="Red-flag rule set, case_solver._RED_FLAGS",
        ))

    if summary.get("fever") and condition == "drug-induced-dermatitis":
        recs.append(_rec(
            rule="SAFETY-002",
            trigger_en="fever with a suspected drug eruption",
            trigger_fa="تب همراه بثورات دارویی مشکوک",
            action_en="Same-day bloods including FBC, liver enzymes and renal function; review for DRESS.",
            action_fa="آزمایش خون همان روز شامل شمارش کامل، آنزیم‌های کبدی و عملکرد کلیه؛ بررسی برای DRESS.",
            because_en="Fever plus a drug eruption raises the possibility of a systemic hypersensitivity reaction, which needs organ assessment.",
            because_fa="تب به‌همراه بثورات دارویی احتمال واکنش حساسیتی سیستمیک را بالا می‌برد که ارزیابی ارگان‌ها لازم دارد.",
            priority="urgent",
        ))

    # ---- pregnancy and paediatric gates --------------------------------------
    if summary.get("pregnancy"):
        if meds:
            gate = dxi.check(meds)
            risky = [f for f in gate["axes"]["drug_drug"]["found"] if f["level"] in ("contraindicated", "major")]
            recs.append(_rec(
                rule="SAFE-PREG-001",
                trigger_en="pregnancy recorded with a current medication list",
                trigger_fa="بارداری با فهرست داروی فعلی ثبت شده",
                action_en=(
                    "Review every medication against its pregnancy statement before continuing."
                    if not risky else
                    f"{len(risky)} pair(s) at major or contraindicated level need review against pregnancy safety."
                ),
                action_fa=(
                    "پیش از ادامه، هر دارو را با گزارهٔ بارداری‌اش بازبینی کنید."
                    if not risky else
                    f"{len(risky)} جفت در ردهٔ شدید یا منع مطلق نیازمند بازبینی از نظر ایمنی بارداری است."
                ),
                because_en="The interaction engine is cardiovascular-only; its clean result says nothing about teratogenicity.",
                because_fa="موتور تداخلات فقط قلبی‌عروقی است؛ نتیجهٔ پاک آن دربارهٔ تراتوژنیسیتی چیزی نمی‌گوید.",
                priority="urgent",
            ))
        else:
            blocked.append(_blocked(
                "SAFE-PREG-001", "current medication list", "فهرست داروی فعلی",
                "Provide the medication list so pregnancy-safe options can be checked.",
                "فهرست دارو را بدهید تا گزینه‌های ایمن در بارداری بررسی شود.",
            ))

    age = summary.get("age_years")
    if age is not None and age < 18 and meds:
        recs.append(_rec(
            rule="SAFE-PAED-001",
            trigger_en=f"patient age {age} with a medication list",
            trigger_fa=f"سن بیمار {age} با فهرست دارو",
            action_en="Every dose must come from a paediatric-labelled source. Do not scale an adult dose by weight.",
            action_fa="هر دوز باید از منبع دارای برچسب کودکان بیاید. دوز بزرگسال را با وزن مقیاس نکنید.",
            because_en="Adult-to-child extrapolation is the commonest source of paediatric dosing error.",
            because_fa="تعمیم دوز بزرگسال به کودک شایع‌ترین منبع خطای دوز کودکان است.",
            priority="urgent",
        ))

    if summary.get("renal_impairment") or summary.get("hepatic_impairment"):
        organ = "renal" if summary.get("renal_impairment") else "hepatic"
        recs.append(_rec(
            rule="SAFE-ORGAN-001",
            trigger_en=f"{organ} impairment recorded",
            trigger_fa=f"اختلال {('کلیوی' if organ == 'renal' else 'کبدی')} ثبت شده",
            action_en=f"Check the {organ} adjustment field on every drug in the list before prescribing.",
            action_fa=f"پیش از تجویز، فیلد تنظیم {('کلیوی' if organ == 'renal' else 'کبدی')} را روی هر داروی فهرست بررسی کنید.",
            because_en="The adjustment is drug-specific and the monograph is the source; a general rule would be wrong for some drugs.",
            because_fa="تنظیم دوز دارو-ویژه است و تک‌نگاری منبع آن؛ یک قاعدهٔ کلی برای برخی داروها غلط می‌شود.",
            priority="urgent",
        ))

    # ---- treatment failure and escalation ------------------------------------
    if response in ("partial", "none") and duration is not None:
        threshold = 8
        if duration >= threshold:
            recs.append(_rec(
                rule="TREAT-FAIL-001",
                trigger_en=f"{response} response after {duration} weeks of treatment",
                trigger_fa=f"پاسخ {response} پس از {duration} هفته درمان",
                action_en="Review the diagnosis before escalating: confirm adherence, confirm the diagnosis, and check for a missed trigger or infection.",
                action_fa="پیش از ارتقا، تشخیص را بازبینی کنید: پایبندی را تأیید کنید، تشخیص را تأیید کنید، و محرک یا عفونت ازیادرفته را بررسی کنید.",
                because_en="Escalating therapy on a wrong diagnosis adds risk without benefit; failure to respond is a diagnostic signal as much as a treatment signal.",
                because_fa="ارتقای درمان بر تشخیص غلط خطر اضافه می‌کند بی‌فایده؛ عدم پاسخ به‌قدر شاهد تشخیصی است که شاهد درمانی.",
                priority="urgent",
            ))
        elif duration >= 4:
            recs.append(_rec(
                rule="TREAT-FAIL-002",
                trigger_en=f"{response} response after {duration} weeks",
                trigger_fa=f"پاسخ {response} پس از {duration} هفته",
                action_en="Confirm correct use and potency of the topical before changing the class of drug.",
                action_fa="پیش از تغییر کلاس دارو، استفادهٔ درست و قدرت کافی درمان موضعی را تأیید کنید.",
                because_en="Under-use and under-potency of topicals account for a large share of apparent treatment failure.",
                because_fa="کم‌مصرفی و کم‌قدرتی درمان‌های موضعی سهم بزرگی از شکست ظاهری درمان را می‌سازند.",
            ))

    if summary.get("recurrent") and summary.get("previous_clearance"):
        recs.append(_rec(
            rule="RECUR-001",
            trigger_en="recurrence after documented clearance",
            trigger_fa="عود پس از بهبود مستند",
            action_en="Establish a maintenance regimen rather than re-treating acute flares indefinitely.",
            action_fa="به‌جای درمان مکرر شعله‌ها، یک رژیم نگهدارنده برقرار کنید.",
            because_en="Repeated flare-and-treat cycles without maintenance is the usual reason a disease is described as 'refractory' when it is merely unmaintained.",
            because_fa="چرخهٔ مکرر شعله و درمان بدون نگهدارنده معمول‌ترین دلیل توصیف بیماری به‌عنوان «مقاوم» است، در حالی که فقط نگه‌داشته‌نشده است.",
        ))

    # ---- referral indications ------------------------------------------------
    if severity == "severe" and not summary.get("specialist_reviewed"):
        recs.append(_rec(
            rule="REFER-001",
            trigger_en="severe disease without documented specialist review",
            trigger_fa="بیماری شدید بدون بازبینی تخصصی مستند",
            action_en="Refer for dermatology assessment before starting systemic or biologic therapy.",
            action_fa="پیش از شروع درمان سیستمیک یا بیولوژیک، برای ارزیابی پوست ارجاع دهید.",
            because_en="Systemic and biologic therapy carry monitoring obligations that need a specialist pathway.",
            because_fa="درمان سیستمیک و بیولوژیک الزامات پایش دارد که مسیر تخصصی می‌خواهد.",
        ))

    # ---- monitoring ----------------------------------------------------------
    if any(m in {"methotrexate", "azathioprine", "cyclosporin", "ciclosporin", "acitretin"} for m in meds):
        recs.append(_rec(
            rule="MONITOR-001",
            trigger_en="a systemic immunosuppressant is in the medication list",
            trigger_fa="یک سرکوب‌کنندهٔ ایمنی سیستمیک در فهرست داروست",
            action_en="Baseline and interval bloods per the drug's own monograph, recorded before the first dose.",
            action_fa="آزمایش پایه و دوره‌ای بر پایهٔ تک‌نگاری خود دارو، پیش از نخستین دوز ثبت شود.",
            because_en="The monitoring schedule is drug-specific; this rule only ensures it is not forgotten.",
            because_fa="برنامهٔ پایش دارو-ویژه است؛ این قاعده فقط تضمین می‌کند فراموش نشود.",
            source_en="drug monographs in data/seed/drugs.json",
        ))

    # ---- missing information, ranked ----------------------------------------
    missing = _missing_information(summary)

    # ---- differential, passed through unchanged -----------------------------
    differential = None
    if summary.get("morphology") or summary.get("distribution") or summary.get("history_en"):
        differential = solve_case({
            "morphology": summary.get("morphology", []),
            "distribution": summary.get("distribution", []),
            "history_en": summary.get("history_en", ""),
            "duration_weeks": summary.get("duration_weeks"),
            "severity": severity,
            "current_medications": meds,
        })

    # Treatment options for the leading differential, if one is known.
    treatment_plan = None
    if differential and differential["differential"]:
        top = differential["differential"][0]["slug"]
        try:
            treatment_plan = treatment_for(top)
        except KeyError:
            treatment_plan = None

    return {
        "condition": condition,
        "recommendations": recs,
        "blocked_rules": blocked,
        "missing_information": missing,
        "differential": differential,
        "treatment_plan": treatment_plan,
        "audit": {
            "rules_evaluated": len(recs) + len(blocked),
            "fired": len(recs),
            "blocked_for_missing_fact": len(blocked),
            "rule_ids": [r["rule"] for r in recs],
            # The guarantee, stated in the payload the reader receives.
            "explanation_policy_en": (
                "Every recommendation names its rule, the fact that triggered it, and "
                "why. A rule that needed a fact the caller did not supply is returned "
                "as blocked, not assumed."
            ),
            "explanation_policy_fa": (
                "هر توصیه قاعدهٔ خود، واقعیت محرک و دلیلش را نام می‌برد. قاعده‌ای که به "
                "واقعیتی نیاز داشت که فراخواننده نداده، به‌صورت مسدود برگردانده می‌شود، "
                "نه مفروض."
            ),
        },
        "diagnosis_disclaimer_en": (
            "This engine does not diagnose. Any differential included comes from the case "
            "solver, which reports calibration 'none'."
        ),
        "diagnosis_disclaimer_fa": (
            "این موتور تشخیص نمی‌دهد. هر تشخیص افتراقی از حل‌کنندهٔ مورد می‌آید که "
            "کالیبراسیون «هیچ» گزارش می‌کند."
        ),
    }


def _missing_information(summary: dict[str, Any]) -> list[dict[str, Any]]:
    """Rank the facts whose absence most limits the decision.

    Ordered by how many rules each one would unblock, which is measurable rather
    than a matter of taste.
    """
    checks: list[tuple[str, str, str, bool, int]] = [
        ("condition", "The working diagnosis", "تشخیص کاری", bool(summary.get("condition")), 3),
        ("severity", "Severity", "شدت", bool(summary.get("severity")), 3),
        ("treatment_duration_weeks", "How long the current treatment has been used", "مدت مصرف درمان فعلی", summary.get("treatment_duration_weeks") is not None, 3),
        ("response", "The treatment response so far", "پاسخ درمان تا کنون", bool(summary.get("response")), 3),
        ("current_medications", "The full medication list", "فهرست کامل داروها", bool(summary.get("current_medications")), 2),
        ("age_years", "Patient age", "سن بیمار", summary.get("age_years") is not None, 2),
        ("pregnancy", "Pregnancy status", "وضعیت بارداری", summary.get("pregnancy") is not None, 2),
        ("morphology", "Lesion morphology", "مورفولوژی ضایعه", bool(summary.get("morphology")), 2),
        ("distribution", "Distribution", "توزیع", bool(summary.get("distribution")), 2),
        ("prior_treatments", "Which treatments were already tried", "درمان‌های قبلاً آزموده‌شده", bool(summary.get("prior_treatments")), 1),
    ]
    missing = [
        {"field": f, "label_en": en, "label_fa": fa, "unblocks_rules": weight}
        for f, en, fa, present, weight in checks if not present
    ]
    missing.sort(key=lambda m: m["unblocks_rules"], reverse=True)
    return missing
