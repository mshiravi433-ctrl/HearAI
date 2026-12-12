"""The CardioAI analyser: one deterministic engine that fuses every signal.

The platform previously exposed separate engines (triage, differential, ECG,
interactions). Real clinical reasoning does not respect those boundaries — a
troponin belongs next to the ECG, the ECG next to the potassium, and the
potassium next to the medication list. `analyse()` assembles a single,
auditable *clinical picture* from whatever the caller can supply and returns:

    findings   — every abnormality detected, each with a severity, a bilingual
                 explanation and the explicit rule that produced it;
    urgencies  — an ordered escalation ladder (the maximum severity wins);
    differential — hypothesis list from the curated knowledge base;
    medication_issues — DDI flags plus renal/hepatic dosing warnings;
    gaps       — data that would materially change the assessment;
    cross_signals — conditions that only become visible when two domains are
                 read together (e.g. hyperkalaemia + AV block + spironolactone).

Design constraints (Master Spec §5.5, §12.4):
1. **Escalation only** — a finding may raise urgency, never lower it.
2. **Transparent** — every finding names a deterministic rule id.
3. **No invented numbers** — thresholds are standard, cited clinical cut-offs.
4. **Decision support** — the output is labelled heuristic and requires a clinician.
"""

from __future__ import annotations

from typing import Any

from app.core.knowledge import KnowledgeBase
from app.engines.differential import diagnose
from app.engines.interactions import check_interactions
from app.engines.triage import triage

_SEVERITY_ORDER = {"critical": 4, "major": 3, "moderate": 2, "minor": 1, "info": 0}


def _finding(
    rule_id: str,
    severity: str,
    title_en: str,
    title_fa: str,
    detail_en: str,
    detail_fa: str,
    domain: str,
    evidence: str = "established",
) -> dict[str, Any]:
    return {
        "rule_id": rule_id,
        "severity": severity,
        "domain": domain,
        "title_en": title_en,
        "title_fa": title_fa,
        "detail_en": detail_en,
        "detail_fa": detail_fa,
        "evidence": evidence,
    }


# --------------------------------------------------------------- lab rules
LAB_RULES = [
    # id, lab, predicate, severity, titles/detail, evidence
    {
        "id": "lab-troponin-elevated",
        "lab": "troponin_ng_l",
        "test": lambda v: v > 14,
        "severity": "critical",
        "domain": "labs",
        "title_en": "Troponin above the 99th-percentile upper reference limit",
        "title_fa": "تروپونین بالاتر از حد بالای مرجع (صدک ۹۹)",
        "detail_en": "Any elevation above the assay's 99th percentile is myocardial injury; a rise-and-fall pattern with ischaemic symptoms or ECG change defines myocardial infarction. Repeat in 1–3 hours and obtain a 12-lead ECG now.",
        "detail_fa": "هر افزایش بالاتر از صدک ۹۹ سنجش، آسیب میوکارد است؛ الگوی افزایش و کاهش همراه علائم ایسکمی یا تغییر ECG، انفارکتوس میوکارد را تعریف می‌کند. تکرار در ۱ تا ۳ ساعت و نوار قلب ۱۲ لید همین حالا.",
        "evidence": "established",
    },
    {
        "id": "lab-potassium-high",
        "lab": "potassium_mmol_l",
        "test": lambda v: v >= 6.0,
        "severity": "critical",
        "domain": "labs",
        "title_en": "Severe hyperkalaemia",
        "title_fa": "هیپرکالمی شدید",
        "detail_en": "K+ ≥ 6.0 mmol/L risks ventricular arrhythmia. Give IV calcium for membrane stabilisation if ECG changes are present, shift potassium with insulin–glucose, and remove it (diuretic, binder, dialysis). Repeat the sample to exclude haemolysis.",
        "detail_fa": "K+ ≥ ۶ خطر آریتمی بطنی دارد. در صورت تغییر ECG، کلسیم وریدی برای تثبیت غشا، جابه‌جایی پتاسیم با انسولین-گلوکز و حذف آن (دیورتیک، بایندر، دیالیز). نمونه را برای رد همولیز تکرار کنید.",
    },
    {
        "id": "lab-potassium-high-moderate",
        "lab": "potassium_mmol_l",
        "test": lambda v: 5.5 <= v < 6.0,
        "severity": "major",
        "domain": "labs",
        "title_en": "Moderate hyperkalaemia",
        "title_fa": "هیپرکالمی متوسط",
        "detail_en": "K+ 5.5–5.9 mmol/L requires review of ACEi/ARB/ARNI, MRA and potassium supplements, an ECG, and a repeat level within 24 hours.",
        "detail_fa": "K+ ۵٫۵ تا ۵٫۹ نیازمند بازبینی ACEi/ARB/ARNI، MRA و مکمل پتاسیم، نوار قلب و تکرار سطح ظرف ۲۴ ساعت است.",
    },
    {
        "id": "lab-potassium-low",
        "lab": "potassium_mmol_l",
        "test": lambda v: v < 3.0,
        "severity": "major",
        "domain": "labs",
        "title_en": "Severe hypokalaemia",
        "title_fa": "هیپوکالمی شدید",
        "detail_en": "K+ < 3.0 mmol/L predisposes to torsades de pointes, especially with QT-prolonging drugs or digoxin. Replace potassium and magnesium and obtain an ECG.",
        "detail_fa": "K+ کمتر از ۳ مستعدکننده تورساد دو پوینت است، به‌ویژه با داروهای طولانی‌کننده QT یا دیگوکسین. پتاسیم و منیزیم را جایگزین و نوار قلب بگیرید.",
    },
    {
        "id": "lab-sodium-low",
        "lab": "sodium_mmol_l",
        "test": lambda v: v < 130,
        "severity": "major",
        "domain": "labs",
        "title_en": "Significant hyponatraemia",
        "title_fa": "هیپوناترمی قابل‌توجه",
        "detail_en": "Na+ < 130 mmol/L in heart failure often reflects hypervolaemia or thiazide/SSRI effect; it predicts worse outcomes. Assess volume status before changing diuretics.",
        "detail_fa": "Na+ کمتر از ۱۳۰ در نارسایی قلبی اغلب بازتاب هایپروولمی یا اثر تیازید/SSRI است و پیش‌آگهی بدتری دارد. قبل از تغییر دیورتیک، وضعیت حجم را ارزیابی کنید.",
    },
    {
        "id": "lab-creatinine-high",
        "lab": "creatinine_mg_dl",
        "test": lambda v: v > 2.0,
        "severity": "major",
        "domain": "labs",
        "title_en": "Significant renal impairment",
        "title_fa": "اختلال قابل‌توجه عملکرد کلیه",
        "detail_en": "Creatinine > 2.0 mg/dL changes dosing for DOACs, many antibiotics and diuretics. Calculate eGFR and review renally cleared drugs.",
        "detail_fa": "کراتینین بالای ۲ دوز DOAC، بسیاری از آنتی‌بیوتیک‌ها و دیورتیک‌ها را تغییر می‌دهد. eGFR را محاسبه و داروهای با دفع کلیوی را بازبینی کنید.",
    },
    {
        "id": "lab-glucose-high",
        "lab": "glucose_mg_dl",
        "test": lambda v: v >= 250,
        "severity": "moderate",
        "domain": "labs",
        "title_en": "Marked hyperglycaemia",
        "title_fa": "هیپرگلیسمی بارز",
        "detail_en": "Glucose ≥ 250 mg/dL worsens ischaemic injury and, with SGLT2 inhibitors, raises the risk of euglycaemic ketoacidosis. Check ketones if the patient is unwell.",
        "detail_fa": "گلوکز ≥ ۲۵۰ آسیب ایسکمیک را بدتر می‌کند و با مهارکننده‌های SGLT2 خطر کتواسیدوز اوگلیسمیک را بالا می‌برد. در بیمار بدحال کتون را بررسی کنید.",
    },
    {
        "id": "lab-haemoglobin-low",
        "lab": "haemoglobin_g_dl",
        "test": lambda v: v < 9.0,
        "severity": "major",
        "domain": "labs",
        "title_en": "Anaemia may be causing or worsening cardiac symptoms",
        "title_fa": "کم‌خونی می‌تواند علت یا تشدیدکننده علائم قلبی باشد",
        "detail_en": "Hb < 9 g/dL reduces oxygen delivery and can precipitate angina or heart failure. Look for bleeding, especially in patients on antithrombotics.",
        "detail_fa": "هموگلوبین کمتر از ۹ تحویل اکسیژن را کم و می‌تواند آنژین یا نارسایی قلبی را برانگیزد. به‌ویژه در بیماران تحت ضدترومبوز به دنبال خونریزی باشید.",
    },
    {
        "id": "lab-inr-high",
        "lab": "inr",
        "test": lambda v: v >= 5.0,
        "severity": "critical",
        "domain": "labs",
        "title_en": "INR ≥ 5.0 — high bleeding risk",
        "title_fa": "INR ≥ ۵ — خطر خونریزی بالا",
        "detail_en": "Withhold warfarin, give vitamin K 1–2 mg PO (or 5–10 mg IV with major bleeding plus 4-factor PCC), and recheck INR in 24 hours.",
        "detail_fa": "وارفارین را قطع، ویتامین K ۱ تا ۲ میلی‌گرم خوراکی (یا ۵ تا ۱۰ وریدی در خونریزی عمده به‌همراه PCC چهارعاملی) و INR را ۲۴ ساعت بعد تکرار کنید.",
    },
    {
        "id": "lab-inr-low",
        "lab": "inr",
        "test": lambda v: v < 2.0,
        "severity": "moderate",
        "domain": "labs",
        "title_en": "INR below the therapeutic range (AF/valve)",
        "title_fa": "INR زیر محدوده درمانی (AF/دریچه)",
        "detail_en": "Sub-therapeutic INR exposes the patient to thromboembolism. Check adherence, diet and interacting drugs before increasing the dose.",
        "detail_fa": "INR زیر درمانی بیمار را در معرض ترومبوآمبولی قرار می‌دهد. قبل از افزایش دوز، پایبندی، رژیم و داروهای متداخل را بررسی کنید.",
    },
]


VITAL_RULES = [
    {
        "id": "vital-hypotension-shock",
        "test": lambda v: v.get("sbp") is not None and v["sbp"] < 90,
        "severity": "critical",
        "title_en": "Hypotension — assess for shock",
        "title_fa": "افت فشار خون — ارزیابی شوک",
        "detail_en": "SBP < 90 mmHg with hypoperfusion (lactate, oliguria, mottling) is shock. Check lactate, JVP, lung sounds and bedside echo; do not give a fluid bolus before identifying the type of shock.",
        "detail_fa": "SBP کمتر از ۹۰ با هیپوپرفیوژن (لاکتات، الیگوری، مottling) شوک است. لاکتات، JVP، صداهای ریوی و اکوی بالینی را بررسی کنید؛ قبل از تشخیص نوع شوک بولوس مایع ندهید.",
    },
    {
        "id": "vital-tachycardia",
        "test": lambda v: v.get("heart_rate") is not None and v["heart_rate"] > 120,
        "severity": "major",
        "title_en": "Marked tachycardia",
        "title_fa": "تاکی‌کاردی بارز",
        "detail_en": "HR > 120/min needs an ECG to distinguish AF, flutter, SVT, VT and sinus tachycardia from pain, fever, anaemia or hypovolaemia.",
        "detail_fa": "ضربان بالای ۱۲۰ نیازمند نوار قلب برای تفکیک AF، فلاتر، SVT، VT و تاکی‌کاردی سینوسی ناشی از درد، تب، کم‌خونی یا هیپوولمی است.",
    },
    {
        "id": "vital-bradycardia",
        "test": lambda v: v.get("heart_rate") is not None and v["heart_rate"] < 45,
        "severity": "major",
        "title_en": "Symptomatic bradycardia risk",
        "title_fa": "خطر برادی‌کاردی علامت‌دار",
        "detail_en": "HR < 45/min may reflect AV block or drug toxicity (beta-blocker, verapamil/diltiazem, digoxin, ivabradine, amiodarone). Obtain an ECG and review the medication list.",
        "detail_fa": "ضربان کمتر از ۴۵ می‌تواند بازتاب بلوک AV یا مسمومیت دارویی باشد (بتا-بلوکر، وراپامیل/دیلتیازم، دیگوکسین، ایوابرادین، آمیودارون). نوار قلب و فهرست دارو را بازبینی کنید.",
    },
    {
        "id": "vital-hypoxia",
        "test": lambda v: v.get("spo2") is not None and v["spo2"] < 90,
        "severity": "critical",
        "title_en": "Hypoxaemia",
        "title_fa": "هیپوکسمی",
        "detail_en": "SpO2 < 90% on room air is an emergency: consider pulmonary oedema, PE, pneumonia, pneumothorax or shunt. Give oxygen to a target of 94–98% and investigate now.",
        "detail_fa": "SpO2 کمتر از ۹۰ در هوای اتاق اورژانس است: ادم ریه، PE، پنومونی، پنوموتوراکس یا شنت را در نظر بگیرید. اکسیژن تا هدف ۹۴ تا ۹۸٪ و بررسی فوری.",
    },
    {
        "id": "vital-hypertension-crisis",
        "test": lambda v: v.get("sbp") is not None and v["sbp"] >= 180,
        "severity": "moderate",
        "title_en": "Severe hypertension",
        "title_fa": "پرفشاری شدید خون",
        "detail_en": "SBP ≥ 180 needs target-organ assessment (chest pain, dyspnoea, neuro deficit, papilloedema). Without organ damage, lower BP gradually — do not drop it abruptly.",
        "detail_fa": "SBP ≥ ۱۸۰ نیازمند ارزیابی آسیب اندام هدف است (درد سینه، تنگی نفس، نقص عصبی، پاپیلادما). بدون آسیب اندام، فشار را تدریجی پایین بیاورید — ناگهانی کاهش ندهید.",
    },
    {
        "id": "vital-fever",
        "test": lambda v: v.get("temperature_c") is not None and v["temperature_c"] >= 38.3,
        "severity": "moderate",
        "title_en": "Fever with cardiac symptoms — exclude endocarditis",
        "title_fa": "تب همراه علائم قلبی — رد اندوکاردیت",
        "detail_en": "Fever plus a new murmur or embolic phenomenon requires blood cultures before antibiotics and urgent echocardiography.",
        "detail_fa": "تب به‌همراه سوفل جدید یا پدیده آمبولیک نیازمند کشت خون قبل از آنتی‌بیوتیک و اکوکاردیوگرافی فوری است.",
    },
]

ECG_RULES = [
    {
        "id": "ecg-st-elevation",
        "test": lambda e: bool(e.get("st_elevation")) or (e.get("st_elevation_mm") or 0) >= 0.1,
        "severity": "critical",
        "title_en": "ST elevation — STEMI until proven otherwise",
        "title_fa": "بالا رفتن ST — STEMI تا خلافش ثابت شود",
        "detail_en": "Activate the reperfusion pathway now. Confirm contiguous leads, check for a mirror image, and do not wait for troponin.",
        "detail_fa": "همین حالا مسیر بازگشایی را فعال کنید. لیدهای مجاور را تأیید، تصویر آینه‌ای را بررسی کنید و برای تروپونین صبر نکنید.",
    },
    {
        "id": "ecg-qrs-wide",
        "test": lambda e: (e.get("qrs_ms") or 0) >= 130,
        "severity": "major",
        "title_en": "Wide QRS",
        "title_fa": "QRS پهن",
        "detail_en": "QRS ≥ 130 ms suggests bundle branch block, ventricular rhythm or drug toxicity (sodium-channel blockers, hyperkalaemia). Correlate with the clinical picture.",
        "detail_fa": "QRS ≥ ۱۳۰ مطرح‌کننده بلوک شاخه، ریتم بطنی یا سمیت دارویی (بلاکرهای کانال سدیم، هیپرکالمی) است. با تصویر بالینی تطبیق دهید.",
    },
    {
        "id": "ecg-pr-long",
        "test": lambda e: (e.get("pr_ms") or 0) > 220,
        "severity": "moderate",
        "title_en": "Prolonged PR interval",
        "title_fa": "فاصله PR طولانی",
        "detail_en": "PR > 220 ms is first-degree AV block; review AV-nodal blocking drugs and electrolytes. Escalate if there is progression or syncope.",
        "detail_fa": "PR بیش از ۲۲۰ بلوک درجه یک AV است؛ داروهای کندکننده گره AV و الکترولیت‌ها را بازبینی کنید. در صورت پیشرفت یا سنکوپ ارتقا دهید.",
    },
    {
        "id": "ecg-qt-long",
        "test": lambda e: (e.get("qtc_ms") or 0) > 480,
        "severity": "major",
        "title_en": "Prolonged QTc",
        "title_fa": "QTc طولانی",
        "detail_en": "QTc > 480 ms raises torsades risk, especially with hypokalaemia, hypomagnesaemia, amiodarone, sotalol, ondansetron or macrolides. Correct electrolytes and stop culprits.",
        "detail_fa": "QTc بالای ۴۸۰ خطر تورساد را بالا می‌برد، به‌ویژه با هیپوکالمی، هیپومنیزیمی، آمیودارون، سوتالول، اندانسترون یا ماکرولیدها. الکترولیت‌ها را اصلاح و داروهای مسبب را قطع کنید.",
    },
    {
        "id": "ecg-af",
        "test": lambda e: bool(e.get("irregular_rr")) and (e.get("p_waves") == "absent" or e.get("rhythm") == "af"),
        "severity": "major",
        "title_en": "Irregularly irregular rhythm without P waves — atrial fibrillation",
        "title_fa": "ریتم نامنظم نامنظم بدون موج P — فیبریلاسیون دهلیزی",
        "detail_en": "Confirm with a 12-lead ECG, calculate CHA₂DS₂-VASc, and decide on anticoagulation independent of rate control.",
        "detail_fa": "با نوار ۱۲ لید تأیید، CHA₂DS₂-VASc را محاسبه و مستقل از کنترل ضربان درباره ضدانعقاد تصمیم بگیرید.",
    },
]


def _lab_name(key: str) -> str:
    return key.replace("_", " ")


def _collect_findings(
    labs: dict[str, float] | None,
    vitals: dict[str, float] | None,
    ecg: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for value_key, value in (labs or {}).items():
        if value is None:
            continue
        for rule in LAB_RULES:
            if rule["lab"] != value_key:
                continue
            try:
                hit = rule["test"](float(value))
            except (TypeError, ValueError):
                continue
            if hit:
                f = _finding(
                    rule["id"], rule["severity"], rule["title_en"], rule["title_fa"],
                    rule["detail_en"], rule["detail_fa"], "labs", rule.get("evidence", "established"),
                )
                f["value"] = value
                f["lab"] = value_key
                findings.append(f)

    if vitals:
        for rule in VITAL_RULES:
            if rule["test"](vitals):
                findings.append(
                    _finding(rule["id"], rule["severity"], rule["title_en"], rule["title_fa"],
                             rule["detail_en"], rule["detail_fa"], "vitals")
                )

    if ecg:
        for rule in ECG_RULES:
            if rule["test"](ecg):
                findings.append(
                    _finding(rule["id"], rule["severity"], rule["title_en"], rule["title_fa"],
                             rule["detail_en"], rule["detail_fa"], "ecg")
                )
    return findings


def _cross_signals(
    labs: dict[str, float] | None,
    ecg: dict[str, Any] | None,
    drugs: list[str],
    kb: KnowledgeBase,
) -> list[dict[str, Any]]:
    """Findings that only appear when two domains are read together."""
    out: list[dict[str, Any]] = []
    drug_set = {d.lower().strip() for d in drugs}
    k = (labs or {}).get("potassium_mmol_l")
    qtc = (ecg or {}).get("qtc_ms") or 0
    pr = (ecg or {}).get("pr_ms") or 0

    if k is not None and k >= 5.5 and ({pr >= 200} or {(ecg or {}).get("qrs_ms", 0) >= 120}):
        out.append(
            _finding(
                "cross-hyperkalaemia-ecg",
                "critical",
                "Hyperkalaemia with conduction delay — treat before it becomes asystole",
                "هیپرکالمی همراه تأخیر هدایت — قبل از آسیستول درمان کنید",
                "Raised potassium plus a prolonged PR or wide QRS is the classic progression to sine-wave and cardiac arrest. This combination mandates immediate IV calcium and potassium removal.",
                "پتاسیم بالا به‌همراه PR طولانی یا QRS پهن، پیشرفت کلاسیک به موج سینوسی و ایست قلبی است. این ترکیب نیازمند کلسیم وریدی فوری و حذف پتاسیم است.",
                "labs+ecg",
            )
        )

    if k is not None and k < 3.5 and qtc > 480:
        out.append(
            _finding(
                "cross-hypokalaemia-qt",
                "critical",
                "Hypokalaemia with prolonged QT — torsades risk",
                "هیپوکالمی با QT طولانی — خطر تورساد",
                "Correct potassium and magnesium before any further QT-prolonging drug is given. Place on continuous monitoring.",
                "قبل از هر داروی طولانی‌کننده QT بعدی، پتاسیم و منیزیم را اصلاح کنید. بیمار را روی مانیتورینگ مداوم بگذارید.",
                "labs+ecg",
            )
        )

    raas = drug_set & {
        "spironolactone", "eplerenone", "finrenone", "enalapril", "sacubitril-valsartan",
        "losartan", "trimethoprim",
    }
    if k is not None and k >= 5.0 and raas:
        out.append(
            _finding(
                "cross-hyperkalaemia-drugs",
                "major",
                "Potassium-raising drugs in the presence of hyperkalaemia",
                "داروهای افزاینده پتاسیم در حضور هیپرکالمی",
                f"Review or hold: {', '.join(sorted(raas))}. These reduce renal potassium excretion and compound the current level.",
                f"بازبینی یا قطع: {'، '.join(sorted(raas))}. این داروها دفع کلیوی پتاسیم را کاهش و سطح فعلی را تشدید می‌کنند.",
                "labs+meds",
            )
        )

    rate_slowing = drug_set & {
        "metoprolol", "bisoprolol", "carvedilol", "labetalol", "diltiazem", "verapamil",
        "amiodarone", "digoxin", "ivabradine", "ivabradine-2", "sotalol",
    }
    hr = 0
    if ecg and ecg.get("heart_rate"):
        hr = ecg["heart_rate"]
    if rate_slowing and hr and hr < 50:
        out.append(
            _finding(
                "cross-bradycardia-drugs",
                "major",
                "Negative chronotropes with bradycardia",
                "داروهای کاهنده ضربان همراه برادی‌کاردی",
                f"Review: {', '.join(sorted(rate_slowing))}. Consider dose reduction; if symptomatic, manage as drug-induced bradycardia.",
                f"بازبینی: {'، '.join(sorted(rate_slowing))}. کاهش دوز را در نظر بگیرید؛ در صورت علامت‌دار بودن، به‌عنوان برادی‌کاردی دارویی مدیریت کنید.",
                "ecg+meds",
            )
        )

    if "digoxin" in drug_set and k is not None and k < 3.5:
        out.append(
            _finding(
                "cross-digoxin-hypokalaemia",
                "major",
                "Hypokalaemia potentiates digoxin toxicity",
                "هیپوکالمی سمیت دیگوکسین را تقویت می‌کند",
                "Even mild hypokalaemia increases digoxin binding to Na/K-ATPase. Replace potassium and check a digoxin level if there is nausea, visual change or arrhythmia.",
                "حتی هیپوکالمی خفیف اتصال دیگوکسین به Na/K-ATPase را افزایش می‌دهد. پتاسیم را جایگزین و در صورت تهوع، تغییر بینایی یا آریتمی سطح دیگوکسین را بررسی کنید.",
                "labs+meds",
            )
        )

    return out


def analyse(
    kb: KnowledgeBase,
    *,
    symptoms: list[str] | None = None,
    age: int | None = None,
    sex: str | None = None,
    risk_factors: list[str] | None = None,
    red_flags: list[str] | None = None,
    duration_days: int | None = None,
    vitals: dict[str, float] | None = None,
    labs: dict[str, float] | None = None,
    ecg: dict[str, Any] | None = None,
    drugs: list[str] | None = None,
) -> dict[str, Any]:
    symptoms = [s for s in (symptoms or []) if s]
    drugs = [d for d in (drugs or []) if d]

    # ---------------------------------------------------------- input check
    if not symptoms and not labs and not vitals and not ecg and not drugs:
        return {
            "engine": "analyser-v2",
            "status": "insufficient_input",
            "message_en": "Provide at least one of: symptoms, vitals, labs, ECG measurements or a medication list.",
            "message_fa": "حداقل یکی از این‌ها را وارد کنید: علائم، علائم حیاتی، آزمایش‌ها، اندازه‌گیری‌های ECG یا فهرست دارو.",
        }

    findings = _collect_findings(labs, vitals, ecg)

    # --------------------------------------------------------- triage ladder
    triage_result = triage(symptoms, age, None)
    ladder: list[dict[str, Any]] = []
    if triage_result["fired_rules"]:
        ladder.append(
            {
                "source": "triage",
                "level": triage_result["level"],
                "explanation_en": triage_result["advice_en"],
                "explanation_fa": triage_result["advice_fa"],
                "rules": [r["rule_id"] for r in triage_result["fired_rules"]],
            }
        )
    worst = _SEVERITY_ORDER.get("info", 0)
    for f in findings:
        worst = max(worst, _SEVERITY_ORDER.get(f["severity"], 0))
    if worst >= _SEVERITY_ORDER["major"]:
        ladder.insert(
            0,
            {
                "source": "analyser",
                "level": "critical" if worst == _SEVERITY_ORDER["critical"] else "urgent",
                "explanation_en": (
                    "Objective data contain a high-severity abnormality; this overrides a benign symptom picture."
                    if worst == _SEVERITY_ORDER["critical"]
                    else "Objective data contain a major abnormality that needs same-day clinician review."
                ),
                "explanation_fa": (
                    "داده‌های عینی شامل یک ناهنجاری شدید است؛ این بر تصویر خوش‌خیم علائم اولویت دارد."
                    if worst == _SEVERITY_ORDER["critical"]
                    else "داده‌های عینی شامل یک ناهنجاری عمده است که نیازمند بررسی پزشک در همان روز است."
                ),
                "rules": [f["rule_id"] for f in findings if f["severity"] in {"critical", "major"}],
            },
        )

    # ------------------------------------------------------- medication risk
    medication: dict[str, Any] = {"requested": drugs, "ddi": None, "unknown_drugs": []}
    known = {d["slug"] for d in kb.drugs}
    medication["unknown_drugs"] = [d for d in drugs if d not in known]
    found = [d for d in drugs if d in known]
    if len(found) >= 2:
        medication["ddi"] = check_interactions(kb, found)

    # --------------------------------------------------------- differential
    differential = None
    if symptoms:
        differential = diagnose(kb, symptoms, age, sex, risk_factors, red_flags, duration_days)

    # ---------------------------------------------------------- cross links
    cross = _cross_signals(labs, ecg, drugs, kb)

    # ---------------------------------------------------------------- gaps
    gaps: list[str] = []
    if not ecg and (symptoms or labs):
        gaps.append("12-lead ECG")
    if not labs and (symptoms or vitals):
        gaps.append("basic labs (troponin, potassium, creatinine, glucose, haemoglobin)")
    if not vitals:
        gaps.append("vital signs (BP both arms, HR, SpO2, temperature)")
    if age is None:
        gaps.append("age (changes every prior and dosing decision)")
    if not drugs:
        gaps.append("complete medication list including herbal products")

    # Aggregate severity for the UI badge
    top_severity = "info"
    for level, value in _SEVERITY_ORDER.items():
        if worst == value:
            top_severity = level
    if triage_result["level"] == "emergency":
        top_severity = "critical"

    return {
        "engine": "analyser-v2",
        "status": "ok",
        "overall_severity": top_severity,
        "input_summary": {
            "symptom_count": len(symptoms),
            "vitals_provided": sorted((vitals or {}).keys()),
            "labs_provided": sorted((labs or {}).keys()),
            "ecg_provided": sorted((ecg or {}).keys()),
            "drug_count": len(found),
        },
        "urgencies": ladder,
        "findings": sorted(findings, key=lambda f: -_SEVERITY_ORDER.get(f["severity"], 0)),
        "cross_signals": cross,
        "medication_issues": medication,
        "differential": differential,
        "data_gaps": gaps,
        "next_steps_en": [
            "Repeat the 12-lead ECG and compare with the previous tracing.",
            "Confirm every abnormal value on a repeat sample before acting on it.",
            "Review the medication list for drugs that could cause the abnormality you found.",
            "Escalate to a senior clinician for any critical finding — do not manage it alone.",
        ],
        "next_steps_fa": [
            "نوار قلب ۱۲ لید را تکرار و با نوار قبلی مقایسه کنید.",
            "هر مقدار غیرطبیعی را روی نمونه تکراری تأیید کنید، پیش از اقدام.",
            "فهرست داروها را برای داروهایی که می‌توانند ناهنجاری یافت‌شده را ایجاد کنند بازبینی کنید.",
            "هر یافته بحرانی را به پزشک ارشد ارجاع دهید — به‌تنهایی مدیریت نکنید.",
        ],
        "limitations_en": (
            "Deterministic rule engine over the values you supplied. It cannot see the patient, "
            "cannot interpret an image, and is not a diagnosis. Heuristic and uncalibrated."
        ),
        "limitations_fa": (
            "موتور قاعده‌محور قطعی روی مقادیری که وارد کرده‌اید. بیمار را نمی‌بیند، "
            "تصویر را تفسیر نمی‌کند و تشخیص نیست. ابتکاری و کالیبره‌نشده."
        ),
        "requires_clinician": True,
    }
