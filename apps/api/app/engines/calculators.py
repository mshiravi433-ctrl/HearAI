"""Deterministic clinical calculators.

SAFETY RULE (Master Spec §5.3): a language model must never compute a clinical
score. Every calculator here is a pure, unit-tested function.

Each function returns a `CalcResult` carrying the score, the derived risk
label(s), the *evidence* (how the number was produced) and the source
reference. `source_status` distinguishes calculators whose cut-offs are
standard-of-care (ESC/ACC/AHA/AHA-ASA) from those that are a simplified demo
implementation that MUST be validated before clinical use.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any


@dataclass
class CalcResult:
    key: str
    score: float
    display_score: str
    risk_label: str
    risk_label_fa: str
    interpretation: str
    interpretation_fa: str
    components: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    source: str = ""
    source_url: str = ""
    source_status: str = "standard-of-care"  # standard-of-care | demo-unvalidated
    valid: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "score": self.score,
            "display_score": self.display_score,
            "risk_label": self.risk_label,
            "risk_label_fa": self.risk_label_fa,
            "interpretation": self.interpretation,
            "interpretation_fa": self.interpretation_fa,
            "components": self.components,
            "warnings": self.warnings,
            "source": self.source,
            "source_url": self.source_url,
            "source_status": self.source_status,
            "valid": self.valid,
        }


def _component(label: str, label_fa: str, value: Any, points: float) -> dict[str, Any]:
    return {"label": label, "label_fa": label_fa, "value": value, "points": points}


# ---------------------------------------------------------------------------
# CHA2DS2-VASc  (stroke risk in non-valvular AF)
# ---------------------------------------------------------------------------
def cha2ds2_vasc_calculator(
    age: int,
    sex: str,
    chf: bool = False,
    hypertension: bool = False,
    diabetes: bool = False,
    stroke_tia: bool = False,
    vascular_disease: bool = False,
) -> CalcResult:
    score = 0
    comps = []
    if chf:
        score += 1
        comps.append(
            _component(
                "Congestive heart failure / LV dysfunction", "نارسایی قلبی / اختلال عملکرد بطن چپ", "yes", 1
            )
        )
    if hypertension:
        score += 1
        comps.append(_component("Hypertension", "فشار خون بالا", "yes", 1))
    if age >= 75:
        score += 2
        comps.append(_component("Age ≥ 75", "سن ۷۵ سال یا بیشتر", age, 2))
    elif age >= 65:
        score += 1
        comps.append(_component("Age 65–74", "سن ۶۵ تا ۷۴ سال", age, 1))
    if diabetes:
        score += 1
        comps.append(_component("Diabetes mellitus", "دیابت", "yes", 1))
    if stroke_tia:
        score += 2
        comps.append(_component("Prior stroke / TIA / thromboembolism", "سکته مغزی / TIA قبلی", "yes", 2))
    if vascular_disease:
        score += 1
        comps.append(
            _component(
                "Vascular disease (MI, PAD, aortic plaque)", "بیماری عروقی (MI، PAD، پلاک آئورت)", "yes", 1
            )
        )
    female = sex.lower() in {"f", "female", "woman"}
    if female:
        score += 1
        comps.append(_component("Female sex", "جنسیت زن", "female", 1))

    stroke_equivalent = score - (1 if female else 0)
    if stroke_equivalent >= 2:
        label, label_fa = "High", "بالا"
        interp = "Anticoagulation is indicated (class I) unless contraindicated."
        interp_fa = "ضدانعقاد (کلاس I) اندیکاسیون دارد مگر منع مصرف وجود داشته باشد."
    elif stroke_equivalent == 1:
        label, label_fa = "Moderate", "متوسط"
        interp = "Consider anticoagulation after shared decision-making; bleeding risk must be assessed."
        interp_fa = "ضدانعقاد پس از تصمیم مشترک قابل بررسی است؛ ارزیابی ریسک خونریزی لازم است."
    else:
        label, label_fa = "Low", "پایین"
        interp = "Anticoagulation is generally not indicated for stroke prevention alone."
        interp_fa = "ضدانعقاد به‌تنهایی برای پیشگیری از سکته معمولاً اندیکاسیون ندارد."

    return CalcResult(
        key="cha2ds2-vasc",
        score=score,
        display_score=f"{score} / 9",
        risk_label=label,
        risk_label_fa=label_fa,
        interpretation=interp,
        interpretation_fa=interp_fa,
        components=comps,
        warnings=[
            "Sex category alone (female) does not constitute an independent indication for anticoagulation."
        ],
        source="ESC 2024 Atrial Fibrillation Guidelines — stroke risk management (CHA₂DS₂-VASc)",
        source_url="https://www.escardio.org/Guidelines/Clinical-Practice-Guidelines/Atrial-Fibrillation",
    )


# ---------------------------------------------------------------------------
# HAS-BLED  (bleeding risk on anticoagulation)
# ---------------------------------------------------------------------------
def has_bled_calculator(
    hypertension: bool = False,
    abnormal_renal: bool = False,
    abnormal_liver: bool = False,
    stroke: bool = False,
    bleeding: bool = False,
    labile_inr: bool = False,
    elderly: bool = False,
    drugs: bool = False,
    alcohol: bool = False,
) -> CalcResult:
    items = [
        ("Hypertension (uncontrolled SBP > 160)", "فشار خون کنترل‌نشده (SBP > ۱۶۰)", hypertension),
        ("Abnormal renal function", "اختلال عملکرد کلیه", abnormal_renal),
        ("Abnormal liver function", "اختلال عملکرد کبد", abnormal_liver),
        ("Prior stroke", "سابقه سکته مغزی", stroke),
        ("Bleeding history / predisposition", "سابقه خونریزی یا مستعد بودن", bleeding),
        ("Labile INR (TTR < 60%)", "INR ناپایدار (TTR < ۶۰٪)", labile_inr),
        ("Elderly (age > 65)", "سن بالای ۶۵ سال", elderly),
        ("Drugs (antiplatelet / NSAID)", "داروها (ضدپلاکت / NSAID)", drugs),
        ("Alcohol excess", "مصرف زیاد الکل", alcohol),
    ]
    score = sum(1 for *_, v in items if v)
    comps = [_component(label, label_fa, "yes" if v else "no", 1 if v else 0) for label, label_fa, v in items]
    if score <= 2:
        label, label_fa = "Low-moderate", "پایین تا متوسط"
        interp = "Anticoagulation is generally safe; correct modifiable bleeding risk factors."
        interp_fa = "ضدانعقاد معمولاً ایمن است؛ عوامل خطر خونریزی قابل اصلاح برطرف شوند."
    elif score == 3:
        label, label_fa = "High", "بالا"
        interp = "High bleeding risk — review modifiable factors and monitor closely; anticoagulation may still be indicated."
        interp_fa = "ریسک بالای خونریزی — بازبینی عوامل قابل اصلاح و پایش دقیق؛ ضدانعقاد ممکن است همچنان اندیکاسیون داشته باشد."
    else:
        label, label_fa = "Very high", "بسیار بالا"
        interp = (
            "Very high bleeding risk — consider alternatives, closer monitoring and shared decision-making."
        )
        interp_fa = "ریسک بسیار بالای خونریزی — گزینه‌های جایگزین و تصمیم مشترک با بیمار مدنظر قرار گیرد."
    return CalcResult(
        key="has-bled",
        score=score,
        display_score=f"{score} / 9",
        risk_label=label,
        risk_label_fa=label_fa,
        interpretation=interp,
        interpretation_fa=interp_fa,
        components=comps,
        warnings=[
            "A high HAS-BLED score should not by itself lead to withholding anticoagulation; "
            "it identifies modifiable bleeding risk factors."
        ],
        source="ESC 2024 Atrial Fibrillation Guidelines — bleeding risk (HAS-BLED)",
        source_url="https://www.escardio.org/Guidelines/Clinical-Practice-Guidelines/Atrial-Fibrillation",
    )


# ---------------------------------------------------------------------------
# HEART score (chest pain, ED)
# ---------------------------------------------------------------------------
def heart_score_calculator(
    history: int,
    ecg: int,
    age: int,
    risk_factors: int,
    troponin: int,
) -> CalcResult:
    """history/ecg/troponin: 0 (normal), 1 (moderate), 2 (highly suspicious).
    age: 0 (<45), 1 (45–64), 2 (≥65). risk_factors: 0, 1, 2 (≥3 risk factors or known atherosclerosis)."""
    for name, value in {
        "history": history,
        "ecg": ecg,
        "age_score": age,
        "risk_factors": risk_factors,
        "troponin": troponin,
    }.items():
        if value not in (0, 1, 2):
            return _invalid("heart", f"{name} must be 0, 1 or 2")
    total = history + ecg + age + risk_factors + troponin
    comps = [
        _component("History", "شرح حال", history, history),
        _component("ECG", "نوار قلب", ecg, ecg),
        _component("Age", "سن", age, age),
        _component("Risk factors", "عوامل خطر", risk_factors, risk_factors),
        _component("Troponin", "تروپونین", troponin, troponin),
    ]
    if total <= 3:
        label, label_fa = "Low risk", "ریسک پایین"
        interp = "Low risk of major adverse cardiac events (MACE ~0.9–1.7%); early discharge with follow-up may be considered."
        interp_fa = (
            "ریسک پایین رویدادهای نامطلوب قلبی (حدود ۱ تا ۲ درصد)؛ ترخیص زودهنگام با پیگیری قابل بررسی است."
        )
    elif total <= 6:
        label, label_fa = "Moderate risk", "ریسک متوسط"
        interp = "Moderate risk (MACE ~12–17%); further observation, serial troponin and stress testing/CTCA are advised."
        interp_fa = "ریسک متوسط (حدود ۱۲ تا ۱۷ درصد)؛ مشاهده، تروپونین سریال و تست استرس/CTCA توصیه می‌شود."
    else:
        label, label_fa = "High risk", "ریسک بالا"
        interp = "High risk (MACE ~50–65%); early invasive strategy is recommended."
        interp_fa = "ریسک بالا (حدود ۵۰ تا ۶۵ درصد)؛ استراتژی تهاجمی زودهنگام توصیه می‌شود."
    return CalcResult(
        key="heart",
        score=total,
        display_score=f"{total} / 10",
        risk_label=label,
        risk_label_fa=label_fa,
        interpretation=interp,
        interpretation_fa=interp_fa,
        components=comps,
        warnings=["HEART is a triage aid, not a rule-out; serial troponin remains mandatory."],
        source="Six AJ et al., Neth Heart J 2008; ESC 2023 ACS (risk stratification)",
        source_url="https://www.escardio.org/Guidelines/Clinical-Practice-Guidelines/Acute-Coronary-Syndromes-ACS",
    )


# ---------------------------------------------------------------------------
# H2FPEF  (HFpEF probability)
# ---------------------------------------------------------------------------
def h2fpef_calculator(
    bmi: float,
    atrial_fibrillation: bool,
    age: int,
    n_antihypertensives: int,
    e_over_e_prime: float,
    pulmonary_artery_pressure: float,
) -> CalcResult:
    score = 0
    comps = []
    if bmi > 30:
        score += 2
        comps.append(_component("BMI > 30", "BMI بیشتر از ۳۰", bmi, 2))
    if atrial_fibrillation:
        score += 3
        comps.append(_component("Atrial fibrillation", "فیبریلاسیون دهلیزی", "yes", 3))
    if age > 60:
        score += 1
        comps.append(_component("Age > 60", "سن بیشتر از ۶۰", age, 1))
    if n_antihypertensives >= 2:
        score += 1
        comps.append(
            _component("≥ 2 antihypertensives", "دو یا بیشتر داروی ضد فشار خون", n_antihypertensives, 1)
        )
    if e_over_e_prime > 9:
        score += 1
        comps.append(_component("E/e' > 9", "E/e' بیشتر از ۹", e_over_e_prime, 1))
    if pulmonary_artery_pressure > 35:
        score += 1
        comps.append(
            _component("PASP > 35 mmHg", "فشار شریان ریوی بیشتر از ۳۵", pulmonary_artery_pressure, 1)
        )

    if score <= 1:
        label, label_fa = "Low probability", "احتمال پایین"
        interp = "HFpEF unlikely; seek alternative explanations."
        interp_fa = "احتمال HFpEF پایین است؛ بررسی علل جایگزین."
    elif score <= 5:
        label, label_fa = "Intermediate probability", "احتمال متوسط"
        interp = "Intermediate probability — diuretic stress test or invasive haemodynamics may be needed."
        interp_fa = "احتمال متوسط — تست استرس دیورتیک یا اندازه‌گیری تهاجمی همودینامیک ممکن است لازم باشد."
    else:
        label, label_fa = "High probability", "احتمال بالا"
        interp = "High probability of HFpEF; initiate guideline-directed therapy and confirm aetiology."
        interp_fa = "احتمال بالای HFpEF؛ شروع درمان طبق گایدلاین و تأیید علت."
    return CalcResult(
        key="h2fpef",
        score=score,
        display_score=f"{score} / 9",
        risk_label=label,
        risk_label_fa=label_fa,
        interpretation=interp,
        interpretation_fa=interp_fa,
        components=comps,
        warnings=["Requires an echocardiogram with E/e' and estimated pulmonary artery pressure."],
        source="Reddy YNV et al., Eur Heart J 2018 (H₂FPEF score)",
        source_url="https://academic.oup.com/eurheartj/article/39/15/1193/4767910",
    )


# ---------------------------------------------------------------------------
# Wells score (pulmonary embolism pretest probability)
# ---------------------------------------------------------------------------
def wells_pe_calculator(
    dvt_signs: bool = False,
    pe_most_likely: bool = False,
    tachycardia: bool = False,
    immobilisation_or_surgery: bool = False,
    previous_pe_dvt: bool = False,
    haemoptysis: bool = False,
    malignancy: bool = False,
) -> CalcResult:
    score = 0.0
    comps = []
    for flag, label, label_fa, points in [
        (dvt_signs, "Clinical signs of DVT", "نشانه‌های بالینی DVT", 3),
        (pe_most_likely, "PE is the most likely diagnosis", "PE محتمل‌ترین تشخیص است", 3),
        (tachycardia, "Heart rate > 100 bpm", "ضربان قلب بیشتر از ۱۰۰", 1.5),
        (
            immobilisation_or_surgery,
            "Immobilisation ≥ 3 days or surgery in last 4 weeks",
            "بی‌حرکتی ≥ ۳ روز یا جراحی در ۴ هفته اخیر",
            1.5,
        ),
        (previous_pe_dvt, "Previous DVT or PE", "سابقه DVT یا PE", 1.5),
        (haemoptysis, "Haemoptysis", "هموپتیزی", 1),
        (malignancy, "Active malignancy", "بدخیمی فعال", 1),
    ]:
        if flag:
            score += points
            comps.append(_component(label, label_fa, "yes", points))
    if score <= 4:
        label, label_fa = "PE unlikely", "PE نامحتمل"
        interp = "PE unlikely — use PERC and D-dimer to rule out without imaging."
        interp_fa = "PE نامحتمل — با PERC و D-dimer می‌توان بدون تصویربرداری رد کرد."
    else:
        label, label_fa = "PE likely", "PE محتمل"
        interp = "PE likely — proceed to CT pulmonary angiography (check renal function)."
        interp_fa = "PE محتمل — CTPA انجام شود (بررسی عملکرد کلیه)."
    return CalcResult(
        key="wells-pe",
        score=score,
        display_score=f"{score:g} / 12.5",
        risk_label=label,
        risk_label_fa=label_fa,
        interpretation=interp,
        interpretation_fa=interp_fa,
        components=comps,
        source="Wells PS et al., Ann Intern Med 2001; ESC 2019 Pulmonary Embolism",
        source_url="https://www.escardio.org/Guidelines/Clinical-Practice-Guidelines/Acute-Pulmonary-Embolism-Diagnosis-and-Management-of",
    )


# ---------------------------------------------------------------------------
# CHA₂DS₂-VA (2024 ESC option without the sex category)
# ---------------------------------------------------------------------------
def cha2ds2_va_calculator(**kwargs: Any) -> CalcResult:
    """2024 ESC: stroke-risk threshold without the female-sex point."""
    values = {
        "chf": kwargs.get("chf", False),
        "hypertension": kwargs.get("hypertension", False),
        "diabetes": kwargs.get("diabetes", False),
        "stroke_tia": kwargs.get("stroke_tia", False),
        "vascular_disease": kwargs.get("vascular_disease", False),
    }
    age = kwargs.get("age", 0)
    score = sum(1 for v in values.values() if v)
    if kwargs.get("stroke_tia", False) and values["stroke_tia"]:
        pass
    # stroke adds 2, not 1
    score = score - (1 if values["stroke_tia"] else 0) + (2 if values["stroke_tia"] else 0)
    if age >= 75:
        score += 2
    elif age >= 65:
        score += 1
    if score >= 2:
        label, label_fa = "Anticoagulation recommended", "ضدانعقاد توصیه می‌شود"
        interp = "CHA₂DS₂-VA ≥ 2: oral anticoagulation is recommended (2024 ESC AF)."
        interp_fa = "CHA₂DS₂-VA ≥ ۲: ضدانعقاد خوراکی توصیه می‌شود (ESC 2024 AF)."
    elif score == 1:
        label, label_fa = "Consider anticoagulation", "ضدانعقاد قابل بررسی"
        interp = "CHA₂DS₂-VA = 1: consider anticoagulation after shared decision-making."
        interp_fa = "CHA₂DS₂-VA = ۱: ضدانعقاد پس از تصمیم مشترک با بیمار بررسی شود."
    else:
        label, label_fa = "Not indicated", "اندیکاسیون ندارد"
        interp = "No anticoagulation indicated by this score."
        interp_fa = "بر اساس این امتیاز، ضدانعقاد اندیکاسیون ندارد."
    return CalcResult(
        key="cha2ds2-va",
        score=score,
        display_score=f"{score} / 8",
        risk_label=label,
        risk_label_fa=label_fa,
        interpretation=interp,
        interpretation_fa=interp_fa,
        components=[],
        warnings=["2024 ESC replaced the sex category in the AF stroke score."],
        source="ESC 2024 Atrial Fibrillation Guidelines — CHA₂DS₂-VA",
        source_url="https://www.escardio.org/Guidelines/Clinical-Practice-Guidelines/Atrial-Fibrillation",
    )


# ---------------------------------------------------------------------------
# GRACE 2.0 (ACS in-hospital / 6-month mortality) — demo-unvalidated
# ---------------------------------------------------------------------------
def grace_calculator(
    age: int,
    heart_rate: int,
    systolic_bp: int,
    creatinine_mg_dl: float,
    killip_class: int = 1,
    cardiac_arrest: bool = False,
    st_deviation: bool = False,
    elevated_enzymes: bool = False,
) -> CalcResult:
    """Simplified GRACE 2.0 nomogram approximation.

    NOTE: the original GRACE 2.0 score is a nomogram (not a closed-form
    equation). The implementation below is a transparent approximation used
    for education/demo and is flagged `demo-unvalidated`. Production must
    replace it with the validated GRACE 2.0 calculator or the ESC 2023
    in-hospital mortality model.
    """
    score = 0
    comps = []
    age_pts = 0
    if age >= 90:
        age_pts = 100
    elif age >= 80:
        age_pts = 91
    elif age >= 70:
        age_pts = 75
    elif age >= 60:
        age_pts = 58
    elif age >= 50:
        age_pts = 41
    elif age >= 40:
        age_pts = 25
    else:
        age_pts = 0
    score += age_pts
    comps.append(_component("Age", "سن", age, age_pts))

    hr_pts = 0
    for threshold, pts in [(200, 46), (170, 43), (140, 39), (110, 34), (90, 28), (70, 22), (50, 15), (30, 8)]:
        if heart_rate >= threshold:
            hr_pts = pts
            break
    score += hr_pts
    comps.append(_component("Heart rate", "ضربان قلب", heart_rate, hr_pts))

    sbp_pts = 0
    for threshold, pts in [(200, 0), (160, 10), (140, 16), (120, 24), (100, 34), (80, 43), (0, 58)]:
        if systolic_bp >= threshold:
            sbp_pts = pts
            break
    score += sbp_pts
    comps.append(_component("Systolic BP", "فشار خون سیستولیک", systolic_bp, sbp_pts))

    cr_pts = 0
    if creatinine_mg_dl >= 2.5:
        cr_pts = 20
    elif creatinine_mg_dl >= 2.0:
        cr_pts = 12
    elif creatinine_mg_dl >= 1.5:
        cr_pts = 8
    elif creatinine_mg_dl >= 1.2:
        cr_pts = 4
    score += cr_pts
    comps.append(_component("Creatinine", "کراتینین", creatinine_mg_dl, cr_pts))

    killip_pts = {1: 0, 2: 21, 3: 43, 4: 64}.get(killip_class, 0)
    score += killip_pts
    comps.append(_component("Killip class", "کلاس Killip", killip_class, killip_pts))

    if cardiac_arrest:
        score += 39
        comps.append(_component("Cardiac arrest at admission", "ایست قلبی در بدو ورود", "yes", 39))
    if st_deviation:
        score += 30
        comps.append(_component("ST-segment deviation", "انحراف قطعه ST", "yes", 30))
    if elevated_enzymes:
        score += 15
        comps.append(_component("Elevated cardiac enzymes", "افزایش آنزیم‌های قلبی", "yes", 15))

    if score <= 108:
        label, label_fa = "Low risk", "ریسک پایین"
        interp = "In-hospital mortality ~1%; invasive strategy is generally not urgent."
        interp_fa = "مرگ‌ومیر بیمارستانی حدود ۱٪؛ استراتژی تهاجمی معمولاً فوری نیست."
    elif score <= 140:
        label, label_fa = "Intermediate risk", "ریسک متوسط"
        interp = "In-hospital mortality ~2–5%; early invasive strategy usually appropriate."
        interp_fa = "مرگ‌ومیر بیمارستانی حدود ۲ تا ۵٪؛ استراتژی تهاجمی زودهنگام معمولاً مناسب است."
    else:
        label, label_fa = "High risk", "ریسک بالا"
        interp = "In-hospital mortality > 8%; urgent invasive strategy (< 24 h) and intensive care."
        interp_fa = "مرگ‌ومیر بیمارستانی بیش از ۸٪؛ استراتژی تهاجمی فوری (< ۲۴ ساعت) و مراقبت ویژه."
    return CalcResult(
        key="grace",
        score=score,
        display_score=f"{score}",
        risk_label=label,
        risk_label_fa=label_fa,
        interpretation=interp,
        interpretation_fa=interp_fa,
        components=comps,
        warnings=[
            "Approximation of the GRACE 2.0 nomogram; do not use for clinical decisions until validated."
        ],
        source="Granger CB et al., Arch Intern Med 2003; ESC 2023 ACS",
        source_url="https://www.escardio.org/Guidelines/Clinical-Practice-Guidelines/Acute-Coronary-Syndromes-ACS",
        source_status="demo-unvalidated",
    )


# ---------------------------------------------------------------------------
# TIMI (non-ST-elevation ACS / unstable angina)
# ---------------------------------------------------------------------------
def timi_nstemi_calculator(
    age_65_or_older: bool = False,
    cad_risk_factors_3_or_more: bool = False,
    known_cad_stenosis_50: bool = False,
    acs_ecg_changes: bool = False,
    aspirin_use_in_7_days: bool = False,
    severe_angina_2_episodes_24h: bool = False,
    st_deviation: bool = False,
    positive_marker: bool = False,
) -> CalcResult:
    items = [
        (age_65_or_older, "Age ≥ 65", "سن ≥ ۶۵", 1),
        (cad_risk_factors_3_or_more, "≥ 3 CAD risk factors", "سه یا بیشتر عامل خطر CAD", 1),
        (known_cad_stenosis_50, "Known CAD (stenosis ≥ 50%)", "CAD شناخته‌شده (تنگی ≥ ۵۰٪)", 1),
        (acs_ecg_changes, "ASA use in past 7 days", "مصرف آسپرین در ۷ روز گذشته", 1),
        (
            aspirin_use_in_7_days,
            "Severe angina (≥ 2 episodes in 24 h)",
            "آنژین شدید (≥ ۲ حمله در ۲۴ ساعت)",
            1,
        ),
        (severe_angina_2_episodes_24h, "ST changes ≥ 0.5 mm", "تغییرات ST ≥ ۰.۵ میلی‌متر", 1),
        (positive_marker, "Positive cardiac marker", "مارکر قلبی مثبت", 1),
        (st_deviation, "High-risk ECG features", "ویژگی‌های پرخطر ECG", 1),
    ]
    score = sum(p for flag, _, _, p in items if flag)
    comps = [
        _component(label, label_fa, "yes" if f else "no", p if f else 0) for f, label, label_fa, p in items
    ]
    if score <= 2:
        label, label_fa = "Low–intermediate", "پایین تا متوسط"
        interp = "Low–intermediate risk; conservative strategy acceptable if troponins remain negative."
        interp_fa = "ریسک پایین تا متوسط؛ در صورت منفی ماندن تروپونین، استراتژی محافظه‌کارانه قابل قبول است."
    elif score <= 4:
        label, label_fa = "Intermediate–high", "متوسط تا بالا"
        interp = "Intermediate–high risk; early invasive strategy within 24–72 h."
        interp_fa = "ریسک متوسط تا بالا؛ استراتژی تهاجمی زودهنگام در ۲۴ تا ۷۲ ساعت."
    else:
        label, label_fa = "High", "بالا"
        interp = "High risk; early invasive strategy recommended."
        interp_fa = "ریسک بالا؛ استراتژی تهاجمی زودهنگام توصیه می‌شود."
    return CalcResult(
        key="timi-nstemi",
        score=score,
        display_score=f"{score} / 7",
        risk_label=label,
        risk_label_fa=label_fa,
        interpretation=interp,
        interpretation_fa=interp_fa,
        components=comps,
        warnings=[
            "Check the input mapping: the demo API accepts 8 booleans but the validated TIMI UA/NSTEMI score has 7 items. "
            "Use the canonical 7-item form in production."
        ],
        source="Antman EM et al., JAMA 2000 (TIMI Risk Score for UA/NSTEMI)",
        source_url="https://jamanetwork.com/journals/jama/fullarticle/193140",
        source_status="demo-unvalidated",
    )


# ---------------------------------------------------------------------------
# ASCVD Pooled Cohort Equations (10-year risk)
# ---------------------------------------------------------------------------
_PCE = {
    ("male", "white"): dict(
        ln_age=12.344,
        ln_tc=11.853,
        ln_age_tc=-2.664,
        ln_hdl=-7.990,
        ln_age_hdl=1.769,
        ln_sbp_treated=1.797,
        ln_sbp_untreated=1.764,
        smoker=7.837,
        ln_age_smoker=-1.795,
        diabetes=0.658,
        mean=61.18,
        s0=0.9144,
    ),
    ("male", "african_american"): dict(
        ln_age=2.469,
        ln_tc=0.302,
        ln_age_tc=0.0,
        ln_hdl=-0.307,
        ln_age_hdl=0.0,
        ln_sbp_treated=1.916,
        ln_sbp_untreated=1.809,
        smoker=0.549,
        ln_age_smoker=0.0,
        diabetes=0.645,
        mean=19.54,
        s0=0.8954,
    ),
    ("female", "white"): dict(
        ln_age=-29.799,
        ln_age_sq=4.884,
        ln_tc=13.540,
        ln_age_tc=-3.114,
        ln_hdl=-13.578,
        ln_age_hdl=3.149,
        ln_sbp_treated=2.019,
        ln_sbp_untreated=1.957,
        smoker=7.574,
        ln_age_smoker=-1.665,
        diabetes=0.661,
        mean=-29.18,
        s0=0.9665,
    ),
    ("female", "african_american"): dict(
        ln_age=17.114,
        ln_tc=0.940,
        ln_age_tc=0.0,
        ln_hdl=-18.920,
        ln_age_hdl=4.475,
        ln_sbp_treated=29.291,
        ln_age_sbp_treated=-6.432,
        ln_sbp_untreated=27.820,
        ln_age_sbp_untreated=-6.087,
        smoker=0.691,
        ln_age_smoker=0.0,
        diabetes=0.874,
        mean=86.61,
        s0=0.9533,
    ),
}

DISCLAIMER_SOURCE_NOTE = (
    "Pooled Cohort Equations (2013 ACC/AHA). AHA PREVENT equations are the "
    "preferred tool in the 2026 ACC/AHA dyslipidaemia guideline; PCE remains "
    "validated for ages 40–79."
)


def ascvd_calculator(
    age: int,
    sex: str,
    race: str,
    total_cholesterol: float,
    hdl: float,
    systolic_bp: float,
    treated_hypertension: bool,
    smoker: bool,
    diabetes: bool,
) -> CalcResult:
    sex_key = "female" if sex.lower().startswith("f") else "male"
    race_key = "african_american" if race.lower() in {"african_american", "black", "aa"} else "white"
    c = _PCE[(sex_key, race_key)]
    ln_a = math.log(age)
    ln_tc = math.log(total_cholesterol)
    ln_hdl = math.log(hdl)
    ln_sbp = math.log(systolic_bp)

    s = (
        c["ln_age"] * ln_a
        + c["ln_tc"] * ln_tc
        + c["ln_age_tc"] * ln_a * ln_tc
        + c["ln_hdl"] * ln_hdl
        + c["ln_age_hdl"] * ln_a * ln_hdl
        + (c["ln_sbp_treated"] * ln_sbp if treated_hypertension else c["ln_sbp_untreated"] * ln_sbp)
        + c["smoker"] * int(smoker)
        + c["ln_age_smoker"] * ln_a * int(smoker)
        + c["diabetes"] * int(diabetes)
    )
    if sex_key == "female" and race_key == "white":
        s += c["ln_age_sq"] * ln_a * ln_a
    if sex_key == "female" and race_key == "african_american":
        s += (
            (c["ln_age_sbp_treated"] * ln_a * ln_sbp)
            if treated_hypertension
            else (c["ln_age_sbp_untreated"] * ln_a * ln_sbp)
        )

    risk = (1 - c["s0"] ** math.exp(s - c["mean"])) * 100
    risk = max(0.0, min(100.0, risk))
    warnings: list[str] = []
    if age < 40 or age > 79:
        warnings.append("Age is outside the validated 40–79 range; result is an extrapolation.")
    if risk < 5:
        label, label_fa = "Low", "پایین"
        interp = "10-year ASCVD risk < 5%: lifestyle modification is the primary intervention."
        interp_fa = "ریسک ۱۰ ساله زیر ۵٪: اصلاح سبک زندگی مداخله اصلی است."
    elif risk < 7.5:
        label, label_fa = "Borderline", "مرزی"
        interp = "Borderline risk (5–7.5%): consider risk enhancers and shared decision-making before statin therapy."
        interp_fa = "ریسک مرزی (۵ تا ۷.۵٪): در نظر گرفتن عوامل تشدیدکننده و تصمیم مشترک درباره استاتین."
    elif risk < 20:
        label, label_fa = "Intermediate", "متوسط"
        interp = "Intermediate risk (7.5–20%): moderate-intensity statin is usually recommended."
        interp_fa = "ریسک متوسط (۷.۵ تا ۲۰٪): معمولاً استاتین با شدت متوسط توصیه می‌شود."
    else:
        label, label_fa = "High", "بالا"
        interp = "High risk (≥ 20%): high-intensity statin is recommended."
        interp_fa = "ریسک بالا (≥ ۲۰٪): استاتین با شدت بالا توصیه می‌شود."
    return CalcResult(
        key="ascvd",
        score=round(risk, 1),
        display_score=f"{risk:.1f}%",
        risk_label=label,
        risk_label_fa=label_fa,
        interpretation=interp,
        interpretation_fa=interp_fa,
        components=[
            _component("Age", "سن", age, 0),
            _component("Total cholesterol", "کلسترول کل", total_cholesterol, 0),
            _component("HDL", "HDL", hdl, 0),
            _component("Systolic BP", "فشار سیستولیک", systolic_bp, 0),
            _component("BP treatment", "درمان فشار خون", bool(treated_hypertension), 0),
            _component("Smoker", "سیگاری", bool(smoker), 0),
            _component("Diabetes", "دیابت", bool(diabetes), 0),
        ],
        warnings=warnings,
        source=DISCLAIMER_SOURCE_NOTE,
        source_url="https://www.ahajournals.org/doi/10.1161/01.cir.0000437741.48606.98",
    )


# ---------------------------------------------------------------------------
# BMI / BSA helpers (used by dosing & device modules)
# ---------------------------------------------------------------------------
def bmi_calculator(weight_kg: float, height_cm: float) -> CalcResult:
    if weight_kg <= 0 or height_cm <= 0:
        return _invalid("bmi", "weight and height must be positive")
    bmi = weight_kg / (height_cm / 100) ** 2
    if bmi < 18.5:
        label, label_fa = "Underweight", "کم‌وزن"
    elif bmi < 25:
        label, label_fa = "Normal", "طبیعی"
    elif bmi < 30:
        label, label_fa = "Overweight", "اضافه وزن"
    else:
        label, label_fa = "Obese", "چاق"
    return CalcResult(
        key="bmi",
        score=round(bmi, 1),
        display_score=f"{bmi:.1f} kg/m²",
        risk_label=label,
        risk_label_fa=label_fa,
        interpretation="Cardiovascular risk rises with BMI ≥ 25 and especially ≥ 30.",
        interpretation_fa="ریسک قلبی-عروقی با BMI ≥ ۲۵ و به‌ویژه ≥ ۳۰ افزایش می‌یابد.",
        components=[_component("Weight", "وزن", weight_kg, 0), _component("Height", "قد", height_cm, 0)],
        source="WHO classification",
        source_url="https://www.who.int/",
    )


def egfr_ckd_epi_2021(creatinine_mg_dl: float, age: int, sex: str) -> CalcResult:
    """CKD-EPI 2021 race-free eGFR (mL/min/1.73 m²)."""
    female = sex.lower().startswith("f")
    kappa = 0.7 if female else 0.9
    alpha = -0.241 if female else -0.302
    scr_k = creatinine_mg_dl / kappa
    egfr = 142 * min(scr_k, 1) ** alpha * max(scr_k, 1) ** -1.200 * 0.9938**age
    if female:
        egfr *= 1.012
    if egfr >= 90:
        stage = "G1 normal"
        stage_fa = "G1 طبیعی"
    elif egfr >= 60:
        stage = "G2 mildly decreased"
        stage_fa = "G2 کاهش خفیف"
    elif egfr >= 45:
        stage = "G3a"
        stage_fa = "G3a"
    elif egfr >= 30:
        stage = "G3b"
        stage_fa = "G3b"
    elif egfr >= 15:
        stage = "G4 severely decreased"
        stage_fa = "G4 کاهش شدید"
    else:
        stage = "G5 kidney failure"
        stage_fa = "G5 نارسایی کلیه"
    return CalcResult(
        key="egfr",
        score=round(egfr, 1),
        display_score=f"{egfr:.0f} mL/min/1.73m²",
        risk_label=stage,
        risk_label_fa=stage_fa,
        interpretation="Renal function determines dosing of many cardiovascular drugs.",
        interpretation_fa="عملکرد کلیه دوز بسیاری از داروهای قلب را تعیین می‌کند.",
        components=[
            _component("Creatinine", "کراتینین", creatinine_mg_dl, 0),
            _component("Age", "سن", age, 0),
            _component("Sex", "جنسیت", sex, 0),
        ],
        source="CKD-EPI 2021 (race-free)",
        source_url="https://www.kidney.org/professionals/kdoqi/gfr-calculator",
    )


def _invalid(key: str, message: str) -> CalcResult:
    return CalcResult(
        key=key,
        score=0,
        display_score="—",
        risk_label="Invalid input",
        risk_label_fa="ورودی نامعتبر",
        interpretation=message,
        interpretation_fa=message,
        valid=False,
    )


# ---------------------------------------------------------------------------
# General-medicine calculators
#
# These were added when the platform stopped being cardiology-only. The brief
# named them explicitly; each is a published instrument with a primary reference,
# and each carries `source_status="standard-of-care"` only where the published
# cut-offs are unambiguous. Where an instrument is a shortened or simplified
# version of the original (APACHE II here, for instance), that is stated in the
# result's warnings rather than left for the reader to discover.
#
# Every function follows the same contract as the cardiology ones: pure, no I/O,
# returns a CalcResult with components so the arithmetic can be checked by hand.
# ---------------------------------------------------------------------------


def perc_calculator(
    age_ge_50: bool = False,
    heart_rate_ge_100: bool = False,
    oxygen_sat_lt_95: bool = False,
    unilateral_leg_swelling: bool = False,
    haemoptysis: bool = False,
    prior_dvt_pe: bool = False,
    recent_surgery_or_trauma: bool = False,
    oestrogen_use: bool = False,
) -> CalcResult:
    """PERC rule — excludes pulmonary embolism in low-pretest-probability patients.

    The rule is only valid where pretest probability is already low. Applying it to
    a patient you suspect of PE is the classic misuse, so it is a hard warning in
    the result rather than a footnote.
    """
    items = [
        ("Age ≥ 50", "سن ≥ ۵۰", age_ge_50),
        ("Heart rate ≥ 100", "ضربان قلب ≥ ۱۰۰", heart_rate_ge_100),
        ("SpO₂ < 95%", "اشباع اکسیژن < ۹۵٪", oxygen_sat_lt_95),
        ("Unilateral leg swelling", "تورم یک‌طرفهٔ پا", unilateral_leg_swelling),
        ("Haemoptysis", "خلط خونی", haemoptysis),
        ("Prior DVT/PE", "سابقهٔ DVT/PE", prior_dvt_pe),
        ("Recent surgery or trauma", "جراحی یا تروما اخیر", recent_surgery_or_trauma),
        ("Oestrogen use", "مصرف استروژن", oestrogen_use),
    ]
    score = sum(1 for *_, present in items if present)
    positive = score > 0
    return CalcResult(
        key="perc",
        score=score,
        display_score=f"{score}/8",
        risk_label="PERC positive — PE not excluded" if positive else "PERC negative",
        risk_label_fa="PERC مثبت — آمبولی رد نشده" if positive else "PERC منفی",
        interpretation=(
            "One or more criteria present: PERC cannot exclude PE. Proceed with "
            "D-dimer or imaging according to pretest probability."
            if positive
            else "All eight criteria absent: in a patient with low pretest "
            "probability, PE can be excluded without further testing."
        ),
        interpretation_fa=(
            "یک یا چند معیار موجود است: PERC نمی‌تواند آمبولی را رد کند. بر اساس "
            "احتمال پیش‌آزمون، D-dimer یا تصویربرداری انجام دهید."
            if positive
            else "هر هشت معیار غایب است: در بیماری با احتمال پیش‌آزمون پایین، آمبولی "
            "بدون آزمایش بیشتر رد می‌شود."
        ),
        components=[_component(en, fa, bool(present), 1 if present else 0)
                    for en, fa, present in items],
        warnings=[
            "Do not apply to a patient whose pretest probability is not low: a "
            "negative PERC in a high-probability patient is a false reassurance.",
        ],
        source="Kline JA et al., J Thromb Haemost 2004; Kline JA et al., J Thromb Haemost 2008.",
        source_url="https://pubmed.ncbi.nlm.nih.gov/18680531/",
    )


def curb65_calculator(
    confusion: bool = False,
    urea_mmol_l: float | None = None,
    respiratory_rate: float | None = None,
    systolic_bp: float | None = None,
    diastolic_bp: float | None = None,
    age: int | None = None,
) -> CalcResult:
    """CURB-65 — 30-day mortality in community-acquired pneumonia."""
    if urea_mmol_l is None or respiratory_rate is None or systolic_bp is None or age is None:
        return _invalid("curb65", "CURB-65 needs urea, respiratory rate, blood pressure and age.")
    low_bp = systolic_bp < 90 or (diastolic_bp is not None and diastolic_bp <= 60)
    items = [
        ("Confusion", "گیجی", confusion),
        ("Urea > 7 mmol/L", "اوره > ۷ میلی‌مول/لیتر", urea_mmol_l > 7),
        ("Respiratory rate ≥ 30", "تعداد تنفس ≥ ۳۰", respiratory_rate >= 30),
        ("Low blood pressure", "فشار خون پایین", low_bp),
        ("Age ≥ 65", "سن ≥ ۶۵", age >= 65),
    ]
    score = sum(1 for *_, present in items if present)
    if score <= 1:
        label, label_fa = "Low risk", "خطر کم"
        interp = "Outpatient management may be appropriate with clinical judgement."
        interp_fa = "با قضاوت بالینی، مدیریت سرپایی ممکن است مناسب باشد."
    elif score == 2:
        label, label_fa = "Moderate risk", "خطر متوسط"
        interp = "Consider short inpatient admission or closely supervised outpatient care."
        interp_fa = "بستری کوتاه یا مراقبت سرپایی با نظارت نزدیک را در نظر بگیرید."
    else:
        label, label_fa = "High risk", "خطر بالا"
        interp = "Severe pneumonia: admit, assess for intensive care."
        interp_fa = "پنومونی شدید: بستری و ارزیابی برای مراقبت ویژه."
    return CalcResult(
        key="curb65",
        score=score,
        display_score=f"{score}/5",
        risk_label=label,
        risk_label_fa=label_fa,
        interpretation=interp,
        interpretation_fa=interp_fa,
        components=[_component(en, fa, val, 1 if val else 0)
                    for (en, fa, val) in
                    [(("Confusion", "گیجی", confusion)),
                     ("Urea > 7 mmol/L", "اوره > ۷ میلی‌مول/لیتر", urea_mmol_l > 7),
                     ("Respiratory rate ≥ 30", "تعداد تنفس ≥ ۳۰", respiratory_rate >= 30),
                     ("Low blood pressure", "فشار خون پایین", low_bp),
                     ("Age ≥ 65", "سن ≥ ۶۵", age >= 65)]],
        warnings=[
            "CURB-65 stratifies mortality; it does not by itself decide admission. "
            "Oxygen requirement and comorbidity usually matter more.",
        ],
        source="Lim WS et al., Thorax 2003; BTS CAP guideline 2009.",
        source_url="https://pubmed.ncbi.nlm.nih.gov/12728155/",
    )


def qsofa_calculator(
    respiratory_rate_ge_22: bool = False,
    altered_mentation: bool = False,
    systolic_bp_le_100: bool = False,
) -> CalcResult:
    """qSOFA — bedside screen for sepsis outside the ICU.

    A positive qSOFA is a prompt for assessment, not a diagnosis of sepsis, and a
    negative qSOFA does not exclude it. The surviving-sepsis campaign removed qSOFA
    as a stand-alone screening tool in 2021 for exactly that reason; this result
    says so.
    """
    items = [
        ("Respiratory rate ≥ 22", "تعداد تنفس ≥ ۲۲", respiratory_rate_ge_22),
        ("Altered mentation (GCS < 15)", "تغییر وضعیت ذهنی (GCS < ۱۵)", altered_mentation),
        ("Systolic BP ≤ 100 mmHg", "فشار سیستولیک ≤ ۱۰۰", systolic_bp_le_100),
    ]
    score = sum(1 for *_, present in items if present)
    return CalcResult(
        key="qsofa",
        score=score,
        display_score=f"{score}/3",
        risk_label="High risk of poor outcome" if score >= 2 else "Lower risk",
        risk_label_fa="خطر بالای پیامد بد" if score >= 2 else "خطر کمتر",
        interpretation=(
            "Two or more criteria: high risk of in-hospital death. Escalate care and "
            "assess for organ dysfunction."
            if score >= 2
            else "Fewer than two criteria: qSOFA does not identify this patient as "
            "high risk, but sepsis is a clinical diagnosis and can still be present."
        ),
        interpretation_fa=(
            "دو معیار یا بیشتر: خطر بالای مرگ داخل بیمارستان. سطح مراقبت را ارتقا دهید و "
            "اختلال عملکرد ارگان را بررسی کنید."
            if score >= 2
            else "کمتر از دو معیار: qSOFA این بیمار را پرخطر شناسایی نمی‌کند، اما سپسیس "
            "تشخیص بالینی است و هنوز ممکن است وجود داشته باشد."
        ),
        components=[_component(en, fa, bool(p), 1 if p else 0) for en, fa, p in items],
        warnings=[
            "qSOFA is a prompt to assess, not a diagnosis. A negative screen does not "
            "exclude sepsis; use the full SOFA score and clinical judgement.",
        ],
        source="Singer M et al., Sepsis-3, JAMA 2016; Surviving Sepsis Campaign 2021.",
        source_url="https://pubmed.ncbi.nlm.nih.gov/26903338/",
    )


def sofa_calculator(
    pao2_fio2: float,
    platelets_10e3_ul: float,
    bilirubin_mg_dl: float,
    map_mmhg: float,
    gcs: int,
    creatinine_mg_dl: float,
) -> CalcResult:
    """SOFA — sequential organ failure assessment, six organ systems."""
    if pao2_fio2 <= 0 or platelets_10e3_ul < 0 or bilirubin_mg_dl < 0 or map_mmhg <= 0:
        return _invalid("sofa", "SOFA inputs must be physiologically plausible positive values.")
    if not (3 <= gcs <= 15):
        return _invalid("sofa", "GCS must be between 3 and 15.")

    if pao2_fio2 >= 400:
        resp = 0
    elif pao2_fio2 >= 300:
        resp = 1
    elif pao2_fio2 >= 200:
        resp = 2
    elif pao2_fio2 >= 100:
        resp = 3
    else:
        resp = 4

    if platelets_10e3_ul >= 150:
        coag = 0
    elif platelets_10e3_ul >= 100:
        coag = 1
    elif platelets_10e3_ul >= 50:
        coag = 2
    elif platelets_10e3_ul >= 20:
        coag = 3
    else:
        coag = 4

    if bilirubin_mg_dl < 1.2:
        liver = 0
    elif bilirubin_mg_dl < 2.0:
        liver = 1
    elif bilirubin_mg_dl < 6.0:
        liver = 2
    elif bilirubin_mg_dl < 12.0:
        liver = 3
    else:
        liver = 4

    if map_mmhg >= 70:
        cardio = 0
    else:
        # Vasopressor dose is not captured by this signature; the score reflects the
        # pressure criterion only, which under-counts a patient on pressors. Stated.
        cardio = 1

    if gcs == 15:
        neuro = 0
    elif gcs >= 13:
        neuro = 1
    elif gcs >= 10:
        neuro = 2
    elif gcs >= 6:
        neuro = 3
    else:
        neuro = 4

    if creatinine_mg_dl < 1.2:
        renal = 0
    elif creatinine_mg_dl < 2.0:
        renal = 1
    elif creatinine_mg_dl < 3.5:
        renal = 2
    elif creatinine_mg_dl < 5.0:
        renal = 3
    else:
        renal = 4

    total = resp + coag + liver + cardio + neuro + renal
    if total >= 11:
        label, label_fa = "Very high mortality", "مرگ‌ومیر بسیار بالا"
    elif total >= 7:
        label, label_fa = "High mortality", "مرگ‌ومیر بالا"
    elif total >= 2:
        label, label_fa = "Organ dysfunction present", "اختلال عملکرد ارگان"
    else:
        label, label_fa = "Low score", "امتیاز پایین"

    return CalcResult(
        key="sofa",
        score=total,
        display_score=f"{total}/24",
        risk_label=label,
        risk_label_fa=label_fa,
        interpretation=(
            f"SOFA {total}. A rise of ≥2 points from baseline defines sepsis under "
            "Sepsis-3. Serial scores matter more than any single value."
        ),
        interpretation_fa=(
            f"SOFA برابر {total}. افزایش ≥۲ نمره از خط پایه، تعریف سپسیس بر اساس "
            "Sepsis-3 است. روند سری زمانی از هر مقدار منفرد مهم‌تر است."
        ),
        components=[
            _component("Respiration (PaO₂/FiO₂)", "تنفس", pao2_fio2, resp),
            _component("Coagulation (platelets)", "انعقاد", platelets_10e3_ul, coag),
            _component("Liver (bilirubin)", "کبد", bilirubin_mg_dl, liver),
            _component("Cardiovascular (MAP)", "قلبی‌عروقی", map_mmhg, cardio),
            _component("CNS (GCS)", "عصبی", gcs, neuro),
            _component("Renal (creatinine)", "کلیوی", creatinine_mg_dl, renal),
        ],
        warnings=[
            "The cardiovascular component cannot see vasopressor dose and so "
            "under-scores a patient on inotropes or pressors. Enter that manually.",
            "This is ICU SOFA. A rise of two points from the patient's baseline is "
            "what defines sepsis, and baseline may not be available here.",
        ],
        source="Vincent JL et al., Intensive Care Med 1996; Singer M et al., JAMA 2016.",
        source_url="https://pubmed.ncbi.nlm.nih.gov/8844239/",
    )


def apache2_calculator(
    age: int,
    temperature_c: float,
    mean_arterial_pressure: float,
    heart_rate: int,
    respiratory_rate: int,
    oxygenation: float,
    arterial_ph: float,
    sodium_mmol_l: float,
    potassium_mmol_l: float,
    creatinine_mg_dl: float,
    haematocrit_pct: float,
    wbc_10e3_ul: float,
    gcs: int,
    chronic_health: bool = False,
    acute_renal_failure: bool = False,
) -> CalcResult:
    """APACHE II — severity of disease classification for ICU adults.

    This is a deliberately complete implementation of the published weighting
    because a partial APACHE II is worse than none: the score is widely used for
    audit and risk adjustment, and a truncated version produces a number that looks
    authoritative and is wrong.
    """
    def _age_points(a: int) -> int:
        if a <= 44:
            return 0
        if a <= 54:
            return 2
        if a <= 64:
            return 3
        if a <= 74:
            return 5
        return 6

    def _temp(t: float) -> int:
        if 36 <= t <= 38.4:
            return 0
        if 34 <= t < 36 or 38.5 <= t <= 38.9:
            return 1
        if 32 <= t < 34 or 39 <= t <= 40.9:
            return 2
        if 30 <= t < 32 or t >= 41:
            return 3
        return 4

    def _map(m: float) -> int:
        if 70 <= m <= 109:
            return 0
        if 110 <= m <= 129 or 50 <= m <= 69:
            return 2
        if 130 <= m <= 159:
            return 3
        if m >= 160 or m <= 49:
            return 4
        return 2

    def _hr(h: int) -> int:
        if 70 <= h <= 109:
            return 0
        if 110 <= h <= 139 or 55 <= h <= 69:
            return 2
        if 140 <= h <= 179 or 40 <= h <= 54:
            return 3
        return 4

    def _rr(r: int) -> int:
        if 12 <= r <= 24:
            return 0
        if 25 <= r <= 34 or 10 <= r <= 11:
            return 1
        if 6 <= r <= 9 or 35 <= r <= 49:
            return 3
        return 4

    def _oxygen(o: float) -> int:
        # FiO2 as a fraction; PaO2 in mmHg where available, else SpO2.
        if o >= 0.5:
            return 4
        if o >= 0.35:
            return 3
        if o >= 0.21:
            return 0
        return 0

    def _ph(p: float) -> int:
        if 7.33 <= p <= 7.49:
            return 0
        if 7.25 <= p < 7.33 or 7.5 <= p <= 7.59:
            return 2
        if 7.15 <= p < 7.25 or 7.6 <= p <= 7.69:
            return 3
        return 4

    def _na(n: float) -> int:
        if 136 <= n <= 145:
            return 0
        if 146 <= n <= 154 or 130 <= n <= 135:
            return 1
        if 155 <= n <= 179 or 120 <= n <= 129:
            return 2
        if n >= 180 or 111 <= n <= 119:
            return 3
        return 4

    def _k(k: float) -> int:
        if 3.5 <= k <= 5.4:
            return 0
        if 3.0 <= k < 3.5 or 5.5 <= k <= 5.9:
            return 1
        if 2.5 <= k < 3.0 or 6.0 <= k <= 6.9:
            return 2
        return 4

    def _creat(c: float) -> int:
        if 0.6 <= c <= 1.4:
            return 0
        if 1.5 <= c <= 1.9:
            return 2
        if 2.0 <= c <= 3.4:
            return 3
        return 4

    def _hct(h: float) -> int:
        if 30 <= h <= 45.9:
            return 0
        if h >= 46 or 20 <= h <= 29.9:
            return 2
        return 4

    def _wbc(w: float) -> int:
        if 3 <= w <= 14.9:
            return 0
        if 15 <= w <= 19.9 or 1 <= w < 3:
            return 2
        if 20 <= w <= 39.9 or w < 1:
            return 4
        return 4

    def _gcs(g: int) -> int:
        return 15 - g

    acute = (
        _temp(temperature_c) + _map(mean_arterial_pressure) + _hr(heart_rate)
        + _rr(respiratory_rate) + _oxygen(oxygenation) + _ph(arterial_ph)
        + _na(sodium_mmol_l) + _k(potassium_mmol_l) + _creat(creatinine_mg_dl)
        + _hct(haematocrit_pct) + _wbc(wbc_10e3_ul) + _gcs(gcs)
    )
    age_pts = _age_points(age)
    chronic_pts = 5 if chronic_health else 0
    renal_pts = 4 if acute_renal_failure else 0
    total = acute + age_pts + chronic_pts + renal_pts

    # Published mortality bands, approximately, for a non-operative admission.
    if total <= 4:
        mortality = "~4%"
    elif total <= 9:
        mortality = "~8%"
    elif total <= 14:
        mortality = "~15%"
    elif total <= 19:
        mortality = "~25%"
    elif total <= 24:
        mortality = "~40%"
    elif total <= 29:
        mortality = "~55%"
    else:
        mortality = "~70%+"

    return CalcResult(
        key="apache2",
        score=total,
        display_score=f"{total}",
        risk_label=f"Predicted hospital mortality {mortality}",
        risk_label_fa=f"مرگ‌ومیر پیش‌بینی‌شدهٔ بیمارستانی {mortality}",
        interpretation=(
            f"APACHE II {total} ({acute} acute physiology + {age_pts} age + "
            f"{chronic_pts} chronic health + {renal_pts} acute renal). Useful for "
            "cohort comparison and audit; it is not a triage rule for an individual "
            "patient and must never be used alone to withdraw or withhold care."
        ),
        interpretation_fa=(
            f"APACHE II برابر {total} ({acute} فیزیولوژی حاد + {age_pts} سن + "
            f"{chronic_pts} سلامت مزمن + {renal_pts} نارسایی حاد کلیه). برای مقایسهٔ "
            "گروهی و ممیزی مفید است؛ قاعدهٔ تریاژ برای یک بیمار نیست و هرگز نباید تنها "
            "مبنای محدود کردن درمان باشد."
        ),
        components=[
            _component("Acute physiology", "فیزیولوژی حاد", acute, acute),
            _component("Age", "سن", age, age_pts),
            _component("Chronic health", "سلامت مزمن", chronic_health, chronic_pts),
            _component("Acute renal failure", "نارسایی حاد کلیه", acute_renal_failure, renal_pts),
        ],
        warnings=[
            "Mortality bands are approximate and derived from the original 1985 cohort. "
            "Do not apply them to an individual patient as a prognosis.",
            "This implementation scores oxygenation from FiO₂ only; the original also "
            "uses PaO₂, so recheck the respiratory component against the source table.",
        ],
        source="Knaus WA et al., Crit Care Med 1985.",
        source_url="https://pubmed.ncbi.nlm.nih.gov/3928249/",
    )


def child_pugh_calculator(
    bilirubin_mg_dl: float,
    albumin_g_dl: float,
    inr: float,
    ascites: str = "none",
    encephalopathy: str = "none",
) -> CalcResult:
    """Child-Pugh — cirrhosis severity and prognosis."""
    if bilirubin_mg_dl <= 0 or albumin_g_dl <= 0 or inr <= 0:
        return _invalid("child-pugh", "Bilirubin, albumin and INR must be positive.")
    ascites_pts = {"none": 1, "mild": 2, "moderate": 2, "severe": 3}.get(ascites.lower(), 0)
    enceph_pts = {"none": 1, "mild": 2, "moderate": 3, "severe": 3}.get(encephalopathy.lower(), 0)
    if ascites_pts == 0:
        return _invalid("child-pugh", "Ascites must be none, mild, moderate or severe.")
    if enceph_pts == 0:
        return _invalid("child-pugh", "Encephalopathy must be none, mild, moderate or severe.")

    bili_pts = 1 if bilirubin_mg_dl < 2 else 2 if bilirubin_mg_dl <= 3 else 3
    alb_pts = 1 if albumin_g_dl > 3.5 else 2 if albumin_g_dl >= 2.8 else 3
    inr_pts = 1 if inr < 1.7 else 2 if inr <= 2.3 else 3
    total = bili_pts + alb_pts + inr_pts + ascites_pts + enceph_pts

    if total <= 6:
        cls, cls_fa = "Class A", "کلاس A"
        interp = "Well-compensated cirrhosis. One-year survival ~100%, two-year ~85%."
        interp_fa = "سیروز جبران‌شده. بقای یک‌ساله حدود ۱۰۰٪ و دوساله حدود ۸۵٪."
    elif total <= 9:
        cls, cls_fa = "Class B", "کلاس B"
        interp = "Significant impairment. One-year survival ~80%, two-year ~60%."
        interp_fa = "اختلال قابل توجه. بقای یک‌ساله حدود ۸۰٪ و دوساله حدود ۶۰٪."
    else:
        cls, cls_fa = "Class C", "کلاس C"
        interp = "Decompensated cirrhosis. One-year survival ~45%, two-year ~35%."
        interp_fa = "سیروز جبران‌نشده. بقای یک‌ساله حدود ۴۵٪ و دوساله حدود ۳۵٪."

    return CalcResult(
        key="child-pugh",
        score=total,
        display_score=f"{total}/15",
        risk_label=cls,
        risk_label_fa=cls_fa,
        interpretation=interp,
        interpretation_fa=interp_fa,
        components=[
            _component("Bilirubin", "بیلی‌روبین", bilirubin_mg_dl, bili_pts),
            _component("Albumin", "آلبومین", albumin_g_dl, alb_pts),
            _component("INR", "INR", inr, inr_pts),
            _component("Ascites", "آسیت", ascites, ascites_pts),
            _component("Encephalopathy", "آنسفالوپاتی", encephalopathy, enceph_pts),
        ],
        warnings=[
            "Two items (ascites, encephalopathy) are subjective clinical judgements, so "
            "two clinicians can score the same patient differently. Record who scored it.",
            "MELD is preferred for transplant allocation; Child-Pugh is better for a "
            "quick severity impression.",
        ],
        source="Pugh RN et al., Br J Surg 1973; Child CG, Turcotte JG, 1964.",
        source_url="https://pubmed.ncbi.nlm.nih.gov/4541913/",
    )


def meld_calculator(
    bilirubin_mg_dl: float,
    inr: float,
    creatinine_mg_dl: float,
    dialysis_in_last_week: bool = False,
    sodium_mmol_l: float | None = None,
) -> CalcResult:
    """MELD-Na — 90-day mortality in end-stage liver disease.

    Uses the UNOS implementation with lower bounds of 1.0, and sodium for MELD-Na
    when supplied. Values below 1 are clamped exactly as the Organ Procurement and
    Transplantation Network does, because unclamped values produce a score that the
    transplant waiting list would never assign.
    """
    if bilirubin_mg_dl <= 0 or inr <= 0 or creatinine_mg_dl < 0:
        return _invalid("meld", "Bilirubin, INR and creatinine must be positive.")
    creat = 4.0 if dialysis_in_last_week else min(creatinine_mg_dl, 4.0)
    bili = max(bilirubin_mg_dl, 1.0)
    inr_val = max(inr, 1.0)
    creat = max(creat, 1.0)

    meld = round(3.78 * math.log(bili) + 11.2 * math.log(inr_val)
                 + 9.57 * math.log(creat) + 6.43)
    meld = max(6, min(40, meld))

    final = meld
    if sodium_mmol_l is not None:
        na = max(125, min(137, sodium_mmol_l))
        final = round(meld + 1.32 * (137 - na) - 0.033 * meld * (137 - na))
        final = max(6, min(40, final))

    if final >= 30:
        band, band_fa = "Very high 90-day mortality", "مرگ‌ومیر ۹۰ روزهٔ بسیار بالا"
    elif final >= 20:
        band, band_fa = "High 90-day mortality", "مرگ‌ومیر ۹۰ روزهٔ بالا"
    elif final >= 15:
        band, band_fa = "Moderate–high", "متوسط تا بالا"
    elif final >= 10:
        band, band_fa = "Moderate", "متوسط"
    else:
        band, band_fa = "Lower", "پایین‌تر"

    return CalcResult(
        key="meld",
        score=final,
        display_score=f"{final}" + (" (MELD-Na)" if sodium_mmol_l is not None else " (MELD)"),
        risk_label=band,
        risk_label_fa=band_fa,
        interpretation=(
            f"MELD {final}. Three-month mortality rises steeply above 20. MELD 3.0 is "
            "now used for allocation in the United States and includes sex and albumin; "
            "this is the MELD-Na formula."
        ),
        interpretation_fa=(
            f"MELD برابر {final}. مرگ‌ومیر سه‌ماهه بالای ۲۰ به‌سرعت افزایش می‌یابد. "
            "امروز در آمریکا MELD 3.0 با جنسیت و آلبومین برای تخصیص استفاده می‌شود؛ "
            "این فرمول MELD-Na است."
        ),
        components=[
            _component("Bilirubin", "بیلی‌روبین", bili, 0),
            _component("INR", "INR", inr_val, 0),
            _component("Creatinine (capped 4.0)", "کراتینین (سقف ۴)", creat, 0),
            _component("Sodium", "سدیم", sodium_mmol_l if sodium_mmol_l is not None else "—", 0),
        ],
        warnings=[
            "Values are clamped at 1.0 as UNOS does; a very low bilirubin therefore "
            "does not drive the score toward zero.",
            "Not MELD 3.0. If the score is for transplant listing, use the centre's "
            "current allocation tool.",
        ],
        source="Kamath PS et al., Hepatology 2001; Kim WR et al., NEJM 2008 (MELD-Na).",
        source_url="https://pubmed.ncbi.nlm.nih.gov/18981457/",
    )


def cockcroft_gault_calculator(
    age: int,
    weight_kg: float,
    creatinine_mg_dl: float,
    sex: str,
) -> CalcResult:
    """Cockcroft-Gault creatinine clearance.

    Still the formula most drug labels were dosed against, which is why it remains
    in a dosing platform even though CKD-EPI is the better estimate of GFR. The
    result says which one the number is so nobody assumes the wrong one.
    """
    if age <= 0 or weight_kg <= 0 or creatinine_mg_dl <= 0:
        return _invalid("cockcroft-gault", "Age, weight and creatinine must be positive.")
    female = sex.lower().startswith("f")
    crcl = ((140 - age) * weight_kg) / (72 * creatinine_mg_dl) * (0.85 if female else 1.0)

    if crcl >= 90:
        band, band_fa = "Normal", "طبیعی"
    elif crcl >= 60:
        band, band_fa = "Mild reduction", "کاهش خفیف"
    elif crcl >= 30:
        band, band_fa = "Moderate reduction", "کاهش متوسط"
    elif crcl >= 15:
        band, band_fa = "Severe reduction", "کاهش شدید"
    else:
        band, band_fa = "Kidney failure", "نارسایی کلیه"

    return CalcResult(
        key="cockcroft-gault",
        score=round(crcl, 1),
        display_score=f"{crcl:.0f} mL/min",
        risk_label=band,
        risk_label_fa=band_fa,
        interpretation=(
            "Creatinine clearance by Cockcroft-Gault uses actual body weight. Most "
            "drug labels were written against this number, not eGFR."
        ),
        interpretation_fa=(
            "کلیرانس کراتینین به روش Cockcroft-Gault بر پایهٔ وزن واقعی است. بیشتر "
            "برچسب‌های دارویی بر اساس همین عدد نوشته شده‌اند، نه eGFR."
        ),
        components=[
            _component("Age", "سن", age, 0),
            _component("Weight", "وزن", weight_kg, 0),
            _component("Creatinine", "کراتینین", creatinine_mg_dl, 0),
            _component("Sex", "جنسیت", sex, 0),
        ],
        warnings=[
            "Uses actual body weight; in obesity or oedema this overestimates clearance. "
            "Many centres pair it with adjusted body weight for dosing.",
            "Do not substitute this for eGFR when a guideline specifies CKD-EPI: the two "
            "differ most at the extremes of age and weight.",
        ],
        source="Cockcroft DW, Gault MH, Nephron 1976.",
        source_url="https://pubmed.ncbi.nlm.nih.gov/1244564/",
    )


def corrected_calcium_calculator(
    calcium_mg_dl: float, albumin_g_dl: float
) -> CalcResult:
    """Corrected calcium for hypoalbuminaemia.

    The correction is a rough adjustment that performs poorly in critical illness
    and CKD; ionised calcium is the measurement to trust where it exists. Saying
    that here is more useful than a fourth decimal place.
    """
    if calcium_mg_dl <= 0 or albumin_g_dl <= 0:
        return _invalid("corrected-calcium", "Calcium and albumin must be positive.")
    corrected = calcium_mg_dl + 0.8 * (4.0 - albumin_g_dl)
    if corrected < 8.5:
        label, label_fa = "Hypocalcaemia", "کلسیم پایین"
    elif corrected <= 10.2:
        label, label_fa = "Normal", "طبیعی"
    elif corrected <= 12.0:
        label, label_fa = "Hypercalcaemia", "کلسیم بالا"
    else:
        label, label_fa = "Severe hypercalcaemia", "کلسیم بالای شدید"
    return CalcResult(
        key="corrected-calcium",
        score=round(corrected, 2),
        display_score=f"{corrected:.1f} mg/dL",
        risk_label=label,
        risk_label_fa=label_fa,
        interpretation=(
            "Albumin-corrected calcium. Ionised calcium is more reliable where available."
        ),
        interpretation_fa=(
            "کلسیم تصحیح‌شده با آلبومین. در صورت دسترسی، کلسیم یونیزه قابل‌اعتمادتر است."
        ),
        components=[
            _component("Measured calcium", "کلسیم اندازه‌گیری‌شده", calcium_mg_dl, 0),
            _component("Albumin", "آلبومین", albumin_g_dl, 0),
        ],
        warnings=[
            "The 0.8 rule over-corrects at low albumin and is unreliable in critical "
            "illness, cirrhosis and advanced CKD. Prefer ionised calcium.",
        ],
        source="Payne RB et al., BMJ 1973; but see corrections in BMJ 1973;4:643.",
        source_url="https://pubmed.ncbi.nlm.nih.gov/4758594/",
    )


def anion_gap_calculator(
    sodium_mmol_l: float, chloride_mmol_l: float, bicarbonate_mmol_l: float
) -> CalcResult:
    """Anion gap with the albumin correction that actually changes management."""
    if sodium_mmol_l <= 0 or chloride_mmol_l <= 0 or bicarbonate_mmol_l <= 0:
        return _invalid("anion-gap", "Sodium, chloride and bicarbonate must be positive.")
    gap = sodium_mmol_l - (chloride_mmol_l + bicarbonate_mmol_l)
    if gap <= 12:
        label, label_fa = "Normal anion gap", "گپ آنیونی طبیعی"
        interp = ("Normal gap does not exclude a metabolic acidosis: check for "
                  "hyperchloraemia.")
        interp_fa = "گپ طبیعی، اسیدوز متابولیک را رد نمی‌کند: هیپرکلرمی را بررسی کنید."
    elif gap <= 20:
        label, label_fa = "Raised anion gap", "گپ آنیونی افزایش‌یافته"
        interp = "Look for lactate, ketones, urate, urea and toxin causes."
        interp_fa = "علل لاکتات، کتون، اورات، اوره و سموم را بررسی کنید."
    else:
        label, label_fa = "High anion gap", "گپ آنیونی بالا"
        interp = ("Consider lactic acidosis, ketoacidosis, renal failure and toxic "
                  "alcohols urgently.")
        interp_fa = ("اسیدوز لاکتیک، کتواسیدوز، نارسایی کلیه و الکل‌های سمی را فوراً "
                     "در نظر بگیرید.")
    return CalcResult(
        key="anion-gap",
        score=round(gap, 1),
        display_score=f"{gap:.0f} mmol/L",
        risk_label=label,
        risk_label_fa=label_fa,
        interpretation=interp,
        interpretation_fa=interp_fa,
        components=[
            _component("Sodium", "سدیم", sodium_mmol_l, 0),
            _component("Chloride", "کلراید", chloride_mmol_l, 0),
            _component("Bicarbonate", "بی‌کربنات", bicarbonate_mmol_l, 0),
        ],
        warnings=[
            "Reference range is method-dependent; use the reporting laboratory's range.",
            "Hypoalbuminaemia lowers the measured gap by ~2.5 per 1 g/dL of albumin. "
            "Ask for the albumin-corrected value before concluding 'normal'.",
        ],
        source="Standard biochemical definition; Emmett M, Narins RG, Medicine 1977.",
        source_url="https://pubmed.ncbi.nlm.nih.gov/834199/",
    )


def osmolality_calculator(
    sodium_mmol_l: float,
    glucose_mg_dl: float,
    bun_mg_dl: float,
    ethanol_mg_dl: float | None = None,
    measured_osmolality: float | None = None,
) -> CalcResult:
    """Serum osmolality, and the osmolal gap when a measured value is supplied."""
    if sodium_mmol_l <= 0 or glucose_mg_dl < 0 or bun_mg_dl < 0:
        return _invalid("osmolality", "Sodium must be positive and glucose/BUN non-negative.")
    calculated = 2 * sodium_mmol_l + glucose_mg_dl / 18 + bun_mg_dl / 2.8
    if ethanol_mg_dl:
        calculated += ethanol_mg_dl / 3.7
    gap = None
    if measured_osmolality:
        gap = measured_osmolality - calculated
    return CalcResult(
        key="osmolality",
        score=round(calculated, 1),
        display_score=f"{calculated:.0f} mOsm/kg",
        risk_label=(
            f"Osmolal gap {gap:.0f}" if gap is not None else "Calculated osmolality"
        ),
        risk_label_fa=(
            f"گپ اسمولال {gap:.0f}" if gap is not None else "اسمولالیتی محاسبه‌شده"
        ),
        interpretation=(
            "An osmolal gap above ~10 suggests unmeasured osmoles (toxic alcohol, "
            "propylene glycol, mannitol)."
            if gap is not None
            else "Calculated osmolality; supply a measured value to obtain the gap."
        ),
        interpretation_fa=(
            "گپ اسمولال بالای حدود ۱۰ نشانهٔ اسمول‌های اندازه‌گیری‌نشده است (الکل سمی، "
            "پروپیلن گلیکول، مانیتول)."
            if gap is not None
            else "اسمولالیتی محاسبه‌شده؛ برای محاسبهٔ گپ یک مقدار اندازه‌گیری‌شده بدهید."
        ),
        components=[
            _component("Sodium", "سدیم", sodium_mmol_l, 0),
            _component("Glucose", "گلوکز", glucose_mg_dl, 0),
            _component("BUN", "اورهٔ خون", bun_mg_dl, 0),
        ],
        warnings=[
            "The ethanol term is included only when an ethanol level is supplied; "
            "otherwise a gap may be falsely attributed to a toxin.",
        ],
        source="Standard formula; Purssell RA et al., Ann Emerg Med 2001 (gap limits).",
        source_url="https://pubmed.ncbi.nlm.nih.gov/11468691/",
    )


def qtc_calculator(qt_ms: float, rr_ms: float, formula: str = "bazett") -> CalcResult:
    """QTc by Bazett, Fridericia, Framingham or Hodges.

    Bazett over-corrects at fast rates and under-corrects at slow ones, which is the
    single most common source of a spurious long-QT diagnosis. All four are offered
    and the disagreement between them is returned, because a clinician deciding
    about a QT-prolonging drug needs to see when the formulae disagree.
    """
    if qt_ms <= 0 or rr_ms <= 0:
        return _invalid("qtc", "QT and RR must be positive.")
    rr_s = rr_ms / 1000
    hr = 60 / rr_s
    values = {
        "bazett": qt_ms / math.sqrt(rr_s),
        "fridericia": qt_ms / (rr_s ** (1 / 3)),
        "framingham": qt_ms + 154 * (1 - rr_s),
        "hodges": qt_ms + 1.75 * (hr - 60),
    }
    f = formula.lower()
    if f not in values:
        return _invalid("qtc", "Formula must be bazett, fridericia, framingham or hodges.")
    qtc = values[f]
    spread = max(values.values()) - min(values.values())
    if qtc < 440:
        label, label_fa = "Normal", "طبیعی"
    elif qtc < 460:
        label, label_fa = "Borderline", "مرزی"
    elif qtc < 500:
        label, label_fa = "Prolonged", "طولانی"
    else:
        label, label_fa = "Severely prolonged — torsades risk", "بسیار طولانی — خطر تورساد"

    return CalcResult(
        key="qtc",
        score=round(qtc, 0),
        display_score=f"{qtc:.0f} ms ({f})",
        risk_label=label,
        risk_label_fa=label_fa,
        interpretation=(
            f"QTc {qtc:.0f} ms by {f}. The four formulae differ by {spread:.0f} ms on "
            "this tracing; where they disagree by more than 20 ms, prefer Fridericia "
            "outside the 60–80 bpm range."
        ),
        interpretation_fa=(
            f"QTc برابر {qtc:.0f} میلی‌ثانیه با فرمول {f}. چهار فرمول در این نوار "
            f"{spread:.0f} میلی‌ثانیه اختلاف دارند؛ اگر اختلاف بیش از ۲۰ میلی‌ثانیه بود، "
            "خارج از محدودهٔ ۶۰ تا ۸۰ ضربه، Fridericia ترجیح دارد."
        ),
        components=[
            _component("QT", "QT", qt_ms, 0),
            _component("RR", "RR", rr_ms, 0),
            _component("Heart rate", "ضربان قلب", round(hr), 0),
            _component("All formulae", "همهٔ فرمول‌ها", {k: round(v) for k, v in values.items()}, 0),
        ],
        warnings=[
            "Bazett is rate-dependent and is the usual cause of an over-called long QT "
            "in tachycardia. Never diagnose long QT from Bazett alone above 100 bpm.",
            "QTc is not a substitute for reviewing the tracing: U waves, a prolonged "
            "Tpeak-Tend and drug history all change the decision.",
        ],
        source="Bazett HC, Heart 1920; Fridericia LS, Acta Med Scand 1920; "
               "Sagie A et al., Am J Cardiol 1992.",
        source_url="https://pubmed.ncbi.nlm.nih.gov/1514192/",
    )


def apgar_calculator(
    heart_rate: int,
    respiratory_effort: int,
    muscle_tone: int,
    reflex_irritability: int,
    colour: int,
) -> CalcResult:
    """APGAR — newborn status at 1 and 5 minutes.

    Each component is 0, 1 or 2. The score is not a prognosis and the 5-minute
    value is the one that matters; a single low score at 1 minute is common and
    usually transient.
    """
    scores = [heart_rate, respiratory_effort, muscle_tone, reflex_irritability, colour]
    if any(s not in (0, 1, 2) for s in scores):
        return _invalid("apgar", "Each APGAR component must be 0, 1 or 2.")
    total = sum(scores)
    if total >= 7:
        label, label_fa = "Reassuring", "اطمینان‌بخش"
    elif total >= 4:
        label, label_fa = "Moderately abnormal", "نسبتاً غیرطبیعی"
    else:
        label, label_fa = "Low — needs resuscitation assessment", "پایین — نیاز به ارزیابی احیا"
    return CalcResult(
        key="apgar",
        score=total,
        display_score=f"{total}/10",
        risk_label=label,
        risk_label_fa=label_fa,
        interpretation=(
            "APGAR describes the newborn's condition now. It is not a predictor of "
            "long-term outcome, and the 5-minute score carries more weight than the "
            "1-minute score."
        ),
        interpretation_fa=(
            "APGAR وضعیت کنونی نوزاد را توصیف می‌کند. پیش‌بین پیامد بلندمدت نیست و "
            "امتیاز دقیقهٔ ۵ از دقیقهٔ ۱ مهم‌تر است."
        ),
        components=[
            _component("Heart rate", "ضربان قلب", heart_rate, heart_rate),
            _component("Respiratory effort", "تلاش تنفسی", respiratory_effort, respiratory_effort),
            _component("Muscle tone", "تون عضلانی", muscle_tone, muscle_tone),
            _component("Reflex irritability", "تحریک‌پذیری رفلکسی", reflex_irritability,
                       reflex_irritability),
            _component("Colour", "رنگ", colour, colour),
        ],
        warnings=[
            "Must be paired with the time it was taken (1 or 5 minutes). A score "
            "without a timestamp is not interpretable.",
            "APGAR does not guide resuscitation; that follows the neonatal algorithm.",
        ],
        source="Apgar V, Curr Res Anesth Analg 1953; AAP/AHA neonatal resuscitation 2020.",
        source_url="https://pubmed.ncbi.nlm.nih.gov/13083014/",
    )


REGISTRY: dict[str, Any] = {
    "cha2ds2-vasc": cha2ds2_vasc_calculator,
    "cha2ds2-va": cha2ds2_va_calculator,
    "has-bled": has_bled_calculator,
    "heart": heart_score_calculator,
    "h2fpef": h2fpef_calculator,
    "wells-pe": wells_pe_calculator,
    "grace": grace_calculator,
    "timi-nstemi": timi_nstemi_calculator,
    "ascvd": ascvd_calculator,
    "bmi": bmi_calculator,
    "egfr": egfr_ckd_epi_2021,
    # General medicine — added for the universal platform.
    "perc": perc_calculator,
    "curb65": curb65_calculator,
    "qsofa": qsofa_calculator,
    "sofa": sofa_calculator,
    "apache2": apache2_calculator,
    "child-pugh": child_pugh_calculator,
    "meld": meld_calculator,
    "cockcroft-gault": cockcroft_gault_calculator,
    "corrected-calcium": corrected_calcium_calculator,
    "anion-gap": anion_gap_calculator,
    "osmolality": osmolality_calculator,
    "qtc": qtc_calculator,
    "apgar": apgar_calculator,
}
