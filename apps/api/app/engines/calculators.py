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
}
