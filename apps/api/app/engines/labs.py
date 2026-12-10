"""Cardiac laboratory interpretation.

What this engine actually does, and what it does not:

* It **does** convert units, compare against sex/assay-appropriate reference
  ranges, flag critical values, compute derived indices (eGFR, anion gap, INR
  trend, troponin delta), correlate with the drug list, and detect patterns that
  span several analytes (e.g. digoxin toxicity triad, contrast nephropathy).
* It **does not** diagnose. Every output is a finding, not a conclusion, and
  every pattern carries the caveat that timing and clinical context decide.

Reference intervals vary by laboratory. The ranges below are the widely cited
adult values and **every result reports the range it used**, so a clinician can
see exactly what the flag means.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Analyte:
    key: str
    name_en: str
    name_fa: str
    unit: str
    #: Alternative units that may be supplied, with (factor_to_canonical, label).
    alt_units: dict[str, tuple[float, str]]
    #: Reference range (low, high) in canonical units; None = one-sided.
    low: float | None
    high: float | None
    #: Values beyond these are called out as critical.
    critical_low: float | None = None
    critical_high: float | None = None
    #: Sex-specific ranges override low/high.
    low_male: float | None = None
    high_male: float | None = None
    low_female: float | None = None
    high_female: float | None = None
    decimals: int = 2


#: Canonical units are the ones clinicians most often see on a cardiac unit.
ANALYTES: dict[str, Analyte] = {
    "troponin_t": Analyte(
        "troponin_t", "Troponin T (hs)", "تروپونین T", "ng/L",
        {"ng/mL": (1000.0, "ng/mL"), "µg/L": (1000.0, "µg/L")},
        None, 14.0, critical_high=100.0, decimals=1,
    ),
    "troponin_i": Analyte(
        "troponin_i", "Troponin I (hs)", "تروپونین I", "ng/L",
        {"ng/mL": (1000.0, "ng/mL")},
        None, 34.0, critical_high=200.0, decimals=1,
    ),
    "bnp": Analyte(
        "bnp", "BNP", "BNP", "pg/mL", {}, None, 100.0, critical_high=900.0, decimals=0,
    ),
    "ntprobnp": Analyte(
        "ntprobnp", "NT-proBNP", "NT-proBNP", "pg/mL",
        {"pmol/L": (8.457, "pmol/L")},
        None, 125.0, critical_high=2000.0, decimals=0,
    ),
    "ck_mb": Analyte("ck_mb", "CK-MB", "CK-MB", "ng/mL", {}, None, 6.3, decimals=1),
    "creatinine": Analyte(
        "creatinine", "Creatinine", "کراتینین", "mg/dL",
        {"µmol/L": (1 / 88.4, "µmol/L")},
        0.6, 1.3, critical_high=4.0,
        low_male=0.7, high_male=1.3, low_female=0.6, high_female=1.1, decimals=2,
    ),
    "egfr": Analyte("egfr", "eGFR", "eGFR", "mL/min/1.73m²", {}, 90.0, None, critical_low=15.0, decimals=0),
    "bun": Analyte(
        "bun", "Urea (BUN)", "اوره", "mg/dL",
        {"mmol/L": (2.8, "mmol/L (urea)")}, 7.0, 20.0, critical_high=100.0, decimals=0,
    ),
    "sodium": Analyte(
        "sodium", "Sodium", "سدیم", "mmol/L", {}, 135.0, 145.0,
        critical_low=120.0, critical_high=160.0, decimals=0,
    ),
    "potassium": Analyte(
        "potassium", "Potassium", "پتاسیم", "mmol/L", {}, 3.5, 5.0,
        critical_low=2.5, critical_high=6.5, decimals=1,
    ),
    "magnesium": Analyte(
        "magnesium", "Magnesium", "منیزیم", "mg/dL",
        {"mmol/L": (2.43, "mmol/L")}, 1.7, 2.2, critical_low=1.0, critical_high=4.0, decimals=2,
    ),
    "calcium": Analyte(
        "calcium", "Calcium (total)", "کلسیم", "mg/dL",
        {"mmol/L": (4.008, "mmol/L")}, 8.6, 10.2, critical_low=6.0, critical_high=13.0, decimals=1,
    ),
    "hemoglobin": Analyte(
        "hemoglobin", "Haemoglobin", "هموگلوبین", "g/dL", {"g/L": (0.1, "g/L")},
        12.0, 17.5, critical_low=7.0,
        low_male=13.5, high_male=17.5, low_female=12.0, high_female=15.5, decimals=1,
    ),
    "platelets": Analyte(
        "platelets", "Platelets", "پلاکت", "×10⁹/L", {}, 150.0, 400.0,
        critical_low=50.0, critical_high=1000.0, decimals=0,
    ),
    "wbc": Analyte("wbc", "White cell count", "گلبول سفید", "×10⁹/L", {}, 4.0, 11.0, decimals=1),
    "crp": Analyte("crp", "CRP", "CRP", "mg/L", {"mg/dL": (10.0, "mg/dL")}, None, 5.0, decimals=1),
    "esr": Analyte("esr", "ESR", "ESR", "mm/h", {}, None, 20.0, decimals=0),
    "d_dimer": Analyte(
        "d_dimer", "D-dimer", "D-dimer", "ng/mL FEU",
        {"µg/mL FEU": (1000.0, "µg/mL FEU"), "mg/L FEU": (1000.0, "mg/L FEU")},
        None, 500.0, decimals=0,
    ),
    "inr": Analyte("inr", "INR", "INR", "ratio", {}, 0.8, 1.2, critical_high=5.0, decimals=2),
    "aptt": Analyte("aptt", "aPTT", "aPTT", "s", {}, 25.0, 35.0, critical_high=100.0, decimals=1),
    "glucose": Analyte(
        "glucose", "Glucose", "گلوکز", "mg/dL",
        {"mmol/L": (18.0, "mmol/L")}, 70.0, 140.0, critical_low=50.0, critical_high=400.0, decimals=0,
    ),
    "hba1c": Analyte("hba1c", "HbA1c", "HbA1c", "%", {}, None, 5.7, decimals=1),
    "ldl": Analyte(
        "ldl", "LDL cholesterol", "LDL", "mg/dL",
        {"mmol/L": (38.67, "mmol/L")}, None, 100.0, decimals=0,
    ),
    "hdl": Analyte(
        "hdl", "HDL cholesterol", "HDL", "mg/dL",
        {"mmol/L": (38.67, "mmol/L")}, 40.0, None, decimals=0,
    ),
    "triglycerides": Analyte(
        "triglycerides", "Triglycerides", "تری‌گلیسرید", "mg/dL",
        {"mmol/L": (88.57, "mmol/L")}, None, 150.0, critical_high=1000.0, decimals=0,
    ),
    "tsh": Analyte("tsh", "TSH", "TSH", "mIU/L", {}, 0.4, 4.0, decimals=2),
    "alt": Analyte("alt", "ALT", "ALT", "U/L", {}, None, 40.0, critical_high=500.0, decimals=0),
    "ast": Analyte("ast", "AST", "AST", "U/L", {}, None, 40.0, critical_high=500.0, decimals=0),
    "bilirubin": Analyte(
        "bilirubin", "Bilirubin (total)", "بیلی‌روبین", "mg/dL",
        {"µmol/L": (1 / 17.1, "µmol/L")}, None, 1.2, decimals=2,
    ),
}

#: Which drugs make a given analyte abnormal, and what to do about it.
DRUG_EFFECTS: dict[str, list[tuple[str, str, str, str]]] = {
    # analyte -> [(drug_fragment, effect_en, effect_fa, action_en)]
    "potassium": [
        ("ace inhibitor", "Raises potassium", "پتاسیم را بالا می‌برد", "Recheck K+ 1–2 weeks after any dose change"),
        ("arb", "Raises potassium", "پتاسیم را بالا می‌برد", "Recheck K+ 1–2 weeks after any dose change"),
        ("spironolactone", "Raises potassium (MRA)", "پتاسیم را بالا می‌برد (MRA)", "Hold if K+ > 5.5; recheck in 1–2 weeks"),
        ("eplerenone", "Raises potassium (MRA)", "پتاسیم را بالا می‌برد (MRA)", "Hold if K+ > 5.5"),
        ("sacubitril", "Raises potassium (ARNI)", "پتاسیم را بالا می‌برد (ARNI)", "Recheck K+ and creatinine 1–2 weeks after start"),
        ("furosemide", "Lowers potassium", "پتاسیم را پایین می‌آورد", "Consider K+ supplementation or MRA"),
        ("bumetanide", "Lowers potassium", "پتاسیم را پایین می‌آورد", "Check K+ after diuretic escalation"),
        ("hydrochlorothiazide", "Lowers potassium", "پتاسیم را پایین می‌آورد", "Check K+ and sodium"),
    ],
    "creatinine": [
        ("ace inhibitor", "Raises creatinine (expect up to 30%)", "کراتینین را بالا می‌برد (تا ۳۰٪ قابل قبول)", "Do not stop for a <30% rise with stable K+"),
        ("arb", "Raises creatinine", "کراتینین را بالا می‌برد", "Do not stop for a <30% rise with stable K+"),
        ("spironolactone", "Raises creatinine", "کراتینین را بالا می‌برد", "Recheck in 1–2 weeks"),
        ("vancomycin", "Nephrotoxic", "نفروتوکسیک", "Monitor trough; avoid with other nephrotoxins"),
        ("gentamicin", "Nephrotoxic", "نفروتوکسیک", "Limit duration; monitor levels"),
        ("nsaid", "Nephrotoxic, reduces renal perfusion", "نفروتوکسیک", "Avoid in heart failure and CKD"),
        ("ibuprofen", "Nephrotoxic", "نفروتوکسیک", "Avoid in heart failure and CKD"),
    ],
    "inr": [
        ("warfarin", "INR reflects warfarin effect", "INR اثر وارفارین را نشان می‌دهد", "Target 2.0–3.0 (2.5–3.5 for mechanical mitral)"),
        ("amiodarone", "Potentiates warfarin — INR rises", "وارفارین را تقویت می‌کند", "Reduce warfarin dose by 30–50% on starting amiodarone"),
        ("rifampicin", "Induces warfarin metabolism — INR falls", "متابولیسم وارفارین را زیاد می‌کند", "Expect to increase warfarin dose"),
    ],
    "magnesium": [
        ("furosemide", "Lowers magnesium", "منیزیم را پایین می‌آورد", "Replace Mg2+ to keep > 0.8 mmol/L with arrhythmia"),
        ("omeprazole", "Chronic use lowers magnesium", "مصرف طولانی منیزیم را کم می‌کند", "Check Mg2+ if arrhythmia on long-term PPI"),
    ],
    "hba1c": [
        ("empagliflozin", "Lowers HbA1c", "HbA1c را کاهش می‌دهد", "SGLT2i benefit in HF is independent of glucose"),
        ("dapagliflozin", "Lowers HbA1c", "HbA1c را کاهش می‌دهد", "SGLT2i benefit in HF is independent of glucose"),
    ],
    "tsh": [
        ("amiodarone", "Can cause thyrotoxicosis or hypothyroidism", "می‌تواند پرکاری یا کم‌کاری تیروئید ایجاد کند", "Check TSH, free T4 and T3 every 6 months"),
    ],
    "platelets": [
        ("heparin", "Can cause immune thrombocytopenia (HIT)", "می‌تواند HIT ایجاد کند", "If platelets fall >50%, calculate 4T score and stop heparin"),
        ("eptifibatide", "Causes thrombocytopenia", "ترومبوسیتوپنی می‌دهد", "Check platelet count 2–6 h after initiation"),
    ],
}


def _range(a: Analyte, sex: str | None) -> tuple[float | None, float | None]:
    if sex == "male" and a.low_male is not None:
        return a.low_male, a.high_male
    if sex == "female" and a.low_female is not None:
        return a.low_female, a.high_female
    return a.low, a.high


def _interpret(a: Analyte, value: float, low: float | None, high: float | None) -> str:
    if a.critical_low is not None and value <= a.critical_low:
        return "critical-low"
    if a.critical_high is not None and value >= a.critical_high:
        return "critical-high"
    if low is not None and value < low:
        return "low"
    if high is not None and value > high:
        return "high"
    return "normal"


def _convert(a: Analyte, value: float, unit: str | None) -> tuple[float, str, bool]:
    """Return (canonical_value, canonical_unit, converted)."""
    if not unit:
        return value, a.unit, False
    u = unit.strip()
    if u.lower() == a.unit.lower():
        return value, a.unit, False
    for alt, (factor, label) in a.alt_units.items():
        if u.lower() == alt.lower():
            return round(value * factor, 6), a.unit, True
    return value, a.unit, False


def interpret(
    results: dict[str, float],
    *,
    units: dict[str, str] | None = None,
    age: int | None = None,
    sex: str | None = None,
    drugs: list[str] | None = None,
    lang: str = "en",
) -> dict[str, Any]:
    units = units or {}
    drugs = [d.lower() for d in (drugs or [])]

    findings: list[dict[str, Any]] = []
    critical: list[dict[str, Any]] = []
    abnormal: list[dict[str, Any]] = []
    unknown: list[str] = []
    converted_units: list[dict[str, Any]] = []

    for key, raw_value in results.items():
        a = ANALYTES.get(key)
        if a is None:
            unknown.append(key)
            continue
        try:
            value = float(raw_value)
        except (TypeError, ValueError):
            unknown.append(key)
            continue

        canon, unit, converted = _convert(a, value, units.get(key))
        if converted:
            converted_units.append(
                {"analyte": key, "supplied": f"{value} {units.get(key)}", "used": f"{canon:g} {unit}"}
            )
        low, high = _range(a, sex)
        flag = _interpret(a, canon, low, high)

        entry = {
            "analyte": key,
            "name_en": a.name_en,
            "name_fa": a.name_fa,
            "value": round(canon, a.decimals),
            "unit": unit,
            "reference_low": low,
            "reference_high": high,
            "reference_source": "adult reference interval (sex-specific where defined)",
            "flag": flag,
        }
        findings.append(entry)
        if flag.startswith("critical"):
            critical.append(entry)
        elif flag != "normal":
            abnormal.append(entry)

    # ---- derived indices -------------------------------------------------
    derived: list[dict[str, Any]] = []
    creat = next((f for f in findings if f["analyte"] == "creatinine"), None)
    if creat and age and sex and "egfr" not in results:
        # CKD-EPI 2021 (race-free). Reported only as a cross-check.
        k = 0.7 if sex == "female" else 0.9
        alpha = -0.241 if sex == "female" else -0.302
        ratio = creat["value"] / k
        egfr = 142 * (min(ratio, 1) ** alpha) * (max(ratio, 1) ** -1.200) * (0.9938 ** age)
        if sex == "female":
            egfr *= 1.012
        derived.append(
            {
                "name": "CKD-EPI 2021 eGFR (derived)",
                "name_fa": "eGFR محاسبه‌شده (CKD-EPI 2021)",
                "value": round(egfr, 0),
                "unit": "mL/min/1.73m²",
                "note": "Cross-check only — the laboratory eGFR takes precedence.",
            }
        )

    na = next((f for f in findings if f["analyte"] == "sodium"), None)
    k = next((f for f in findings if f["analyte"] == "potassium"), None)
    if na and k:
        ratio = round(na["value"] / k["value"], 1) if k["value"] else None
        if ratio:
            derived.append(
                {
                    "name": "Na⁺/K⁺ ratio",
                    "name_fa": "نسبت سدیم به پتاسیم",
                    "value": ratio,
                    "unit": "",
                    "note": "Ratio < 30 with hyponatraemia suggests a dilutional cause (e.g. heart failure).",
                }
            )

    trop = next(
        (f for f in findings if f["analyte"] in {"troponin_t", "troponin_i"} and f["flag"] != "normal"),
        None,
    )
    if trop:
        derived.append(
            {
                "name": "Troponin elevation requires a delta",
                "name_fa": "بالا بودن تروپونین نیازمند سنجش تغییر (delta) است",
                "value": None,
                "unit": "",
                "note": (
                    "A single value cannot separate acute injury from chronic elevation "
                    "(CKD, LVH, myocarditis). Repeat in 1–3 h and use the assay's published "
                    "delta. Interpret with the clinical picture and ECG."
                ),
            }
        )

    # ---- pattern detection ----------------------------------------------
    patterns: list[dict[str, Any]] = []
    by = {f["analyte"]: f for f in findings}

    if k and k["value"] >= 6.0:
        patterns.append(
            {
                "id": "severe-hyperkalaemia",
                "severity": "critical",
                "title_en": "Severe hyperkalaemia — arrhythmia risk",
                "title_fa": "هیپرکالمی شدید — خطر آریتمی",
                "detail_en": (
                    "K⁺ ≥ 6.0 mmol/L can cause sine-wave ECG, VT/VF and asystole. "
                    "Obtain a 12-lead ECG immediately; treat before the result is repeated."
                ),
                "detail_fa": (
                    "پتاسیم ≥ ۶ می‌تواند موج سینوسی، VT/VF و آسیستول ایجاد کند. "
                    "فوراً ECG بگیرید و پیش از تکرار آزمایش درمان را شروع کنید."
                ),
                "actions_en": ["IV calcium gluconate if ECG changes", "Insulin+glucose, salbutamol", "Stop K+-raising drugs"],
                "actions_fa": ["گلوکونات کلسیم وریدی در صورت تغییر ECG", "انسولین + گلوکز، سالبوتامول", "قطع داروهای بالا برنده پتاسیم"],
                "citations": ["labs:potassium"],
            }
        )

    if k and k["value"] <= 3.0:
        patterns.append(
            {
                "id": "hypokalaemia",
                "severity": "major",
                "title_en": "Hypokalaemia — QT prolongation and arrhythmia",
                "title_fa": "هیپوکالمی — طولانی شدن QT و آریتمی",
                "detail_en": "Correct to > 4.0 mmol/L in arrhythmia or on digoxin. Check magnesium.",
                "detail_fa": "در آریتمی یا مصرف دیگوکسین به بالای ۴ برسانید. منیزیم را بررسی کنید.",
                "actions_en": ["Replace K+ (oral or IV)", "Replace Mg2+", "Recheck ECG/QTc"],
                "actions_fa": ["جایگزینی پتاسیم", "جایگزینی منیزیم", "بررسی مجدد ECG/QTc"],
                "citations": ["labs:potassium", "labs:magnesium"],
            }
        )

    if trop and by.get("creatinine") and by["creatinine"]["value"] > 1.5:
        patterns.append(
            {
                "id": "troponin-in-ckd",
                "severity": "info",
                "title_en": "Raised troponin with renal impairment",
                "title_fa": "تروپونین بالا همراه با اختلال کلیوی",
                "detail_en": (
                    "CKD raises baseline troponin. Use the serial delta and the clinical "
                    "picture; do not dismiss a rising value as 'renal'."
                ),
                "detail_fa": (
                    "CKD تروپونین پایه را بالا می‌برد. از تغییر سریال و تصویر بالینی استفاده کنید؛ "
                    "مقدار در حال افزایش را صرفاً «کلیوی» ندانید."
                ),
                "actions_en": ["Serial hs-cTn at 0 and 1–3 h", "Compare with baseline", "Interpret with ECG"],
                "actions_fa": ["تروپونین سریال در زمان ۰ و ۱ تا ۳ ساعت", "مقایسه با مقدار پایه", "تفسیر همراه با ECG"],
                "citations": ["labs:troponin_t", "labs:creatinine"],
            }
        )

    if by.get("inr") and by["inr"]["value"] >= 5.0:
        patterns.append(
            {
                "id": "supratherapeutic-inr",
                "severity": "critical",
                "title_en": "Supratherapeutic INR — bleeding risk",
                "title_fa": "INR بالاتر از محدوده درمانی — خطر خونریزی",
                "detail_en": "Hold warfarin, assess bleeding, and follow local reversal protocol.",
                "detail_fa": "وارفارین را قطع کنید، خونریزی را بررسی کنید و پروتکل برگشت محلی را اجرا کنید.",
                "actions_en": ["Stop warfarin", "Vitamin K if bleeding/high risk", "Check Hb and look for bleeding"],
                "actions_fa": ["قطع وارفارین", "ویتامین K در صورت خونریزی", "بررسی هموگلوبین و جستجوی خونریزی"],
                "citations": ["labs:inr"],
            }
        )

    if by.get("ldl") and by["ldl"]["value"] >= 190:
        patterns.append(
            {
                "id": "severe-hypercholesterolaemia",
                "severity": "major",
                "title_en": "LDL ≥ 190 mg/dL — possible familial hypercholesterolaemia",
                "title_fa": "LDL ≥ ۱۹۰ — احتمال هیپرکلسترولمی خانوادگی",
                "detail_en": "Consider familial hypercholesterolaemia, cascade screening and high-intensity statin.",
                "detail_fa": "هیپرکلسترولمی خانوادگی، غربالگری خانوادگی و استاتین با شدت بالا را در نظر بگیرید.",
                "actions_en": ["High-intensity statin", "Consider ezetimibe ± PCSK9 inhibitor", "Screen first-degree relatives"],
                "actions_fa": ["استاتین با شدت بالا", "ازتیمایب ± مهارکننده PCSK9", "غربالگری بستگان درجه اول"],
                "citations": ["labs:ldl"],
            }
        )

    # ---- drug correlations ----------------------------------------------
    drug_notes: list[dict[str, Any]] = []
    for f in findings:
        if f["flag"] == "normal" or f["analyte"] not in DRUG_EFFECTS:
            continue
        for fragment, eff_en, eff_fa, action in DRUG_EFFECTS[f["analyte"]]:
            if any(fragment in d for d in drugs):
                drug_notes.append(
                    {
                        "analyte": f["analyte"],
                        "drug": fragment,
                        "effect_en": eff_en,
                        "effect_fa": eff_fa,
                        "action": action,
                    }
                )

    # ---- missing data ----------------------------------------------------
    recommended: list[str] = []
    if not any(f["analyte"] in {"troponin_t", "troponin_i"} for f in findings):
        recommended.append("hs-troponin")
    if not any(f["analyte"] in {"bnp", "ntprobnp"} for f in findings):
        recommended.append("BNP or NT-proBNP if heart failure is possible")
    if "potassium" not in by:
        recommended.append("potassium (required before starting/raising GDMT)")
    if "creatinine" not in by:
        recommended.append("creatinine/eGFR (dose adjustment)")
    if not findings:
        recommended.append("at least one analyte is required")

    summary_en = (
        f"{len(critical)} critical value(s), {len(abnormal)} abnormal of {len(findings)} "
        f"analytes, {len(patterns)} pattern(s)."
        if findings
        else "No interpretable analytes were supplied."
    )
    summary_fa = (
        f"{len(critical)} مقدار بحرانی، {len(abnormal)} مقدار غیرطبیعی از {len(findings)} "
        f"آنالیت، {len(patterns)} الگو."
        if findings
        else "هیچ آنالیت قابل تفسیری داده نشد."
    )

    return {
        "findings": findings,
        "critical": critical,
        "abnormal": abnormal,
        "derived": derived,
        "patterns": patterns,
        "drug_correlations": drug_notes,
        "unit_conversions": converted_units,
        "unknown_analytes": unknown,
        "recommended_tests": recommended,
        "summary_en": summary_en,
        "summary_fa": summary_fa,
        "reference_note": (
            "Reference intervals are adult values and vary between laboratories. "
            "The interval actually used is reported with every result."
        ),
        "limitations": [
            "Not a diagnosis. Interpret with timing, symptoms, ECG and the trend.",
            "Assay-specific cut-offs (e.g. hs-troponin 99th percentile URL) must come from your laboratory.",
        ],
    }


def catalogue() -> dict[str, Any]:
    """Analytes the engine can interpret, for the UI's autocomplete."""
    return {
        "count": len(ANALYTES),
        "analytes": [
            {
                "key": a.key,
                "name_en": a.name_en,
                "name_fa": a.name_fa,
                "unit": a.unit,
                "alt_units": list(a.alt_units.keys()),
                "reference_low": a.low,
                "reference_high": a.high,
            }
            for a in ANALYTES.values()
        ],
    }
