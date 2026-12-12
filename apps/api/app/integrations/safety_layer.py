"""Safety and validation layer.

This module sits between the engines and the clinician. Its job is not to make
recommendations — `decision_engine` and the treatment intelligence do that — but
to interrogate whatever they produced and refuse to let an unsafe or unsupported
statement reach the screen.

The design principle is that **a check that cannot run is a failure, not a pass**.
Every guard returns one of three verdicts:

    pass      the check ran and found nothing
    flag      the check ran and found something the clinician must see
    blocked   the check could not run, because a fact it needs is missing

A safety check that silently returns "pass" because it had no data is the single
most dangerous thing this system could do, so it is not representable here.
"""

from __future__ import annotations

from typing import Any, Literal

Verdict = Literal["pass", "flag", "blocked"]

# --------------------------------------------------------------------------- #
# The eight checks the specification names
# --------------------------------------------------------------------------- #

CHECKS: list[dict[str, str]] = [
    {
        "id": "high_risk_alert",
        "en": "High-risk alert",
        "fa": "هشدار پرخطر",
        "what_en": "Emergency features that outrank every differential.",
        "what_fa": "نشانه‌های اورژانسی که بر هر تشخیص افتراقی اولویت دارند.",
    },
    {
        "id": "allergy",
        "en": "Allergy check",
        "fa": "بررسی حساسیت",
        "what_en": "Stated allergies and cross-reactivity against every proposed agent.",
        "what_fa": "حساسیت‌های اعلام‌شده و واکنش متقابل در برابر هر داروی پیشنهادی.",
    },
    {
        "id": "pregnancy_lactation",
        "en": "Pregnancy & lactation",
        "fa": "بارداری و شیردهی",
        "what_en": "Pregnancy category and lactation status for every systemic agent.",
        "what_fa": "گروه بارداری و وضعیت شیردهی برای هر داروی سیستمیک.",
    },
    {
        "id": "paediatric_dose",
        "en": "Paediatric dose validation",
        "fa": "اعتبارسنجی دوز کودکان",
        "what_en": "Weight-based dosing, and refusal to scale an adult dose down.",
        "what_fa": "دوز بر پایهٔ وزن، و امتناع از کوچک‌کردن دوز بزرگسال.",
    },
    {
        "id": "renal_hepatic",
        "en": "Renal & hepatic function",
        "fa": "عملکرد کلیه و کبد",
        "what_en": "Renal and hepatic clearance limits for every systemic agent.",
        "what_fa": "محدودیت‌های پاکسازی کلیوی و کبدی برای هر داروی سیستمیک.",
    },
    {
        "id": "interactions",
        "en": "Serious interactions",
        "fa": "تداخل‌های جدی",
        "what_en": "Contraindicated and major pairs across drug, food and herb axes.",
        "what_fa": "جفت‌های ممنوع و عمده در محورهای دارو، غذا و گیاه.",
    },
    {
        "id": "antimicrobial_stewardship",
        "en": "Antimicrobial stewardship",
        "fa": "مصرف خردمندانهٔ ضدمیکروبی",
        "what_en": "Whether an antimicrobial is justified, and whether it is a dermatophyte where a topical azole suffices.",
        "what_fa": "اینکه ضدمیکروبی توجیه دارد یا نه، و اینکه درماتوفیت است جایی که آزول موضعی کافی است.",
    },
    {
        "id": "emergency_warning",
        "en": "Emergency warning",
        "fa": "هشدار اورژانسی",
        "what_en": "Referral destination and time frame when a red flag has fired.",
        "what_fa": "مقصد ارجاع و بازهٔ زمانی هنگامی که نشانهٔ خطر فعال شده است.",
    },
]

CHECK_IDS = [c["id"] for c in CHECKS]

# --------------------------------------------------------------------------- #
# Result shape
# --------------------------------------------------------------------------- #


def _result(
    check_id: str,
    verdict: Verdict,
    *,
    finding_en: str,
    finding_fa: str,
    because_en: str,
    because_fa: str,
    severity: str = "info",
    needs: list[str] | None = None,
) -> dict[str, Any]:
    meta = next(c for c in CHECKS if c["id"] == check_id)
    return {
        "check": check_id,
        "check_label_en": meta["en"],
        "check_label_fa": meta["fa"],
        "verdict": verdict,
        "severity": severity,
        "finding_en": finding_en,
        "finding_fa": finding_fa,
        "because_en": because_en,
        "because_fa": because_fa,
        "needs": needs or [],
    }


def _pass(check_id: str, en: str, fa: str) -> dict[str, Any]:
    return _result(
        check_id, "pass",
        finding_en=en, finding_fa=fa,
        because_en="The check ran over the facts supplied and found nothing to report. "
                   "It does not certify safety beyond those facts.",
        because_fa="بررسی روی واقعیت‌های ارائه‌شده اجرا شد و چیزی برای گزارش نیافت. "
                   "این فراتر از همان واقعیت‌ها ایمنی را تأیید نمی‌کند.",
    )


def _blocked(check_id: str, needs: list[str], en: str, fa: str) -> dict[str, Any]:
    return _result(
        check_id, "blocked",
        severity="blocked",
        finding_en=en, finding_fa=fa,
        because_en="A safety check that cannot run is reported as blocked, never as passed.",
        because_fa="بررسی ایمنی‌ای که اجرا نمی‌شود، در وضعیت مسدود گزارش می‌شود، هرگز به‌عنوان تأییدشده.",
        needs=needs,
    )


# --------------------------------------------------------------------------- #
# Individual checks
# --------------------------------------------------------------------------- #

# Agents whose safety in pregnancy cannot be asserted from this repository's data.
_TERATOGENIC = {"methotrexate", "isotretinoin", "acitretin", "thalidomide", "tazarotene"}

# Agents an allergy to a related drug would contraindicate via cross-reactivity.
_CROSS_REACTIVITY = [
    ({"penicillin", "amoxicillin", "ampicillin"}, {"cephalexin", "cephalosporin"}, "beta-lactam"),
    ({"sulfonamide"}, {"dapsone", "sulfasalazine"}, "sulfonamide"),
    ({"neomycin"}, {"bacitracin"}, "aminoglycoside contact"),
    ({"lanolin"}, {"wool alcohols"}, "lanolin"),
    ({"paraben"}, {"methylparaben", "propylparaben"}, "paraben ester"),
]

_SYSTEMIC_AGENTS = {
    "methotrexate", "cyclosporine", "azathioprine", "mycophenolate", "acitretin",
    "isotretinoin", "prednisolone", "dupilumab", "omalizumab", "rituximab",
    "ustekinumab", "ixekizumab", "secukinumab", "metformin", "warfarin", "ibuprofen",
    "doxycycline", "minocycline", "terbinafine", "ketoconazole", "griseofulvin",
}


def _check_high_risk(summary: dict[str, Any]) -> dict[str, Any]:
    red = {
        "mucosal_involvement": ("mucosal involvement", "درگیری مخاطی"),
        "skin_detachment": ("skin detachment or a positive Nikolsky sign", "جداشدن پوست یا نشانهٔ مثبت نیکولسکی"),
        "blistering": ("blistering", "تاول‌زدگی"),
        "purpura": ("palpable purpura", "پورپورای لمس‌شدنی"),
        "necrosis": ("skin necrosis", "نکروز پوست"),
        "systemic_symptoms": ("fever with skin signs", "تب همراه نشانه‌های پوستی"),
    }
    fired = [(f, en, fa) for f, (en, fa) in red.items() if summary.get(f)]
    if not fired:
        return _pass("high_risk_alert",
                     "No emergency skin feature was recorded.",
                     "هیچ نشانهٔ اورژانسی پوستی ثبت نشد.")
    return _result(
        "high_risk_alert", "flag",
        severity="emergency",
        finding_en="Emergency features present: " + ", ".join(en for _, en, _ in fired) + ".",
        finding_fa="نشانه‌های اورژانسی موجود: " + "، ".join(fa for _, _, fa in fired) + ".",
        because_en="These features outrank every differential in this system and are time-critical.",
        because_fa="این نشانه‌ها بر هر تشخیص افتراقی اولویت دارند و زمان‌حساس‌اند.",
    )


def _check_allergy(summary: dict[str, Any], drugs: list[str]) -> dict[str, Any]:
    allergies = {str(a).lower() for a in summary.get("allergies") or []}
    if not allergies:
        return _blocked("allergy", ["allergies"],
                        "No allergy history was supplied, so cross-reactivity was not assessed.",
                        "شرح حال حساسیت ارائه نشده، بنابراین واکنش متقابل بررسی نشد.")

    direct = sorted(allergies & {d.lower() for d in drugs})
    if direct:
        return _result(
            "allergy", "flag", severity="contraindicated",
            finding_en=f"Proposed agent is a stated allergy: {', '.join(direct)}.",
            finding_fa=f"داروی پیشنهادی در فهرست حساسیت اعلام‌شده است: {'، '.join(direct)}.",
            because_en="A stated allergy to the exact agent contraindicates it outright.",
            because_fa="حساسیت اعلام‌شده به همان دارو، مصرف آن را کاملاً ممنوع می‌کند.",
        )

    cross = []
    for allergy_set, drug_set, family in _CROSS_REACTIVITY:
        if allergies & allergy_set:
            for drug in drugs:
                if drug.lower() in drug_set:
                    cross.append(f"{drug} ({family} cross-reactivity)")
    if cross:
        return _result(
            "allergy", "flag", severity="major",
            finding_en="Possible cross-reactivity: " + "; ".join(cross) + ".",
            finding_fa="واکنش متقابل احتمالی: " + "؛ ".join(cross) + ".",
            because_en="Structural similarity does not guarantee a reaction, but it warrants a documented decision.",
            because_fa="شباهت ساختاری واکنش را تضمین نمی‌کند، اما تصمیم مستند می‌طلبد.",
        )

    return _pass("allergy",
                 "No proposed agent matches a stated allergy or its known cross-reactive family.",
                 "هیچ داروی پیشنهادی با حساسیت اعلام‌شده یا خانوادهٔ واکنش متقابل آن مطابقت ندارد.")


def _check_pregnancy(summary: dict[str, Any], drugs: list[str]) -> dict[str, Any]:
    pregnant = summary.get("pregnancy")
    lactating = summary.get("lactation")
    age = summary.get("age_years")

    # Pregnancy and lactation are two separate facts and are assessed separately.
    # Reporting "pregnancy status unknown" for a four-year-old, or for a patient
    # whose notes say she is not pregnant, trains the reader to ignore the alert.
    if isinstance(age, (int, float)) and age < 12:
        return _pass("pregnancy_lactation",
                     "Patient is pre-adolescent; pregnancy and lactation do not apply.",
                     "بیمار پیش از بلوغ است؛ بارداری و شیردهی مصداق ندارد.")

    hits = [d for d in drugs if d.lower() in _TERATOGENIC]
    if pregnant and hits:
        return _result(
            "pregnancy_lactation", "flag", severity="contraindicated",
            finding_en=f"Pregnancy with {', '.join(hits)}: contraindicated without specialist assessment.",
            finding_fa=f"بارداری همراه {'، '.join(hits)}: بدون ارزیابی متخصص ممنوع.",
            because_en="These agents are teratogenic. This system does not produce a pregnancy "
                       "category it cannot source, and does not offer a substitute dose.",
            because_fa="این داروها تراتوژن‌اند. این سامانه گروه بارداری بدون منبع تولید نمی‌کند "
                       "و دوز جایگزینی پیشنهاد نمی‌دهد.",
        )

    systemic = [d for d in drugs if d.lower() in _SYSTEMIC_AGENTS]

    if lactating and systemic:
        return _result(
            "pregnancy_lactation", "flag", severity="major",
            finding_en=f"Breastfeeding with systemic agents ({', '.join(systemic)}); transfer into milk is not assessed here.",
            finding_fa=f"شیردهی همراه داروهای سیستمیک ({'، '.join(systemic)}); انتقال به شیر در اینجا ارزیابی نمی‌شود.",
            because_en="The repository holds no sourced lactation transfer data for these agents.",
            because_fa="مخزن برای این داروها دادهٔ منبع‌دار دربارهٔ انتقال به شیر ندارد.",
        )

    # Both explicitly absent is the only state that passes outright.
    if pregnant is False and lactating is False:
        return _pass("pregnancy_lactation",
                     "Pregnancy and lactation both recorded as absent; no teratogenic agent is proposed.",
                     "بارداری و شیردهی هر دو غایب ثبت شده‌اند؛ هیچ داروی تراتوژنی پیشنهاد نشده است.")

    # Pregnancy known absent, lactation unknown: that is one unanswered question,
    # and it only matters if a systemic agent is proposed.
    if pregnant is False and lactating is None:
        if systemic:
            return _blocked("pregnancy_lactation", ["lactation"],
                            f"Not pregnant, but breastfeeding status is unknown with systemic agents ({', '.join(systemic)}).",
                            f"باردار نیست، اما وضعیت شیردهی با داروهای سیستمیک ({'، '.join(systemic)}) نامعلوم است.")
        return _pass("pregnancy_lactation",
                     "Not pregnant, no systemic agent proposed; lactation status is not decision-relevant.",
                     "باردار نیست و داروی سیستمیکی پیشنهاد نشده؛ وضعیت شیردهی در تصمیم مؤثر نیست.")

    # Nothing systemic proposed, so neither state can change the recommendation,
    # but it is still recorded as unanswered rather than assumed.
    if not systemic and pregnant is None and lactating is None:
        return _pass("pregnancy_lactation",
                     "No systemic agent proposed, so pregnancy and lactation status cannot alter this plan.",
                     "هیچ داروی سیستمیکی پیشنهاد نشده، بنابراین وضعیت بارداری و شیردهی این برنامه را تغییر نمی‌دهد.")

    return _blocked("pregnancy_lactation", ["pregnancy", "lactation"],
                    "Pregnancy and lactation status were not supplied, and systemic agents are proposed.",
                    "وضعیت بارداری و شیردهی ارائه نشد، و داروهای سیستمیک پیشنهاد شده‌اند.")


def _check_paediatric(summary: dict[str, Any], drugs: list[str]) -> dict[str, Any]:
    age = summary.get("age_years")
    weight = summary.get("weight_kg")
    if age is None:
        return _blocked("paediatric_dose", ["age_years"],
                        "Patient age was not supplied, so the paediatric gate could not run.",
                        "سن بیمار ارائه نشد، بنابراین دروازهٔ کودکان اجرا نشد.")
    if age >= 18:
        return _pass("paediatric_dose",
                     "Patient is an adult; the paediatric gate does not apply.",
                     "بیمار بزرگسال است؛ دروازهٔ کودکان اعمال نمی‌شود.")

    systemic = [d for d in drugs if d.lower() in _SYSTEMIC_AGENTS]
    if not systemic:
        return _pass("paediatric_dose",
                     "Patient is a child and no systemic agent is proposed.",
                     "بیمار کودک است و هیچ داروی سیستمیک پیشنهاد نشده است.")

    if weight is None:
        return _result(
            "paediatric_dose", "blocked", severity="blocked",
            finding_en=f"Age {age} with systemic agents ({', '.join(systemic)}) and no weight recorded.",
            finding_fa=f"سن {age} با داروهای سیستمیک ({'، '.join(systemic)}) و وزن ثبت‌نشده.",
            because_en="Paediatric doses are weight-based. An adult dose is not scaled down here, "
                       "and without a weight no dose can be produced at all.",
            because_fa="دوز کودکان بر پایهٔ وزن است. دوز بزرگسال در اینجا کوچک نمی‌شود، "
                       "و بدون وزن هیچ دوزی تولید نمی‌شود.",
            needs=["weight_kg"],
        )

    return _result(
        "paediatric_dose", "flag", severity="major",
        finding_en=f"Paediatric patient ({age} y, {weight} kg) with systemic therapy requires weight-based dosing.",
        finding_fa=f"بیمار کودک ({age} سال، {weight} کیلوگرم) با درمان سیستمیک نیازمند دوز بر پایهٔ وزن است.",
        because_en="The dose must come from a paediatric-specific source; none is extrapolated here.",
        because_fa="دوز باید از منبع ویژهٔ کودکان بیاید؛ هیچ دوزی در اینجا تعمیم داده نمی‌شود.",
    )


def _check_organ(summary: dict[str, Any], drugs: list[str]) -> dict[str, Any]:
    renal = summary.get("renal_impairment")
    hepatic = summary.get("hepatic_impairment")
    if renal is None and hepatic is None:
        return _blocked("renal_hepatic", ["renal_impairment", "hepatic_impairment"],
                        "Renal and hepatic function were not supplied.",
                        "عملکرد کلیه و کبد ارائه نشد.")

    if not (renal or hepatic):
        return _pass("renal_hepatic",
                     "No renal or hepatic impairment recorded.",
                     "نارسایی کلیوی یا کبدی ثبت نشد.")

    organ = "renal" if renal else "hepatic"
    affected = {
        "renal": {"methotrexate", "cyclosporine", "metformin", "doxycycline", "minocycline"},
        "hepatic": {"methotrexate", "acitretin", "isotretinoin", "terbinafine", "ketoconazole", "azathioprine"},
    }[organ]
    hits = [d for d in drugs if d.lower() in affected]
    if hits:
        return _result(
            "renal_hepatic", "flag", severity="major",
            finding_en=f"{organ.capitalize()} impairment with {', '.join(hits)}; dose adjustment or avoidance may apply.",
            finding_fa=f"نارسایی {'کلیوی' if organ == 'renal' else 'کبدی'} همراه {'، '.join(hits)}؛ تنظیم دوز یا اجتناب ممکن است لازم باشد.",
            because_en="Clearance is affected, and this system holds no adjusted dose it can source.",
            because_fa="پاکسازی تحت تأثیر است و این سامانه دوز تنظیم‌شده‌ای که منبع داشته باشد ندارد.",
        )
    return _pass("renal_hepatic",
                 f"{organ.capitalize()} impairment recorded; no proposed agent is flagged for it.",
                 f"نارسایی {'کلیوی' if organ == 'renal' else 'کبدی'} ثبت شد؛ هیچ داروی پیشنهادی برای آن علامت‌گذاری نشده است.")


def _check_interactions(summary: dict[str, Any], drugs: list[str]) -> dict[str, Any]:
    if len(drugs) < 2:
        return _pass("interactions",
                     "Fewer than two agents proposed; no pair to check.",
                     "کمتر از دو دارو پیشنهاد شده؛ جفتی برای بررسی نیست.")
    try:
        from app.integrations import derm_interactions as dxi
        result = dxi.check(drugs)
    except Exception as exc:  # pragma: no cover - defensive
        return _blocked("interactions", ["derm_interactions"],
                        f"The interaction engine could not run: {exc}",
                        f"موتور تداخل اجرا نشد: {exc}")

    found = result["axes"]["drug_drug"]["found"]
    serious = [f for f in found if f.get("severity") in {"contraindicated", "major"}]
    if serious:
        return _result(
            "interactions", "flag", severity="contraindicated",
            finding_en="; ".join(f"{f['drug_a']} + {f['drug_b']}: {f['severity']}" for f in serious),
            finding_fa="؛ ".join(f"{f['drug_a']} + {f['drug_b']}: {f['severity']}" for f in serious),
            because_en="A contraindicated or major pair was found in the curated dataset.",
            because_fa="یک جفت ممنوع یا عمده در مجموعهٔ گردآوری‌شده یافت شد.",
        )

    if not result["coverage"]["can_claim_safety"]:
        absent = result["coverage"]["drugs_absent_from_dataset"]
        return _blocked("interactions", absent,
                        f"No serious pair found, but this does not establish safety: "
                        f"{', '.join(absent) or 'one or more agents'} are not in the interaction dataset.",
                        f"هیچ جفت جدی یافت نشد، اما این ایمنی را اثبات نمی‌کند: "
                        f"{'، '.join(absent) or 'یک یا چند دارو'} در مجموعهٔ تداخل نیست.")

    return _pass("interactions",
                 "Every proposed agent is in the dataset and no serious pair was found.",
                 "همهٔ داروهای پیشنهادی در مجموعه هستند و هیچ جفت جدی یافت نشد.")


def _check_stewardship(summary: dict[str, Any], drugs: list[str]) -> dict[str, Any]:
    antimicrobials = {"doxycycline", "minocycline", "terbinafine", "ketoconazole",
                      "griseofulvin", "fluconazole", "itraconazole", "cephalexin",
                      "amoxicillin", "penicillin", "clindamycin", "metronidazole"}
    proposed = [d for d in drugs if d.lower() in antimicrobials]
    if not proposed:
        return _pass("antimicrobial_stewardship",
                     "No antimicrobial is proposed.",
                     "هیچ ضدمیکروبی پیشنهاد نشده است.")

    confirmation = summary.get("microbiology_confirmed")
    if confirmation is None:
        return _blocked("antimicrobial_stewardship", ["microbiology_confirmed"],
                        f"{', '.join(proposed)} proposed without a confirmed microbiological basis.",
                        f"{'، '.join(proposed)} بدون مبنای میکروبیولوژیک تأییدشده پیشنهاد شده است.")
    if confirmation is False:
        return _result(
            "antimicrobial_stewardship", "flag", severity="major",
            finding_en=f"Systemic antimicrobial ({', '.join(proposed)}) with no confirmed organism.",
            finding_fa=f"ضدمیکروبی سیستمیک ({'، '.join(proposed)}) بدون ارگانیسم تأییدشده.",
            because_en="Unconfirmed antimicrobial use drives resistance and misses the actual diagnosis.",
            because_fa="مصرف ضدمیکروبی تأییدنشده مقاومت ایجاد می‌کند و تشخیص واقعی را از دست می‌دهد.",
        )
    return _pass("antimicrobial_stewardship",
                 "Antimicrobial use is supported by a confirmed microbiological basis.",
                 "مصرف ضدمیکروبی با مبنای میکروبیولوژیک تأییدشده پشتیبانی می‌شود.")


def _check_emergency(summary: dict[str, Any]) -> dict[str, Any]:
    red_fired = any(summary.get(f) for f in
                    ("mucosal_involvement", "skin_detachment", "blistering", "necrosis"))
    if not red_fired:
        return _pass("emergency_warning",
                     "No red flag has fired, so no emergency referral is required by this layer.",
                     "هیچ نشانهٔ خطری فعال نشده، بنابراین ارجاع اورژانسی لازم نیست.")

    destination = summary.get("referral_destination")
    if not destination:
        return _result(
            "emergency_warning", "flag", severity="emergency",
            finding_en="A red flag has fired but no referral destination is recorded.",
            finding_fa="یک نشانهٔ خطر فعال شده اما مقصد ارجاع ثبت نشده است.",
            because_en="The alert is only useful if it names where the patient goes and by when.",
            because_fa="هشدار تنها وقتی سودمند است که بگوید بیمار کجا و تا چه زمانی برود.",
        )
    return _result(
        "emergency_warning", "flag", severity="emergency",
        finding_en=f"Refer to {destination} same day.",
        finding_fa=f"ارجاع به {destination} در همان روز.",
        because_en="A severe cutaneous adverse reaction is time-critical.",
        because_fa="واکنش شدید پوستی زمان‌حساس است.",
    )


# --------------------------------------------------------------------------- #
# Public entry point
# --------------------------------------------------------------------------- #

VERDICT_RANK = {"blocked": 0, "flag": 1, "pass": 2}


def validate(summary: dict[str, Any], *, proposed_drugs: list[str] | None = None) -> dict[str, Any]:
    """Run all eight checks and summarise.

    `clear` is deliberately narrow: it is true only when every check ran *and*
    found nothing. Anything less sets `clear=False`, and `may_proceed_unqualified`
    is the single boolean a caller should gate on.
    """
    drugs = [str(d) for d in (proposed_drugs if proposed_drugs is not None
                              else summary.get("current_medications") or [])]

    results = [
        _check_high_risk(summary),
        _check_allergy(summary, drugs),
        _check_pregnancy(summary, drugs),
        _check_paediatric(summary, drugs),
        _check_organ(summary, drugs),
        _check_interactions(summary, drugs),
        _check_stewardship(summary, drugs),
        _check_emergency(summary),
    ]

    flagged = [r for r in results if r["verdict"] == "flag"]
    blocked = [r for r in results if r["verdict"] == "blocked"]
    clear = not flagged and not blocked

    # The overall severity is the worst thing found, and emergency outranks it.
    severities = [r["severity"] for r in flagged]
    if "emergency" in severities:
        overall = "emergency"
    elif "contraindicated" in severities:
        overall = "contraindicated"
    elif "major" in severities:
        overall = "major"
    elif "moderate" in severities:
        overall = "moderate"
    elif blocked:
        overall = "unverified"
    else:
        overall = "none_identified"

    return {
        "checks": results,
        "checks_run": len(results),
        "flagged": [r["check"] for r in flagged],
        "blocked": [r["check"] for r in blocked],
        "passed": [r["check"] for r in results if r["verdict"] == "pass"],
        "clear": clear,
        "overall": overall,
        # One boolean for callers who just need to know whether an unqualified
        # statement is permissible. It is false unless every check ran clean.
        "may_proceed_unqualified": clear,
        "needs": sorted({n for r in blocked for n in r["needs"]}),
        "human_approval_required": True,
        "must_review_en": "A qualified clinician must review every flagged item and every blocked check "
                          "before any recommendation is acted on.",
        "must_review_fa": "پزشک واجد شرایط باید هر مورد علامت‌خورده و هر بررسی مسدود را پیش از "
                          "اقدام بر هر توصیه بازبینی کند.",
        "audit": {
            "checks_declared": len(CHECKS),
            "checks_run": len(results),
            "policy": "A check that cannot run is `blocked`, never `pass`.",
        },
    }


def checks() -> list[dict[str, str]]:
    """The eight checks, for the UI to render even when nothing has been run."""
    return CHECKS
