"""The universal medical specialty registry.

This is data, not code paths. Adding a specialty must mean adding a record here
and a knowledge file — not editing a router, a page, or a prompt selector. The
test suite enforces that by checking this registry against the tool and corpus
tables rather than against a hard-coded list.

Three design decisions worth stating, because each was a temptation to do the
opposite:

1. **A specialty is not a model.** The prompt asked for ~55 "agents". Building 55
   fine-tunes would be dishonest — none of us can validate 55 models — and would
   produce 55 systems that each fail in their own way. A specialty here is a
   bundle of four things that *are* real: the conditions it owns, the vocabulary
   that routes text to it, the validated tools it may invoke, and the evidence it
   retrieves. The model underneath is shared and routed separately.

2. **Cardiology is not removed, it is demoted to first among equals.** Its
   existing engines stay exactly as they are; the registry simply no longer
   assumes the whole corpus is cardiac.

3. **Every specialty declares what it is *not*.** The `not_for` field exists
   because the most dangerous routing error is a confident answer from the wrong
   specialty — an endocrine answer to a surgical abdomen. Those strings feed the
   planner's disambiguation and are shown to the physician.

Maturity is explicit. Marking a specialty `deep` asserts that this deployment has
validated tools and a curated corpus for it; `framework` asserts the opposite —
that routing and vocabulary exist but the evidence base is thin. Claiming uniform
depth across 55 specialties would be the single easiest lie to tell here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# --------------------------------------------------------------------- the type

#: How much this deployment actually has behind a specialty.
#: - deep:       curated corpus, validated tools, tested end to end
#: - supported:  curated corpus and at least one tool, thinner than deep
#: - framework:  routing and vocabulary only; answers generalise from core medicine
MATURITY_LEVELS = ("deep", "supported", "framework")


@dataclass(frozen=True)
class Specialty:
    """One medical specialty, described as a bundle of capabilities."""

    id: str
    name_en: str
    name_fa: str
    group: str
    #: Conditions this specialty owns. Used by the differential builder and to
    #: sharpen retrieval — a cardiology question should not pull oncology
    #: passages even when the words overlap.
    conditions: tuple[str, ...] = ()
    #: Routing vocabulary. Persian terms are included because half this product's
    #: users type in Persian, and English-only keywords would route them to
    #: nothing.
    keywords: tuple[str, ...] = ()
    keywords_fa: tuple[str, ...] = ()
    #: Calculator / score ids this specialty may invoke, from engines.calculators.
    #: Only ids that actually exist are allowed; a test checks every one.
    tools: tuple[str, ...] = ()
    #: What this specialty must NOT be used for. Feeds disambiguation and the UI.
    not_for: tuple[str, ...] = ()
    maturity: str = "framework"
    #: Which agent the planner activates. Several specialties may share one
    #: reasoning agent when their workflows are identical.
    agent: str = "general-medicine"
    note_en: str = ""
    note_fa: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name_en": self.name_en,
            "name_fa": self.name_fa,
            "group": self.group,
            "conditions": list(self.conditions),
            "tools": list(self.tools),
            "not_for": list(self.not_for),
            "maturity": self.maturity,
            "agent": self.agent,
            "note_en": self.note_en,
            "note_fa": self.note_fa,
        }


# ------------------------------------------------------------------ the registry
#
# Ordered by group, and within a group by how commonly a physician reaches for it.
# Cardiology keeps its tools and its curated corpus; everything else is new, and
# its maturity labels are the honest part of this file.

_SPECIALTIES: list[Specialty] = [
    # ------------------------------------------------ primary and general care
    Specialty(
        id="general-medicine",
        name_en="General medicine",
        name_fa="پزشکی عمومی",
        group="primary",
        conditions=("fever", "fatigue", "unexplained weight loss", "polyuria", "hypertension"),
        keywords=("fever", "fatigue", "weight loss", "polyuria", "general", "checkup",
                  "screening", "primary care", "symptom"),
        keywords_fa=("تب", "خستگی", "کاهش وزن", "تشنگی", "پرادراری", "معاینه", "غربالگری"),
        tools=("bmi", "egfr", "ascvd"),
        not_for=("acute surgical abdomen", "ST-elevation myocardial infarction"),
        maturity="supported",
        agent="general-medicine",
        note_en="The default routing target: a question that names no organ system lands here.",
        note_fa="مقصد پیش‌فرض مسیریابی: پرسشی که دستگاه مشخصی را نام نمی‌برد، اینجا می‌نشیند.",
    ),
    Specialty(
        id="internal-medicine",
        name_en="Internal medicine",
        name_fa="پزشکی داخلی",
        group="primary",
        conditions=("multimorbidity", "diabetes", "chronic kidney disease", "cirrhosis"),
        keywords=("internal medicine", "multimorbidity", "comorbidity", "polypharmacy"),
        keywords_fa=("داخلی", "چندبیماری", "چنددارویی"),
        tools=("egfr", "bmi", "ascvd"),
        maturity="supported",
        agent="internal-medicine",
    ),
    Specialty(
        id="family-medicine",
        name_en="Family medicine",
        name_fa="پزشکی خانواده",
        group="primary",
        conditions=("continuity of care", "preventive care", "immunisation"),
        keywords=("family medicine", "preventive", "vaccination", "immunisation",
                  "continuity", "annual review"),
        keywords_fa=("پزشکی خانواده", "پیشگیری", "واکسیناسیون", "مراقبت مستمر"),
        tools=("bmi", "egfr", "ascvd"),
        maturity="framework",
        agent="general-medicine",
    ),
    Specialty(
        id="geriatrics",
        name_en="Geriatric medicine",
        name_fa="پزشکی سالمندان",
        group="primary",
        conditions=("falls", "delirium", "frailty", "dementia"),
        keywords=("elderly", "geriatric", "frailty", "falls", "delirium", "dementia",
                  "nursing home"),
        keywords_fa=("سالمند", "سالمندان", "زمین‌خوردگی", "دلیریوم", "دمانس", "سستی"),
        tools=("egfr", "bmi"),
        not_for=("paediatric dosing",),
        maturity="framework",
        agent="internal-medicine",
        note_en="Renal dosing and drug burden matter more here than in any other group.",
        note_fa="دوز کلیوی و بار دارویی اینجا بیش از هر گروه دیگری اهمیت دارد.",
    ),
    # --------------------------------------------------------- cardiovascular
    Specialty(
        id="cardiology",
        name_en="Cardiology",
        name_fa="قلب و عروق",
        group="cardiovascular",
        conditions=("acute coronary syndrome", "heart failure", "atrial fibrillation",
                    "hypertension", "valvular disease", "pericarditis"),
        keywords=("chest pain", "angina", "myocardial infarction", "heart failure",
                  "atrial fibrillation", "af", "stemi", "nstemi", "ecg", "echo",
                  "cardiomyopathy", "arrhythmia", "palpitations", "valve", "aortic stenosis",
                  "mitral", "pericarditis", "hypertension", "troponin", "bnp", "ejection fraction"),
        keywords_fa=("درد قفسه سینه", "آنژین", "سکته قلبی", "نارسایی قلب", "فیبریلاسیون دهلیزی",
                     "قلب", "دریچه", "تاکی‌کاردی", "اکوکاردیوگرافی", "فشار خون",
                     "پریکاردیت", "کاردیومیوپاتی"),
        tools=("cha2ds2-vasc", "cha2ds2-va", "has-bled", "heart", "h2fpef",
               "wells-pe", "grace", "timi-nstemi", "ascvd", "egfr", "bmi"),
        not_for=("primary neurological deficit", "acute abdomen"),
        maturity="deep",
        agent="cardiology",
        note_en="The original scope of this project. Curated corpus, validated scores, "
        "3D atlas, ECG engine, and pathology overlays are all live here.",
        note_fa="دامنهٔ اصلی این پروژه. پیکرهٔ مدون، امتیازهای اعتبارسنجی‌شده، اطلس سه‌بعدی، "
        "موتور نوار قلب و لایه‌های پاتولوژی همه اینجا فعال‌اند.",
    ),
    Specialty(
        id="electrophysiology",
        name_en="Cardiac electrophysiology",
        name_fa="الکتروفیزیولوژی قلب",
        group="cardiovascular",
        conditions=("supraventricular tachycardia", "ventricular tachycardia",
                    "heart block", "syncope"),
        keywords=("svt", "ventricular tachycardia", "vt", "wpw", "heart block",
                  "syncope", "pacemaker", "icd", "ablation", "qtc", "long qt"),
        keywords_fa=("تاکی‌کاردی بطنی", "بلوک قلبی", "سنکوپ", "پیسمیکر", "ابلیشن", "کیوتی"),
        tools=("cha2ds2-vasc", "has-bled"),
        maturity="supported",
        agent="cardiology",
    ),
    Specialty(
        id="heart-failure",
        name_en="Heart failure",
        name_fa="نارسایی قلب",
        group="cardiovascular",
        conditions=("HFrEF", "HFpEF", "cardiogenic shock"),
        keywords=("hfref", "hfpef", "heart failure", "ejection fraction", "nyha",
                  "cardiogenic shock", "diuretic", "sacubitril", "ivabradine"),
        keywords_fa=("نارسایی قلب", "کسر جهشی", "شوک کاردیوژنیک", "ادم ریوی"),
        tools=("h2fpef", "egfr", "bmi"),
        maturity="deep",
        agent="cardiology",
    ),
    Specialty(
        id="interventional-cardiology",
        name_en="Interventional cardiology",
        name_fa="قلب و عروق مداخله‌ای",
        group="cardiovascular",
        conditions=("STEMI", "chronic coronary syndrome", "in-stent thrombosis"),
        keywords=("pci", "stent", "cath", "angiography", "revascularisation", "dapt",
                  "door to balloon"),
        keywords_fa=("استنت", "آنژیوگرافی", "کتتر", "بازگشایی عروق"),
        tools=("grace", "timi-nstemi", "ascvd"),
        maturity="supported",
        agent="cardiology",
    ),
    Specialty(
        id="cardiovascular-surgery",
        name_en="Cardiovascular surgery",
        name_fa="جراحی قلب و عروق",
        group="cardiovascular",
        conditions=("coronary artery bypass", "valve replacement", "aortic dissection"),
        keywords=("cabg", "bypass", "valve replacement", "tavr", "tavi", "aortic dissection",
                  "aneurysm repair", "cardioplegia"),
        keywords_fa=("بایپس", "جراحی دریچه", "دایسکشن آئورت", "آنوریسم"),
        tools=("grace", "ascvd", "egfr"),
        not_for=("non-operative medical optimisation alone",),
        maturity="supported",
        agent="general-surgery",
    ),
    # ------------------------------------------------- neurology and psychiatry
    Specialty(
        id="neurology",
        name_en="Neurology",
        name_fa="مغز و اعصاب",
        group="neuro",
        conditions=("stroke", "epilepsy", "multiple sclerosis", "Parkinson disease",
                    "migraine", "meningitis"),
        keywords=("stroke", "seizure", "epilepsy", "headache", "migraine", "weakness",
                  "numbness", "aphasia", "multiple sclerosis", "parkinson", "tremor",
                  "meningitis", "thunderclap", "dizziness", "vertigo"),
        keywords_fa=("سکته مغزی", "تشنج", "صرع", "سردرد", "میگرن", "ضعف", "بی‌حسی",
                     "لرزش", "پارکینسون", "ام‌اس", "مننژیت", "سرگیجه"),
        tools=("egfr", "bmi"),
        not_for=("cardiac arrhythmia", "acute coronary syndrome"),
        maturity="framework",
        agent="neurology",
        note_en="Routing and vocabulary only: there is no curated neurology corpus "
        "behind this yet, so answers lean on general medicine and say so.",
        note_fa="فقط مسیریابی و واژگان: هنوز پیکرهٔ مدون نورولوژی پشت این نیست، پس پاسخ‌ها "
        "بر پزشکی عمومی تکیه می‌کنند و همین را می‌گویند.",
    ),
    Specialty(
        id="neurosurgery",
        name_en="Neurosurgery",
        name_fa="جراحی مغز و اعصاب",
        group="neuro",
        conditions=("subarachnoid haemorrhage", "raised intracranial pressure",
                    "spinal cord compression"),
        keywords=("subarachnoid", "hydrocephalus", "intracranial pressure", "craniotomy",
                  "cord compression", "shunt"),
        keywords_fa=("خونریزی زیر عنکبوتیه", "هیدروسفالی", "فشار داخل جمجمه"),
        tools=(),
        not_for=("medical management of epilepsy",),
        maturity="framework",
        agent="general-surgery",
    ),
    Specialty(
        id="psychiatry",
        name_en="Psychiatry",
        name_fa="روان‌پزشکی",
        group="neuro",
        conditions=("depression", "bipolar disorder", "psychosis", "anxiety",
                    "substance use disorder"),
        keywords=("depression", "suicidal", "bipolar", "psychosis", "schizophrenia",
                  "anxiety", "panic", "ssri", "antipsychotic", "lithium", "delirium",
                  "self harm",
                  # The presentations that arrive disguised as physical illness.
                  # "panic attacks and palpitations, TSH normal" is the classic
                  # panic-disorder workup and routed to cardiology on the
                  # palpitations alone.
                  "panic attack", "panic attacks", "panic disorder", "somatoform",
                  "generalised anxiety", "generalized anxiety", "ptsd", "ocd",
                  "حمله وحشت", "اختلال اضطراب"),
        keywords_fa=("افسردگی", "خودکشی", "دوقطبی", "روان‌پریشی", "اضطراب", "پانیک",
                     "اس‌اس‌آر‌آی", "لیتیوم"),
        tools=("egfr",),
        not_for=("delirium of medical cause without medical workup",),
        maturity="framework",
        agent="psychiatry",
        note_en="Suicidal ideation is a red flag handled by the safety engine, not by "
        "the model's judgement.",
        note_fa="فکر خودکشی یک علامت خطر است که موتور ایمنی مدیریت می‌کند، نه قضاوت مدل.",
    ),
    Specialty(
        id="psychology",
        name_en="Clinical psychology",
        name_fa="روان‌شناسی بالینی",
        group="neuro",
        conditions=("adjustment disorder", "grief", "insomnia"),
        keywords=("cbt", "psychotherapy", "grief", "insomnia", "coping", "stress"),
        keywords_fa=("درمان شناختی-رفتاری", "روان‌درمانی", "سوگ", "بی‌خوابی", "استرس"),
        tools=(),
        not_for=("psychopharmacology dosing",),
        maturity="framework",
        agent="psychiatry",
    ),
    # ---------------------------------------------------- oncology, haematology
    Specialty(
        id="medical-oncology",
        name_en="Medical oncology",
        name_fa="انکولوژی پزشکی",
        group="oncology",
        conditions=("breast cancer", "lung cancer", "colorectal cancer", "lymphoma"),
        keywords=("cancer", "carcinoma", "chemotherapy", "tumour", "tumor", "metastasis",
                  "staging", "tnm", "immunotherapy", "checkpoint", "pembrolizumab",
                  "ecog", "performance status",
                  # Presentations that are malignancy until excluded. "Neck mass
                  # with weight loss" is the classic head-and-neck cancer
                  # presentation and routed to general medicine without these.
                  "weight loss", "unintentional weight loss", "neck mass",
                  "lymphadenopathy", "night sweats", "haematuria", "hematuria",
                  "breast lump", "rectal bleeding", "postmenopausal bleeding",
                  "کاهش وزن", "توده گردن", "تعریق شبانه"),
        keywords_fa=("سرطان", "شیمی‌درمانی", "تومور", "متاستاز", "مرحله‌بندی", "ایمونوتراپی"),
        tools=("egfr", "bmi"),
        not_for=("diagnosis from imaging alone",),
        maturity="framework",
        agent="oncology",
        note_en="Staging questions are answered from documents; this system does not "
        "diagnose cancer from an image.",
        note_fa="پرسش‌های مرحله‌بندی از روی مدارک پاسخ داده می‌شوند؛ این سامانه سرطان را از "
        "روی تصویر تشخیص نمی‌دهد.",
    ),
    Specialty(
        id="radiation-oncology",
        name_en="Radiation oncology",
        name_fa="رادیوتراپی",
        group="oncology",
        conditions=("palliative radiotherapy", "radiation pneumonitis"),
        keywords=("radiotherapy", "radiation", "gy", "fractionation", "sbrt", "imrt",
                  "brachytherapy"),
        keywords_fa=("پرتودرمانی", "رادیوتراپی", "کسر‌بندی", "براکی‌تراپی"),
        tools=(),
        maturity="framework",
        agent="oncology",
    ),
    Specialty(
        id="surgical-oncology",
        name_en="Surgical oncology",
        name_fa="انکولوژی جراحی",
        group="oncology",
        conditions=("resection margins", "sentinel node biopsy"),
        keywords=("resection", "margins", "sentinel node", "whipple", "mastectomy",
                  "neoadjuvant"),
        keywords_fa=("برداشت تومور", "حاشیهٔ جراحی", "گره نگهبان", "ماستکتومی"),
        tools=(),
        maturity="framework",
        agent="general-surgery",
    ),
    Specialty(
        id="hematology",
        name_en="Haematology",
        name_fa="خون‌شناسی",
        group="oncology",
        conditions=("anaemia", "thrombocytopenia", "leukaemia", "venous thromboembolism",
                    "haemophilia"),
        keywords=("anaemia", "anemia", "haemoglobin", "hemoglobin", "platelet",
                  "thrombocytopenia", "neutropenia", "leukaemia", "leukemia", "lymphoma",
                  "dvt", "pulmonary embolism", "warfarin", "heparin", "inr", "apTT",
                  "transfusion", "ferritin", "b12", "folate"),
        keywords_fa=("کم‌خونی", "هموگلوبین", "پلاکت", "لوسمی", "لنفوم", "لخته", "وارفارین",
                     "هپارین", "آی‌ان‌آر", "ترانسفوزیون", "فریتین"),
        tools=("wells-pe", "egfr"),
        maturity="supported",
        agent="hematology",
    ),
    # ------------------------------------------------ respiratory, critical care
    Specialty(
        id="pulmonology",
        name_en="Pulmonology",
        name_fa="ریه",
        group="respiratory",
        conditions=("asthma", "COPD", "pneumonia", "pulmonary embolism", "ILD"),
        keywords=("dyspnoea", "dyspnea", "breathless", "asthma", "copd", "wheeze",
                  "pneumonia", "sputum", "haemoptysis", "hemoptysis", "spirometry",
                  "fev1", "oxygen", "hypoxia", "ards", "pleural effusion", "consolidation"),
        keywords_fa=("تنگی نفس", "آسم", "بیماری مزمن انسدادی ریه", "سرفه", "خلط", "پنومونی",
                     "اسپیرومتری", "اکسیژن", "هیپوکسی", "افیوژن پلور"),
        tools=("wells-pe", "bmi"),
        not_for=("cardiac pulmonary oedema diagnosed as pneumonia",),
        maturity="framework",
        agent="pulmonology",
    ),
    Specialty(
        id="critical-care",
        name_en="Critical care",
        name_fa="مراقبت ویژه",
        group="respiratory",
        conditions=("septic shock", "respiratory failure", "multi-organ failure"),
        keywords=("icu", "sepsis", "septic shock", "vasopressor", "ventilator", "ards",
                  "lactate", "sofa", "qsofa", "apache"),
        keywords_fa=("مراقبت ویژه", "سپسیس", "شوک سپتیک", "ونتیلاتور", "لاکتات"),
        tools=("egfr", "bmi"),
        not_for=("outpatient management",),
        maturity="supported",
        agent="critical-care",
    ),
    Specialty(
        id="emergency-medicine",
        name_en="Emergency medicine",
        name_fa="طب اورژانس",
        group="respiratory",
        conditions=("chest pain", "polytrauma", "overdose", "sepsis"),
        keywords=("emergency", "resuscitation", "trauma", "overdose", "poisoning",
                  "anaphylaxis", "shock", "unresponsive", "triage", "acute"),
        keywords_fa=("اورژانس", "احیا", "تروما", "مسمومیت", "شوک", "آنافیلاکسی",
                     "بیهوش", "سه‌تایی"),
        tools=("heart", "wells-pe", "grace", "egfr", "bmi"),
        maturity="supported",
        agent="emergency-medicine",
    ),
    Specialty(
        id="anesthesiology",
        name_en="Anaesthesiology",
        name_fa="بیهوشی",
        group="respiratory",
        conditions=("airway management", "malignant hyperthermia", "post-op pain"),
        keywords=("anaesthesia", "anesthesia", "intubation", "airway", "spinal",
                  "epidural", "propofol", "succinylcholine", "malignant hyperthermia",
                  "preoperative"),
        keywords_fa=("بیهوشی", "لوله‌گذاری", "راه هوایی", "اسپاینال", "اپیدورال"),
        tools=("bmi", "egfr"),
        not_for=("chronic pain management",),
        maturity="framework",
        agent="critical-care",
    ),
    # --------------------------------------------------- gastrointestinal, metabolic
    Specialty(
        id="gastroenterology",
        name_en="Gastroenterology",
        name_fa="گوارش",
        group="gastro",
        conditions=("inflammatory bowel disease", "GI bleeding", "coeliac disease",
                    "pancreatitis"),
        keywords=("abdominal pain", "diarrhoea", "diarrhea", "vomiting", "rectal bleeding",
                  "melena", "ibd", "crohn", "colitis", "endoscopy", "colonoscopy",
                  "pancreatitis", "amylase", "lipase", "coeliac", "reflux", "dyspepsia"),
        keywords_fa=("درد شکم", "اسهال", "استفراغ", "خون در مدفوع", "کولیت", "کرون",
                     "اندوسکوپی", "کولونوسکوپی", "پانکراتیت", "رفلاکس", "سوءهاضمه"),
        tools=("bmi", "egfr"),
        not_for=("gynaecological pelvic pain", "cardiac chest pain"),
        maturity="framework",
        agent="gastroenterology",
    ),
    Specialty(
        id="hepatology",
        name_en="Hepatology",
        name_fa="کبد",
        group="gastro",
        conditions=("cirrhosis", "hepatitis B", "hepatitis C", "autoimmune hepatitis"),
        keywords=("liver", "cirrhosis", "ascites", "jaundice", "hepatitis", "alt", "ast",
                  "bilirubin", "child-pugh", "meld", "varices", "encephalopathy", "hcc"),
        keywords_fa=("کبد", "سیروز", "آسیت", "یرقان", "هپاتیت", "بیلی‌روبین", "وارس"),
        tools=("bmi", "egfr"),
        maturity="supported",
        agent="hepatology",
    ),
    Specialty(
        id="endocrinology",
        name_en="Endocrinology",
        name_fa="غدد",
        group="gastro",
        conditions=("thyroid disease", "adrenal insufficiency", "hypercalcaemia",
                    "hypothyroidism"),
        keywords=("thyroid", "tsh", "t4", "cushing", "addison", "adrenal", "cortisol",
                  "hypercalcaemia", "hypercalcemia", "calcium", "prolactin", "acromegaly",
                  "osteoporosis"),
        keywords_fa=("تیروئید", "کورتیزول", "آدرنال", "کلسیم", "پرولاکتین", "پوکی استخوان"),
        tools=("bmi", "egfr"),
        maturity="supported",
        agent="endocrinology",
    ),
    Specialty(
        id="diabetology",
        name_en="Diabetology",
        name_fa="دیابت",
        group="gastro",
        conditions=("type 1 diabetes", "type 2 diabetes", "diabetic ketoacidosis"),
        keywords=("diabetes", "hba1c", "insulin", "metformin", "glucose", "ketoacidosis",
                  "dka", "hypoglycaemia", "hypoglycemia", "gliclazide", "sglt2"),
        keywords_fa=("دیابت", "قند خون", "انسولین", "متفورمین", "کتواسیدوز", "هیپوگلیسمی"),
        tools=("bmi", "egfr", "ascvd"),
        maturity="supported",
        agent="endocrinology",
    ),
    # -------------------------------------------------------------- renal, urinary
    Specialty(
        id="nephrology",
        name_en="Nephrology",
        name_fa="کلیه",
        group="renal",
        conditions=("acute kidney injury", "chronic kidney disease", "nephrotic syndrome",
                    "hyperkalaemia"),
        keywords=("kidney", "renal", "creatinine", "egfr", "proteinuria", "nephrotic",
                  "hyperkalaemia", "hyperkalemia", "potassium", "dialysis", "haematuria",
                  "hematuria", "acidosis", "urine output", "ckd", "aki"),
        keywords_fa=("کلیه", "کراتینین", "پروتئینوری", "پتاسیم", "دیالیز", "خون در ادرار",
                     "اسیدوز", "نارسایی کلیه"),
        tools=("egfr", "bmi"),
        not_for=("lower urinary tract obstruction in a stable patient",),
        maturity="supported",
        agent="nephrology",
    ),
    Specialty(
        id="urology",
        name_en="Urology",
        name_fa="اورولوژی",
        group="renal",
        conditions=("renal colic", "benign prostatic hyperplasia", "urinary tract infection",
                    "testicular torsion"),
        keywords=("urology", "prostate", "psa", "renal colic", "kidney stone", "calculus",
                  "haematuria", "hematuria", "catheter", "torsion", "hydrocele", "bph",
                  "urinary retention"),
        keywords_fa=("پروستات", "سنگ کلیه", "کولیک کلیوی", "ادراری", "احتباس ادرار"),
        tools=("egfr", "bmi"),
        not_for=("medical renal failure",),
        maturity="framework",
        agent="general-surgery",
    ),
    # ------------------------------------------------ musculoskeletal, autoimmune
    Specialty(
        id="rheumatology",
        name_en="Rheumatology",
        name_fa="روماتولوژی",
        group="msk",
        conditions=("rheumatoid arthritis", "lupus", "gout", "vasculitis", "spondyloarthritis"),
        keywords=("arthritis", "joint pain", "joint swelling", "swelling", "lupus", "sle", "ana", "rf",
                  "anti-ccp", "gout", "urate", "vasculitis", "temporal arteritis",
                  "polymyalgia", "sjogren", "biologic", "hydroxychloroquine"),
        keywords_fa=("آرتریت", "مفصل", "لوپوس", "نقرس", "واسکولیت", "روماتیسم"),
        tools=("egfr", "bmi"),
        not_for=("septic arthritis", "mechanical back pain"),
        maturity="framework",
        agent="rheumatology",
    ),
    Specialty(
        id="orthopedics",
        name_en="Orthopaedic surgery",
        name_fa="ارتوپدی",
        group="msk",
        conditions=("fracture", "hip fracture", "joint replacement", "compartment syndrome"),
        keywords=("fracture", "bone", "hip", "knee", "spine", "dislocation", "compartment",
                  "arthroplasty", "osteomyelitis", "back pain", "sciatica"),
        keywords_fa=("شکستگی", "استخوان", "لگن", "زانو", "ستون فقرات", "دررفتگی", "کمر درد"),
        tools=("bmi", "egfr"),
        maturity="framework",
        agent="general-surgery",
    ),
    Specialty(
        id="rehabilitation",
        name_en="Physical medicine and rehabilitation",
        name_fa="توان‌بخشی",
        group="msk",
        conditions=("post-stroke rehabilitation", "spinal cord injury", "amputee care"),
        keywords=("rehabilitation", "physiotherapy", "mobility", "wheelchair", "prosthesis",
                  "spasticity", "functional recovery"),
        keywords_fa=("توان‌بخشی", "فیزیوتراپی", "حرکت", "ویلچر", "پروتز", "اسپاستیسیتی"),
        tools=(),
        maturity="framework",
        agent="general-medicine",
    ),
    # -------------------------------------------------------- infection, immunity
    Specialty(
        id="infectious-disease",
        name_en="Infectious disease",
        name_fa="عفونی",
        group="infection",
        conditions=("sepsis", "endocarditis", "tuberculosis", "HIV", "meningitis"),
        keywords=("infection", "sepsis", "antibiotic", "antimicrobial", "fever", "tuberculosis",
                  "tb", "hiv", "endocarditis", "mrsa", "covid", "vaccine", "culture",
                  "sensitivity", "procalcitonin", "typhoid", "malaria"),
        keywords_fa=("عفونت", "سپسیس", "آنتی‌بیوتیک", "تب", "سل", "ایدز", "اندوکاردیت",
                     "کشت", "حساسیت دارویی"),
        tools=("egfr", "bmi"),
        maturity="supported",
        agent="infectious-disease",
    ),
    Specialty(
        id="immunology",
        name_en="Clinical immunology",
        name_fa="ایمونولوژی بالینی",
        group="infection",
        conditions=("immunodeficiency", "autoimmune cytopenia"),
        keywords=("immunodeficiency", "igg", "complement", "autoimmune", "neutropenia"),
        keywords_fa=("نقص ایمنی", "ایمونوگلوبولین", "خون‌سازی خودایمن"),
        tools=("egfr",),
        maturity="framework",
        agent="infectious-disease",
    ),
    Specialty(
        id="allergy",
        name_en="Allergy",
        name_fa="آلرژی",
        group="infection",
        conditions=("anaphylaxis", "food allergy", "drug allergy", "asthma"),
        keywords=("allergy", "allergic", "anaphylaxis", "epipen", "adrenaline",
                  "urticaria", "angioedema", "food allergy", "hay fever"),
        keywords_fa=("آلرژی", "حساسیت", "آنافیلاکسی", "کهیر", "آدرنالین", "ادم"),
        tools=(),
        not_for=("asthma exacerbation without allergic trigger",),
        maturity="framework",
        agent="pulmonology",
    ),
    # ----------------------------------------------------------------- eye, skin
    Specialty(
        id="dermatology",
        name_en="Dermatology",
        name_fa="پوست",
        group="other",
        conditions=("psoriasis", "eczema", "melanoma", "cellulitis", "drug eruption"),
        keywords=("rash", "skin", "itching", "lesion", "mole", "melanoma", "psoriasis",
                  "eczema", "cellulitis", "urticaria", "dermoscopy", "bullous"),
        keywords_fa=("جوش", "پوست", "خارش", "ضایعه", "خال", "ملانوم", "پسوریازیس", "اگزما"),
        tools=(),
        not_for=("diagnosing a skin lesion from a photograph alone",),
        maturity="framework",
        agent="dermatology",
    ),
    Specialty(
        id="ophthalmology",
        name_en="Ophthalmology",
        name_fa="چشم",
        group="other",
        conditions=("glaucoma", "macular degeneration", "diabetic retinopathy",
                    "retinal detachment"),
        keywords=("eye", "vision", "visual loss", "glaucoma", "retina", "fundus",
                  "macular", "cataract", "red eye", "papilloedema", "intraocular"),
        keywords_fa=("چشم", "بینایی", "گلوکوم", "شبکیه", "ماکولا", "آب‌مروارید", "قرمزی چشم"),
        tools=(),
        maturity="framework",
        agent="ophthalmology",
    ),
    Specialty(
        id="ent",
        name_en="Ear, nose and throat",
        name_fa="گوش، حلق و بینی",
        group="other",
        conditions=("vertigo", "hearing loss", "epistaxis", "airway obstruction"),
        keywords=("ear pain", "earache", "hearing loss", "hearing", "tinnitus", "epistaxis", "nosebleed", "sinusitis",
                  "tonsillitis", "dysphagia", "hoarseness", "vertigo", "bppv"),
        keywords_fa=("گوش", "شنوایی", "وزوز", "خونریزی بینی", "سینوزیت", "لوزه", "گلودرد"),
        tools=(),
        maturity="framework",
        agent="ent",
    ),
    # -------------------------------------------------------------- women, children
    Specialty(
        id="pediatrics",
        name_en="Paediatrics",
        name_fa="اطفال",
        group="other",
        conditions=("bronchiolitis", "febrile infant", "growth failure", "Kawasaki disease"),
        keywords=("child", "infant", "neonate", "paediatric", "pediatric", "fever in child",
                  "bronchiolitis", "kawasaki", "vaccination schedule", "growth chart"),
        keywords_fa=("کودک", "شیرخوار", "نوزاد", "اطفال", "تب کودک", "برونشیولیت", "رشد"),
        tools=("bmi",),
        not_for=("adult dosing",),
        maturity="framework",
        agent="pediatrics",
        note_en="Weight-based dosing is a hard boundary: this system will not scale an "
        "adult dose for a child, and says so.",
        note_fa="دوز بر پایهٔ وزن یک مرز سخت است: این سامانه دوز بزرگسال را برای کودک "
        "مقیاس نمی‌کند و همین را می‌گوید.",
    ),
    Specialty(
        id="neonatology",
        name_en="Neonatology",
        name_fa="نوزادان",
        group="other",
        conditions=("neonatal jaundice", "respiratory distress syndrome",
                    "neonatal sepsis", "hypoglycaemia"),
        keywords=("neonatal", "preterm", "apgar", "bilirubin exchange", "nicu",
                  "respiratory distress syndrome", "surfactant", "phototherapy"),
        keywords_fa=("نوزاد", "نارس", "آپگار", "زردی نوزاد", "فوتوتراپی", "سورفکتانت"),
        tools=("bmi",),
        not_for=("adult critical care",),
        maturity="framework",
        agent="pediatrics",
    ),
    Specialty(
        id="obstetrics",
        name_en="Obstetrics",
        name_fa="مامایی",
        group="other",
        conditions=("pre-eclampsia", "postpartum haemorrhage", "ectopic pregnancy",
                    "gestational diabetes"),
        keywords=("pregnancy", "pregnant", "antenatal", "postpartum", "preeclampsia",
                  "pre-eclampsia", "eclampsia", "labour", "labor", "ectopic", "miscarriage",
                  "gestational", "fetal", "foetal", "trimester"),
        keywords_fa=("بارداری", "حامله", "زایمان", "پره‌اکلامپسی", "اکلامپسی", "سقط",
                     "جفت", "جنین", "سه‌ماهه"),
        tools=("bmi", "egfr"),
        not_for=("non-pregnant gynaecological oncology",),
        maturity="framework",
        agent="obstetrics",
        note_en="Pregnancy changes almost every drug decision, so the safety engine "
        "raises a pregnancy flag on every medication question where it is detected.",
        note_fa="بارداری تقریباً هر تصمیم دارویی را تغییر می‌دهد؛ موتور ایمنی روی هر پرسش "
        "دارویی که بارداری در آن تشخیص داده شود پرچم می‌زند.",
    ),
    Specialty(
        id="gynecology",
        name_en="Gynaecology",
        name_fa="زنان",
        group="other",
        conditions=("abnormal uterine bleeding", "endometriosis", "PCOS", "cervical screening"),
        keywords=("menstrual", "menorrhagia", "amenorrhoea", "amenorrhea", "pcos",
                  "endometriosis", "ovarian", "cervical screening", "pap smear", "hpv",
                  "menopause", "fibroid"),
        keywords_fa=("قاعدگی", "خونریزی رحمی", "پی‌سی‌اواس", "اندومتریوز", "تخمدان",
                     "پاپ‌اسمیر", "یائسگی", "فیبروم"),
        tools=("bmi",),
        maturity="framework",
        agent="obstetrics",
    ),
    Specialty(
        id="reproductive-medicine",
        name_en="Reproductive medicine",
        name_fa="پزشکی باروری",
        group="other",
        conditions=("infertility", "ovulation induction", "IVF"),
        keywords=("infertility", "ivf", "ovulation", "semen analysis", "amh", "fertility"),
        keywords_fa=("ناباروری", "آی‌وی‌اف", "تخمک‌گذاری", "آنالیز منی", "باروری"),
        tools=("bmi",),
        maturity="framework",
        agent="obstetrics",
    ),
    # ------------------------------------------------------- diagnostics, support
    Specialty(
        id="radiology",
        name_en="Radiology",
        name_fa="رادیولوژی",
        group="diagnostics",
        conditions=("pulmonary embolism on CT", "fracture on plain film", "mass on imaging"),
        keywords=("x-ray", "xray", "ct", "mri", "ultrasound", "radiograph", "imaging",
                  "opacity", "consolidation", "effusion", "mass", "lesion", "density",
                  "dicom", "contrast", "nodule"),
        keywords_fa=("رادیوگرافی", "سی‌تی", "ام‌آر‌آی", "سونوگرافی", "تصویربرداری",
                     "توده", "افیوژن", "ندول", "کنتراست"),
        tools=(),
        not_for=("definitive diagnosis from a single image",),
        maturity="framework",
        agent="radiology",
        note_en="This system reads radiology reports. It does not diagnose from images, "
        "and no image is sent to a model.",
        note_fa="این سامانه گزارش‌های رادیولوژی را می‌خواند. از تصویر تشخیص نمی‌دهد و هیچ "
        "تصویری به مدل فرستاده نمی‌شود.",
    ),
    Specialty(
        id="pathology",
        name_en="Pathology",
        name_fa="پاتولوژی",
        group="diagnostics",
        conditions=("histology interpretation", "tumour grading", "staging"),
        keywords=("histology", "biopsy", "immunohistochemistry", "ihc", "grade",
                  "malignancy", "cytology", "frozen section", "staging"),
        keywords_fa=("هیستولوژی", "بیوپسی", "ایمونوهیستوشیمی", "گرید", "بدخیمی", "سیتولوژی"),
        tools=(),
        not_for=("diagnosing a slide from an image",),
        maturity="framework",
        agent="radiology",
    ),
    Specialty(
        id="nuclear-medicine",
        name_en="Nuclear medicine",
        name_fa="پزشکی هسته‌ای",
        group="diagnostics",
        conditions=("V/Q scan", "PET staging", "thyroid uptake scan"),
        keywords=("pet", "spect", "v/q", "radioisotope", "iodine scan", "bone scan",
                  "suv", "fdg"),
        keywords_fa=("پت", "اسپکت", "رادیوایزوتوپ", "اسکن تیروئید", "اسکن استخوان"),
        tools=(),
        maturity="framework",
        agent="radiology",
    ),
    Specialty(
        id="clinical-pharmacology",
        name_en="Clinical pharmacology",
        name_fa="داروسازی بالینی",
        group="support",
        conditions=("adverse drug reactions", "therapeutic drug monitoring",
                    "renal dosing", "interactions"),
        keywords=("dose", "dosage", "interaction", "adverse", "side effect", "indication",
                  "contraindication", "half-life", "renal adjustment", "hepatic adjustment",
                  "therapeutic level", "monitoring", "reversal", "antidote"),
        keywords_fa=("دوز", "تداخل", "عوارض", "عوارض جانبی", "منع مصرف", "نیمه‌عمر",
                     "تنظیم کلیوی", "پادزهر", "پایش"),
        tools=("egfr", "bmi"),
        not_for=("choosing treatment for a specific patient",),
        maturity="supported",
        agent="pharmacology",
    ),
    Specialty(
        id="toxicology",
        name_en="Clinical toxicology",
        name_fa="سم‌شناسی",
        group="support",
        conditions=("paracetamol overdose", "opioid overdose", "organophosphate poisoning",
                    "alcohol withdrawal"),
        keywords=("overdose", "toxicity", "poisoning", "ingestion", "paracetamol",
                  "acetaminophen", "opioid", "naloxone", "n-acetylcysteine", "chelation",
                  "carbon monoxide", "digoxin toxicity", "lithium toxicity"),
        keywords_fa=("مسمومیت", "اوردوز", "استامینوفن", "نالوکسان", "دیگوکسین", "لیتیوم",
                     "مونوکسید کربن"),
        tools=("egfr", "bmi"),
        maturity="supported",
        agent="toxicology",
    ),
    Specialty(
        id="clinical-genetics",
        name_en="Clinical genetics",
        name_fa="ژنتیک بالینی",
        group="support",
        conditions=("inherited cardiomyopathy", "familial hypercholesterolaemia",
                    "chromosomal disorders"),
        keywords=("genetic", "gene", "mutation", "variant", "inheritance", "karyotype",
                  "chromosome", "familial", "brca", "counselling"),
        keywords_fa=("ژنتیک", "جهش", "واریانت", "وراثت", "کاریوتیپ", "کروموزوم", "خانوادگی"),
        tools=("ascvd",),
        maturity="framework",
        agent="genetics",
    ),
    Specialty(
        id="palliative-care",
        name_en="Palliative medicine",
        name_fa="مراقبت تسکینی",
        group="support",
        conditions=("pain control", "end-of-life care", "symptom burden"),
        keywords=("palliative", "end of life", "hospice", "comfort care", "opioid titration",
                  "dyspnoea relief", "advance care plan"),
        keywords_fa=("تسکینی", "پایان زندگی", "آرام‌بخشی", "کنترل درد", "مراقبت حمایتی"),
        tools=(),
        not_for=("curative intent planning",),
        maturity="framework",
        agent="palliative",
        note_en="Opioid conversion and titration support is offered for review, never as "
        "an order.",
        note_fa="کمک به تبدیل و تنظیم اوپیوئید برای بازبینی ارائه می‌شود، هرگز به‌عنوان دستور.",
    ),
    Specialty(
        id="pain-medicine",
        name_en="Pain medicine",
        name_fa="طب درد",
        group="support",
        conditions=("chronic pain", "neuropathic pain", "post-operative pain"),
        keywords=("chronic pain", "neuropathic", "gabapentin", "pregabalin", "nerve block",
                  "opioid rotation", "fibromyalgia"),
        keywords_fa=("درد مزمن", "درد عصبی", "گاباپنتین", "پرگابالین", "بلوک عصبی"),
        tools=("egfr", "bmi"),
        maturity="framework",
        agent="palliative",
    ),
    Specialty(
        id="oral-medicine",
        name_en="Dentistry and oral medicine",
        name_fa="دندانپزشکی و دهان",
        group="support",
        conditions=("dental abscess", "oral ulceration", "odontogenic infection"),
        keywords=("dental", "tooth", "odontogenic", "oral ulcer", "periodontal", "jaw",
                  "abscess", "trismus"),
        keywords_fa=("دندان", "آبسه دندانی", "زخم دهان", "لثه", "فک"),
        tools=(),
        not_for=("maxillofacial trauma requiring surgery",),
        maturity="framework",
        agent="general-medicine",
    ),
]

def _with_notes() -> dict[str, Specialty]:
    """Attach the prose notes from `specialty_notes.py`.

    `Specialty` is frozen — deliberately, because a registry that can be mutated after
    construction is one whose contents depend on import order. So the notes are
    applied with `dataclasses.replace` while the mapping is built, not assigned
    afterwards.

    A specialty without a note keeps its (empty) default: incomplete, not broken.
    """
    from dataclasses import replace

    from app.orchestrator.specialty_notes import NOTES

    out: dict[str, Specialty] = {}
    for spec in _SPECIALTIES:
        note = NOTES.get(spec.id)
        out[spec.id] = replace(spec, note_en=note[0], note_fa=note[1]) if note else spec
    return out


SPECIALTIES: dict[str, Specialty] = _with_notes()


# --------------------------------------------------------------------- lookup


def get(specialty_id: str) -> Specialty | None:
    return SPECIALTIES.get(specialty_id)


def all_specialties() -> list[Specialty]:
    return list(SPECIALTIES.values())


def by_group() -> dict[str, list[Specialty]]:
    out: dict[str, list[Specialty]] = {}
    for s in SPECIALTIES.values():
        out.setdefault(s.group, []).append(s)
    return out


def groups() -> list[dict[str, Any]]:
    """Group metadata, so the UI can render sections without a hard-coded list."""
    labels = {
        "primary": ("Primary and general care", "مراقبت اولیه و عمومی"),
        "cardiovascular": ("Cardiovascular medicine", "قلب و عروق"),
        "neuro": ("Neurology and mental health", "مغز و اعصاب و سلامت روان"),
        "oncology": ("Oncology and haematology", "انکولوژی و خون"),
        "respiratory": ("Respiratory and critical care", "ریه و مراقبت ویژه"),
        "gastro": ("Gastrointestinal and metabolic", "گوارش و متابولیسم"),
        "renal": ("Kidney and urinary", "کلیه و مجاری ادراری"),
        "msk": ("Musculoskeletal and autoimmune", "اسکلتی-عضلانی و خودایمن"),
        "infection": ("Infection and immunity", "عفونت و ایمنی"),
        "other": ("Other specialties", "سایر تخصص‌ها"),
        "diagnostics": ("Diagnostics", "تشخیص‌ها"),
        "support": ("Support and cross-cutting", "حمایتی و بین‌رشته‌ای"),
    }
    out = []
    for group_id, items in by_group().items():
        en, fa = labels.get(group_id, (group_id, group_id))
        out.append(
            {
                "id": group_id,
                "label_en": en,
                "label_fa": fa,
                "count": len(items),
                "specialties": [s.to_dict() for s in items],
            }
        )
    return out


def tool_owner(tool_id: str) -> list[str]:
    """Which specialties may invoke a tool. Inverse of the `tools` field."""
    return [s.id for s in SPECIALTIES.values() if tool_id in s.tools]


def coverage() -> dict[str, Any]:
    """Honest counts, for the status endpoint and the final report."""
    counts: dict[str, int] = {}
    for s in SPECIALTIES.values():
        counts[s.maturity] = counts.get(s.maturity, 0) + 1
    return {
        "total": len(SPECIALTIES),
        "by_maturity": counts,
        "by_group": {g: len(v) for g, v in by_group().items()},
        "note_en": (
            "'deep' means a curated corpus and validated tools exist in this deployment; "
            "'framework' means routing and vocabulary exist but the evidence base is thin. "
            "The distinction is deliberate — uniform depth across every specialty is not "
            "something this project can honestly claim."
        ),
        "note_fa": (
            "«عمیق» یعنی پیکرهٔ مدون و ابزارهای اعتبارسنجی‌شده در این استقرار وجود دارند؛ "
            "«چارچوب» یعنی مسیریابی و واژگان هست اما پشتوانهٔ شواهد نازک است. این تفکیک "
            "عمدی است — ادعای عمق یکسان در همهٔ تخصص‌ها چیزی نیست که این پروژه صادقانه "
            "بتواند بگوید."
        ),
    }
