"""Symptom triage engine (rules-first, safety-by-escalation).

Design rules (Master Spec §5.5):
1. Triage can only *escalate* to emergency; it never de-escalates below the
   highest rule that fired.
2. Absence of a red flag is not reassurance. The UI shows "urgent assessment
   advised" whenever chest pain or syncope is present, regardless of other
   answers.
3. Every decision lists the rules that fired so it can be audited.
4. The output is labelled `educational-triage` and requires a clinician.
"""

from __future__ import annotations

from typing import Any

# Each rule: id, required symptoms, optional modifiers, severity, action
RED_FLAG_RULES = [
    {
        "id": "rf-chest-pain-radiating",
        "requires": {"chest_pain"},
        "modifiers": {"radiating_pain", "diaphoresis", "nausea", "dyspnoea"},
        "min_modifiers": 1,
        "severity": "emergency",
        "en": "Chest pain with radiation, sweating, nausea or breathlessness suggests an acute coronary syndrome.",
        "fa": "درد قفسه سینه همراه با انتشار، تعریق، تهوع یا تنگی نفس مطرح‌کننده سندرم کرونری حاد است.",
    },
    {
        "id": "rf-syncope-exertional",
        "requires": {"syncope"},
        "modifiers": {"exertional", "palpitations"},
        "min_modifiers": 1,
        "severity": "emergency",
        "en": "Exertional or palpitation-associated syncope raises concern for significant arrhythmia or structural heart disease.",
        "fa": "سنکوپ در حین فعالیت یا همراه با تپش قلب، نگرانی آریتمی مهم یا بیماری ساختاری قلب را بالا می‌برد.",
    },
    {
        "id": "rf-chest-pain-rest",
        "requires": {"chest_pain"},
        "modifiers": {"rest_pain", "severe_pain"},
        "min_modifiers": 1,
        "severity": "urgent",
        "en": "Chest pain at rest or severe chest pain needs same-day clinical assessment.",
        "fa": "درد قفسه سینه در استراحت یا درد شدید نیازمند ارزیابی بالینی همان روز است.",
    },
    {
        "id": "rf-pulmonary-oedema",
        "requires": {"dyspnoea"},
        "modifiers": {"orthopnoea", "pnd", "weight_gain", "oedema"},
        "min_modifiers": 2,
        "severity": "emergency",
        "en": "Breathlessness with orthopnoea, nocturnal dyspnoea, oedema or rapid weight gain suggests decompensated heart failure.",
        "fa": "تنگی نفس همراه با ارتوپنه، تنگی نفس شبانه، ادم یا افزایش وزن سریع مطرح‌کننده نارسایی قلبی جبران‌نشده است.",
    },
    {
        "id": "rf-palpitations-syncope",
        "requires": {"palpitations"},
        "modifiers": {"syncope", "dyspnoea", "chest_pain"},
        "min_modifiers": 1,
        "severity": "urgent",
        "en": "Palpitations with syncope, chest pain or breathlessness require prompt ECG and assessment.",
        "fa": "تپش قلب همراه با سنکوپ، درد قفسه سینه یا تنگی نفس نیازمند ECG و ارزیابی فوری است.",
    },
    {
        "id": "rf-leg-swelling-unilateral",
        "requires": {"leg_swelling"},
        "modifiers": {"unilateral", "recent_immobilisation", "recent_surgery"},
        "min_modifiers": 1,
        "severity": "urgent",
        "en": "Unilateral leg swelling after immobilisation or surgery raises suspicion of deep vein thrombosis.",
        "fa": "تورم یک‌طرفه پا پس از بی‌حرکتی یا جراحی، شک به ترومبوز ورید عمقی را بالا می‌برد.",
    },
    {
        "id": "rf-tearing-back-pain",
        "requires": {"back_or_tearing_pain"},
        "modifiers": {"sudden_onset", "severe_pain"},
        "min_modifiers": 1,
        "severity": "emergency",
        "en": "Sudden severe tearing back or chest pain should prompt exclusion of aortic dissection.",
        "fa": "درد ناگهانی شدید و پارگی‌مانند پشت یا قفسه سینه باید دلالت بر رد دایسکشن آئورت داشته باشد.",
    },
    {
        "id": "rf-fever-new-murmur",
        "requires": {"fever"},
        "modifiers": {"new_murmur", "iv_drug_use", "prosthetic_valve"},
        "min_modifiers": 1,
        "severity": "urgent",
        "en": "Fever with a new murmur or risk factors suggests infective endocarditis — blood cultures are needed.",
        "fa": "تب همراه با سوفل جدید یا عوامل خطر مطرح‌کننده اندوکاردیت عفونی است — کشت خون لازم است.",
    },
    # ---------------------------------------------------------------------
    # The rules below were added when this project stopped being cardiology-only.
    # A universal medical tool whose red-flag lexicon only knows chest pain would
    # be actively dangerous: a stroke or a suicidal patient would get an ordinary
    # answer. Each rule uses only symptoms the lexicons above already produce,
    # plus the new keys registered beside them.
    # ---------------------------------------------------------------------
    {
        "id": "rf-stroke-focal-deficit",
        "requires": {"focal_neurology"},
        "modifiers": set(),
        "min_modifiers": 0,
        "severity": "emergency",
        "en": "Sudden focal neurological deficit is a stroke until proven otherwise — "
        "activate the local stroke pathway and record the time of onset.",
        "fa": "نقص عصبی کانونی ناگهانی تا خلاف آن ثابت نشود سکته است — مسیر سکتهٔ محلی "
        "را فعال کنید و زمان شروع را ثبت کنید.",
    },
    {
        "id": "rf-thunderclap-headache",
        "requires": {"thunderclap_headache"},
        "modifiers": set(),
        "min_modifiers": 0,
        "severity": "emergency",
        "en": "A thunderclap headache suggests subarachnoid haemorrhage and needs urgent "
        "imaging, not analgesia and discharge.",
        "fa": "سردرد رعدآسا مطرح‌کنندهٔ خونریزی زیر عنکبوتیه است و تصویربرداری فوری "
        "می‌خواهد، نه مسکن و ترخیص.",
    },
    {
        "id": "rf-self-harm",
        "requires": {"self_harm"},
        "modifiers": set(),
        "min_modifiers": 0,
        "severity": "emergency",
        "en": "Suicidal ideation is a clinical emergency. Ask directly about intent, "
        "means and plan, and follow the local mental-health escalation pathway. This "
        "system does not assess suicide risk.",
        "fa": "فکر خودکشی یک اورژانس بالینی است. مستقیماً دربارهٔ قصد، وسیله و برنامه "
        "بپرسید و مسیر ارجاع سلامت روان محلی را دنبال کنید. این سامانه خطر خودکشی را "
        "ارزیابی نمی‌کند.",
    },
    {
        "id": "rf-anaphylaxis",
        "requires": {"anaphylaxis"},
        "modifiers": set(),
        "min_modifiers": 0,
        "severity": "emergency",
        "en": "Airway swelling or anaphylaxis needs intramuscular adrenaline now; this "
        "is not a case for oral antihistamines.",
        "fa": "ادم راه هوایی یا آنافیلاکسی همین حالا آدرنالین عضلانی می‌خواهد؛ این مورد "
        "جای آنتی‌هیستامین خوراکی نیست.",
    },
    {
        "id": "rf-haemorrhage",
        "requires": {"haemorrhage"},
        "modifiers": set(),
        "min_modifiers": 0,
        "severity": "emergency",
        "en": "Major or ongoing bleeding needs immediate resuscitation and source control.",
        "fa": "خونریزی عمده یا ادامه‌دار نیاز به احیای فوری و کنترل منبع دارد.",
    },
    {
        "id": "rf-haemoptysis",
        "requires": {"haemoptysis"},
        "modifiers": {"dyspnoea"},
        "min_modifiers": 0,
        "severity": "urgent",
        "en": "Haemoptysis needs assessment for pulmonary embolism, tuberculosis, "
        "malignancy and bleeding risk; massive haemoptysis is an emergency.",
        "fa": "خلط خونی ارزیابی برای آمبولی ریوی، سل، بدخیمی و خطر خونریزی می‌خواهد؛ "
        "خلط خونی حجیم اورژانس است.",
    },
    {
        "id": "rf-altered-consciousness",
        "requires": {"altered_consciousness"},
        "modifiers": set(),
        "min_modifiers": 0,
        "severity": "emergency",
        "en": "Altered consciousness or delirium needs immediate glucose, oxygenation and "
        "neurological assessment before any other diagnosis is entertained.",
        "fa": "تغییر سطح هوشیاری یا دلیریوم پیش از هر تشخیص دیگری نیاز به بررسی فوری "
        "قند، اکسیژناسیون و وضعیت عصبی دارد.",
    },
    {
        "id": "rf-seizure",
        "requires": {"seizure"},
        "modifiers": set(),
        "min_modifiers": 0,
        "severity": "urgent",
        "en": "A first or prolonged seizure needs assessment of glucose, electrolytes and "
        "an underlying cause; status epilepticus is an emergency.",
        "fa": "تشنج نخستین یا طولانی نیاز به بررسی قند، الکترولیت‌ها و علت زمینه‌ای دارد؛ "
        "صرع مداوم اورژانس است.",
    },
    # ---------------------------------------------------------------------
    # Obstetric red flags.
    #
    # These were absent, so a pregnant patient with severe headache and a blood
    # pressure of 165/110 — pre-eclampsia until excluded — produced no rule at
    # all. A triage engine that covers the heart and not the pregnancy is not
    # safe for half the patients it sees.
    # ---------------------------------------------------------------------
    {
        "id": "rf-obstetric-hypertension",
        "requires": {"obstetric_hypertension"},
        "modifiers": set(),
        "min_modifiers": 0,
        "severity": "emergency",
        "en": (
            "Severe headache or hypertension in pregnancy (or postpartum) is "
            "pre-eclampsia until excluded. Assess blood pressure now, check urine "
            "protein and platelets, and involve obstetrics the same day — "
            "eclampsia and HELLP deteriorate quickly."
        ),
        "fa": (
            "سردرد شدید یا فشار خون بالا در بارداری (یا پس از زایمان) تا رد نشدن، "
            "پره\u200cاکلامپسی است. همین حالا فشار خون را بسنجید، پروتئین ادرار و "
            "پلاکت را بررسی کنید و همان روز با متخصص زنان تماس بگیرید؛ اکلامپسی و "
            "سندرم HELLP به‌سرعت بدتر می‌شوند."
        ),
    },
    {
        "id": "rf-obstetric-haemorrhage",
        "requires": {"obstetric_haemorrhage"},
        "modifiers": set(),
        "min_modifiers": 0,
        "severity": "emergency",
        "en": (
            "Vaginal bleeding after 20 weeks is placental abruption or praevia "
            "until excluded. Do not perform a digital vaginal examination. "
            "Transfer to obstetric care with intravenous access."
        ),
        "fa": (
            "خونریزی واژینال پس از هفتهٔ ۲۰ تا رد نشدن، کنده‌شدن جفت یا جفت سرراهی "
            "است. معاینهٔ واژینال با انگشت انجام ندهید. با دسترسی وریدی به مرکز "
            "زایمانی منتقل کنید."
        ),
    },
    {
        "id": "rf-reduced-fetal-movement",
        "requires": {"reduced_fetal_movement"},
        "modifiers": set(),
        "min_modifiers": 0,
        "severity": "urgent",
        "en": (
            "Reduced fetal movement needs same-day cardiotocography and "
            "assessment, not reassurance by phone."
        ),
        "fa": (
            "کاهش حرکت جنین نیازمند ثبت ضربان قلب جنین و ارزیابی در همان روز است، "
            "نه اطمینان‌دادن تلفنی."
        ),
    },

]

# Symptom → candidate diseases used by the differential engine.
SYMPTOM_DISEASE_MAP = {
    "chest_pain": ["stemi", "nstemi", "ccs", "acute-pericarditis", "aortic-dissection", "pulmonary-embolism"],
    "dyspnoea": ["hfref", "hfpef", "pulmonary-embolism", "af", "severe-as", "stemi"],
    "palpitations": ["af", "vt", "long-qt"],
    "syncope": ["complete-av-block", "vt", "severe-as", "hcm", "pulmonary-embolism"],
    "oedema": ["hfref", "hfpef"],
    "leg_swelling": ["pulmonary-embolism"],
    "fever": ["infective-endocarditis", "acute-pericarditis"],
    "fatigue": ["hfref", "af", "severe-as"],
    "back_or_tearing_pain": ["aortic-dissection"],
    "orthopnoea": ["hfref", "hfpef"],
    "pnd": ["hfref", "hfpef"],
    "exertional": ["ccs", "severe-as", "hcm"],
    "radiating_pain": ["stemi", "nstemi", "ccs"],
    "diaphoresis": ["stemi", "nstemi"],
}

EMERGENCY_NUMBERS = "112 / 911 (or your local emergency number)"


def triage(
    symptoms: list[str], age: int | None = None, known_conditions: list[str] | None = None
) -> dict[str, Any]:
    present = {s.lower().strip() for s in symptoms if s}
    fired: list[dict[str, Any]] = []
    for rule in RED_FLAG_RULES:
        if not rule["requires"].issubset(present):
            continue
        mods = rule["modifiers"] & present
        if len(mods) >= rule.get("min_modifiers", 1):
            fired.append(
                {
                    "rule_id": rule["id"],
                    "severity": rule["severity"],
                    "message_en": rule["en"],
                    "message_fa": rule["fa"],
                    "matched_modifiers": sorted(mods),
                }
            )

    severities = [f["severity"] for f in fired]
    if "emergency" in severities:
        level, level_fa = "emergency", "اورژانس"
        # The aspirin instruction used to be attached to every emergency. Aspirin
        # is right for a suspected myocardial infarction, and wrong in pregnancy
        # (pre-eclampsia), in stroke (before haemorrhage is excluded) and in
        # haemorrhage. One sentence for all emergencies is a patient-safety bug,
        # not a simplification.
        fired_ids = {f["rule_id"] for f in fired}
        if "rf-obstetric-hypertension" in fired_ids:
            advice_en = (
                f"Call emergency services now ({EMERGENCY_NUMBERS}) or go to the "
                "nearest obstetric unit today. Do not drive yourself. Do not take "
                "aspirin — this presentation is pre-eclampsia until excluded, and "
                "blood pressure control plus magnesium is the treatment, not aspirin."
            )
            advice_fa = (
                f"همین حالا با اورژانس تماس بگیرید ({EMERGENCY_NUMBERS}) یا امروز به "
                "نزدیک‌ترین مرکز زایمانی بروید. خودتان رانندگی نکنید. آسپرین مصرف نکنید — "
                "این وضعیت تا رد نشدن پره‌اکلامپسی است و درمان آن کنترل فشار خون و "
                "منیزیم است، نه آسپرین."
            )
        elif "rf-obstetric-haemorrhage" in fired_ids or "rf-haemorrhage" in fired_ids:
            advice_en = (
                f"Call emergency services now ({EMERGENCY_NUMBERS}). Do not drive "
                "yourself. Do not take aspirin or any antiplatelet — this is bleeding."
            )
            advice_fa = (
                f"همین حالا با اورژانس تماس بگیرید ({EMERGENCY_NUMBERS}). خودتان رانندگی "
                "نکنید. آسپرین یا هر ضدپلاکت مصرف نکنید — این خونریزی است."
            )
        elif "rf-chest-pain-radiating" in fired_ids:
            advice_en = (
                f"Call emergency services now ({EMERGENCY_NUMBERS}) or go to the "
                "nearest emergency department. Do not drive yourself. Chew 300 mg "
                "aspirin only if advised by a dispatcher and you have no allergy or "
                "active bleeding."
            )
            advice_fa = (
                f"همین حالا با اورژانس تماس بگیرید ({EMERGENCY_NUMBERS}) یا به نزدیک‌ترین "
                "اورژانس بروید. خودتان رانندگی نکنید. جویدن ۳۰۰ میلی‌گرم آسپرین فقط در صورت "
                "توصیه اپراتور و نبود حساسیت یا خونریزی فعال."
            )
        else:
            advice_en = (
                f"Call emergency services now ({EMERGENCY_NUMBERS}) or go to the "
                "nearest emergency department. Do not drive yourself."
            )
            advice_fa = (
                f"همین حالا با اورژانس تماس بگیرید ({EMERGENCY_NUMBERS}) یا به نزدیک‌ترین "
                "اورژانس بروید. خودتان رانندگی نکنید."
            )
    elif "urgent" in severities:
        level, level_fa = "urgent", "فوری"
        advice_en = "Seek same-day clinical assessment (urgent care, cardiology clinic or emergency department if symptoms worsen)."
        advice_fa = (
            "ارزیابی بالینی همان روز (مرکز مراقبت فوری، کلینیک قلب یا اورژانس در صورت بدتر شدن علائم)."
        )
    elif present & {"chest_pain", "syncope", "palpitations", "dyspnoea"}:
        level, level_fa = "prompt", "به‌موقع"
        advice_en = "No emergency red flags were captured, but these symptoms still warrant a prompt medical evaluation. A normal triage result does not exclude serious disease."
        advice_fa = "هیچ علامت هشدار اورژانسی ثبت نشد، اما این علائم همچنان نیازمند ارزیابی پزشکی به‌موقع هستند. نتیجه طبیعی تریاژ بیماری جدی را رد نمی‌کند."
    else:
        level, level_fa = "routine", "روتین"
        advice_en = "Book a routine appointment with a clinician to discuss these symptoms."
        advice_fa = "برای بررسی این علائم یک نوبت روتین با پزشک رزرو کنید."

    # Differential candidates
    candidate_slugs: dict[str, int] = {}
    for symptom in present:
        for slug in SYMPTOM_DISEASE_MAP.get(symptom, []):
            candidate_slugs[slug] = candidate_slugs.get(slug, 0) + 1
    ranked = sorted(candidate_slugs.items(), key=lambda kv: kv[1], reverse=True)

    return {
        "level": level,
        "level_fa": level_fa,
        "symptom_score": len(present),
        "fired_rules": fired,
        "advice_en": advice_en,
        "advice_fa": advice_fa,
        "differential_candidates": [{"slug": s, "matched_symptoms": n} for s, n in ranked[:6]],
        "limitations_en": "Rule-based triage only; it cannot see the whole clinical picture. Absence of red flags is not reassurance.",
        "limitations_fa": "تریاژ قاعده‌محور؛ نمی‌تواند تصویر بالینی کامل را ببیند. نبود علامت هشدار به‌معنای اطمینان نیست.",
        "requires_clinician": True,
        "engine": "rules",
    }
