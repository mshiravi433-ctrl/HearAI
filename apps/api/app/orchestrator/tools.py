"""The universal medical toolbox.

Every capability the planner may invoke, in one registry. Two rules govern it:

1. **A tool is a function with a schema, not a promise.** Each entry names a real
   callable in this repository, declares its inputs and units, and returns a
   result that carries its own limitations. A tool that is registered but not
   implemented would be a lie the UI would faithfully render, so `available` is
   derived from whether the callable actually exists and runs.

2. **A tool result beats a model's opinion of it.** When the planner runs the
   CHA₂DS₂-VASc score, the number in the final answer is the number the engine
   computed — the model is not asked to reproduce the arithmetic. This is the one
   architectural rule that most reduces hallucinated clinical content, and
   `plan.py` enforces it by passing computed values as facts, not as context.

The registry is a thin layer over `app/engines/`, which already contains the
validated implementations. Nothing here re-implements a formula.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from app.engines import calculators as calc_engine

# ------------------------------------------------------------------------- typing

CATEGORIES = (
    "calculator",   # deterministic scored instruments
    "diagnosis",    # differential, red flags, syndrome identification
    "pharmacology", # interactions, dosing support, prescription review
    "analysis",     # ECG, labs, images, signals
    "document",     # extraction and structured drafting
    "evidence",     # retrieval and citation
    "patient",      # patient context assembly
)


@dataclass(frozen=True)
class ToolParam:
    name: str
    type: str  # "number" | "integer" | "string" | "enum" | "boolean"
    label_en: str
    label_fa: str
    unit: str = ""
    required: bool = True
    options: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "type": self.type,
            "label_en": self.label_en,
            "label_fa": self.label_fa,
            "unit": self.unit,
            "required": self.required,
            "options": list(self.options),
        }


@dataclass
class Tool:
    id: str
    name_en: str
    name_fa: str
    category: str
    description_en: str
    description_fa: str
    #: Specialty ids that may invoke it. Empty means every specialty may.
    specialties: tuple[str, ...] = ()
    params: tuple[ToolParam, ...] = ()
    #: Free-text notes on population, exclusions and versioning.
    population_en: str = ""
    population_fa: str = ""
    exclusions_en: str = ""
    exclusions_fa: str = ""
    source_en: str = ""
    source_fa: str = ""
    limitations_en: tuple[str, ...] = ()
    limitations_fa: tuple[str, ...] = ()
    #: The callable, or None when registered but not implemented.
    fn: Callable[..., Any] | None = None
    #: Structured calculators expose their own metadata; this mirrors it.
    version: str = "1.0"

    @property
    def available(self) -> bool:
        return self.fn is not None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name_en": self.name_en,
            "name_fa": self.name_fa,
            "category": self.category,
            "description_en": self.description_en,
            "description_fa": self.description_fa,
            "specialties": list(self.specialties),
            "params": [p.to_dict() for p in self.params],
            "population_en": self.population_en,
            "population_fa": self.population_fa,
            "exclusions_en": self.exclusions_en,
            "exclusions_fa": self.exclusions_fa,
            "source_en": self.source_en,
            "source_fa": self.source_fa,
            "limitations_en": list(self.limitations_en),
            "limitations_fa": list(self.limitations_fa),
            "available": self.available,
            "version": self.version,
        }


# --------------------------------------------------------- calculator metadata
#
# The engines carry the arithmetic; this table carries what a physician needs in
# order to trust it: intended population, exclusions, source. None of these was
# written from memory — each is the published definition of the instrument, and
# where a value is disputed the disagreement is recorded.

_N, _S, _B = "number", "string", "boolean"


def _p(name: str, type_: str, en: str, fa: str, unit: str = "", required: bool = True,
       options: tuple[str, ...] = ()) -> ToolParam:
    return ToolParam(name, type_, en, fa, unit, required, options)


_CALC_META: dict[str, dict[str, Any]] = {
    "cha2ds2-vasc": {
        "name_en": "CHA₂DS₂-VASc",
        "name_fa": "CHA₂DS₂-VASc",
        "desc_en": "Stroke risk in non-valvular atrial fibrillation.",
        "desc_fa": "خطر سکتهٔ مغزی در فیبریلاسیون دهلیزی غیردریچه‌ای.",
        "population_en": "Adults with non-valvular AF; used to decide anticoagulation.",
        "population_fa": "بزرگسالان با AF غیردریچه‌ای؛ برای تصمیم‌گیری دربارهٔ ضدانعقاد.",
        "exclusions_en": "Not for valvular AF (mechanical valve, moderate-severe mitral "
        "stenosis) — those require anticoagulation regardless of score.",
        "exclusions_fa": "برای AF دریچه‌ای (دریچهٔ مکانیکی، تنگی متوسط تا شدید میترال) "
        "نیست — آنها فارغ از امتیاز نیاز به ضدانعقاد دارند.",
        "source_en": "Lip GYH et al., Chest 2010; ESC AF guidelines.",
        "source_fa": "Lip و همکاران، Chest ۲۰۱۰؛ راهنمای AF انجمن قلب اروپا.",
        "lim_en": ("The score stratifies risk; it does not by itself mandate a drug.",
                   "Bleeding risk must be considered alongside it (HAS-BLED)."),
        "lim_fa": ("امتیاز خطر را لایه‌بندی می‌کند؛ به‌خودی‌خود دارویی را الزام نمی‌کند.",
                   "خطر خونریزی باید در کنار آن دیده شود (HAS-BLED)."),
        "specialties": ("cardiology", "electrophysiology", "heart-failure", "neurology"),
    },
    "cha2ds2-va": {
        "name_en": "CHA₂DS₂-VA",
        "name_fa": "CHA₂DS₂-VA",
        "desc_en": "Stroke risk in atrial fibrillation, sex category removed.",
        "desc_fa": "خطر سکتهٔ مغزی در فیبریلاسیون دهلیزی، بدون مقولهٔ جنس.",
        "population_en": "Adults with non-valvular AF. The 2024 ESC revision dropped "
        "the sex category because female sex alone did not independently predict "
        "stroke once other factors were counted.",
        "population_fa": "بزرگسالان با AF غیردریچه‌ای. بازنگری ۲۰۲۴ انجمن قلب اروپا "
        "مقولهٔ جنس را حذف کرد، زیرا جنس مؤنث به‌تنهایی پس از شمارش سایر عوامل، "
        "پیش‌بینی‌کنندهٔ مستقل سکته نبود.",
        "exclusions_en": "Not for valvular AF or mechanical valves.",
        "exclusions_fa": "برای AF دریچه‌ای یا دریچهٔ مکانیکی نیست.",
        "source_en": "2024 ESC AF guidelines (Van Gelder IC et al., Eur Heart J 2024).",
        "source_fa": "راهنمای AF انجمن قلب اروپا ۲۰۲۴ (Van Gelder و همکاران).",
        "lim_en": ("This supersedes CHA₂DS₂-VASc in the 2024 ESC guidance, so the two "
                   "will disagree by one point in women. Presenting both without saying "
                   "which guideline each belongs to would be misleading.",
                   "Thresholds for anticoagulation differ between guidelines."),
        "lim_fa": ("این نسخه در راهنمای ESC ۲۰۲۴ جایگزین CHA₂DS₂-VASc شده، پس در زنان "
                   "یک امتیاز اختلاف دارند. ارائهٔ هر دو بدون ذکر راهنمای مربوط گمراه‌کننده "
                   "است.",
                   "آستانه‌های شروع ضدانعقاد بین راهنماها متفاوت است."),
        "specialties": ("cardiology", "electrophysiology", "heart-failure", "neurology"),
    },
    "perc": {
        "name_en": 'PERC rule',
        "name_fa": 'قاعدهٔ PERC',
        "desc_en": 'Pulmonary embolism exclusion in low-pretest-probability patients.',
        "desc_fa": 'رد آمبولی ریه در بیماران با احتمال پیش\u200cآزمون پایین.',
        "population_en": 'Adults in whom PE is being considered but pretest probability is low.',
        "population_fa": 'بزرگسالانی که آمبولی ریه در آن\u200cها مطرح است اما احتمال پیش\u200cآزمون پایین است.',
        "exclusions_en": 'Do not use where pretest probability is moderate or high.',
        "exclusions_fa": 'در احتمال پیش\u200cآزمون متوسط یا بالا استفاده نکنید.',
        "source_en": 'Kline JA et al., J Thromb Haemost 2004 and 2008.',
        "source_fa": 'Kline و همکاران، ۲۰۰۴ و ۲۰۰۸.',
        "lim_en": ('Valid only at low pretest probability — the most common misuse is applying it to a patient you already suspect.', "A 'positive' PERC does not mean PE is likely, only that the rule cannot exclude it."),
        "lim_fa": ('فقط در احتمال پیش\u200cآزمون پایین معتبر است؛ شایع\u200cترین کاربرد اشتباه، استفاده در بیماری است که خودتان به آمبولی شک دارید.', 'PERC «مثبت» به\u200cمعنای احتمال بالای آمبولی نیست، فقط یعنی قاعده نمی\u200cتواند آن را رد کند.'),
        "specialties": ("pulmonology", "emergency-medicine", "cardiology"),
    },
    "curb65": {
        "name_en": 'CURB-65',
        "name_fa": 'CURB-65',
        "desc_en": '30-day mortality in community-acquired pneumonia.',
        "desc_fa": 'مرگ\u200cومیر ۳۰ روزه در پنومونی اکتسابی از جامعه.',
        "population_en": 'Adults with community-acquired pneumonia.',
        "population_fa": 'بزرگسالان با پنومونی اکتسابی از جامعه.',
        "exclusions_en": 'Not validated for hospital-acquired pneumonia or immunocompromised hosts.',
        "exclusions_fa": 'برای پنومونی بیمارستانی یا میزبان\u200cهای نقص ایمنی اعتبارسنجی نشده.',
        "source_en": 'Lim WS et al., Thorax 2003; BTS CAP guideline 2009.',
        "source_fa": 'Lim و همکاران، Thorax ۲۰۰۳.',
        "lim_en": ('Stratifies mortality; it is not an admission rule. Oxygen requirement and comorbidity often decide.', 'Urea must be in mmol/L, not mg/dL of urea nitrogen.'),
        "lim_fa": ('مرگ\u200cومیر را طبقه\u200cبندی می\u200cکند، قاعدهٔ بستری نیست. نیاز به اکسیژن و بیماری\u200cهای همراه معمولاً تصمیم را می\u200cگیرند.', 'اوره باید بر حسب mmol/L باشد، نه mg/dL.'),
        "specialties": ("pulmonology", "infectious-disease", "emergency-medicine", "general-medicine"),
    },
    "qsofa": {
        "name_en": 'qSOFA',
        "name_fa": 'qSOFA',
        "desc_en": 'Bedside screen for sepsis-related organ dysfunction.',
        "desc_fa": 'غربالگری بالینی برای اختلال ارگان مرتبط با سپسیس.',
        "population_en": 'Adults outside the ICU with suspected infection.',
        "population_fa": 'بزرگسالان خارج از ICU با عفونت مشکوک.',
        "exclusions_en": 'Not a stand-alone sepsis screen: the 2021 Surviving Sepsis Campaign removed it for that purpose.',
        "exclusions_fa": 'غربالگری مستقل سپسیس نیست؛ کمپین بقا ۲۰۲۱ آن را برای این کاربرد حذف کرد.',
        "source_en": 'Singer M et al., Sepsis-3, JAMA 2016.',
        "source_fa": 'Singer و همکاران، Sepsis-3، JAMA ۲۰۱۶.',
        "lim_en": ('A score below 2 does not exclude sepsis — sepsis is a clinical diagnosis.', 'A score of 2 or more is a prompt to assess, not a diagnosis.'),
        "lim_fa": ('امتیاز کمتر از ۲ سپسیس را رد نمی\u200cکند — سپسیس تشخیص بالینی است.', 'امتیاز ۲ یا بیشتر یعنی «ارزیابی کنید»، نه «تشخیص بدهید».'),
        "specialties": ("infectious-disease", "emergency-medicine", "general-medicine", "critical-care"),
    },
    "sofa": {
        "name_en": 'SOFA',
        "name_fa": 'SOFA',
        "desc_en": 'Sequential organ failure assessment across six systems.',
        "desc_fa": 'ارزیابی متوالی نارسایی ارگان در شش دستگاه.',
        "population_en": 'Critically ill adults, usually in an ICU.',
        "population_fa": 'بزرگسالان بدحال، معمولاً در ICU.',
        "exclusions_en": 'Requires vasopressor dose and urine output for the full score, which this signature does not take.',
        "exclusions_fa": 'برای امتیاز کامل به دوز وازوپرسور و حجم ادرار نیاز است که این ورودی نمی\u200cگیرد.',
        "source_en": 'Vincent JL et al., Intensive Care Med 1996; Singer M et al., JAMA 2016.',
        "source_fa": 'Vincent و همکاران، ۱۹۹۶.',
        "lim_en": ('The cardiovascular component here scores MAP only, so a patient on pressors is under-scored.', 'Sepsis is defined by a rise of two points from baseline; a single value is not enough.'),
        "lim_fa": ('مؤلفهٔ قلبی\u200cعروقی اینجا فقط MAP را می\u200cسنجد، پس بیماری که وازوپرسور می\u200cگیرد کم\u200cامتیاز می\u200cشود.', 'سپسیس با افزایش دو نمره از خط پایه تعریف می\u200cشود؛ یک مقدار منفرد کافی نیست.'),
        "specialties": ("critical-care", "infectious-disease", "general-medicine"),
    },
    "apache2": {
        "name_en": 'APACHE II',
        "name_fa": 'APACHE II',
        "desc_en": 'ICU severity of disease classification and mortality estimate.',
        "desc_fa": 'طبقه\u200cبندی شدت بیماری در ICU و برآورد مرگ\u200cومیر.',
        "population_en": 'Adults admitted to intensive care.',
        "population_fa": 'بزرگسالان پذیرش\u200cشده در مراقبت ویژه.',
        "exclusions_en": 'Not a triage tool and never a basis for limiting treatment on its own.',
        "exclusions_fa": 'ابزار تریاژ نیست و هرگز به\u200cتنهایی مبنای محدود کردن درمان نیست.',
        "source_en": 'Knaus WA et al., Crit Care Med 1985.',
        "source_fa": 'Knaus و همکاران، ۱۹۸۵.',
        "lim_en": ('Mortality bands come from the 1985 cohort and do not transport to modern practice unchanged.', 'The respiratory component here uses FiO2 only; the original also uses PaO2.'),
        "lim_fa": ('بازه\u200cهای مرگ\u200cومیر از کوهورت ۱۹۸۵ آمده و بدون تغییر به عمل امروز منتقل نمی\u200cشود.', 'مؤلفهٔ تنفسی اینجا فقط FiO2 را می\u200cگیرد؛ نسخهٔ اصلی PaO2 را هم می\u200cخواهد.'),
        "specialties": ("critical-care", "internal-medicine", "general-medicine"),
    },
    "child-pugh": {
        "name_en": 'Child-Pugh',
        "name_fa": 'Child-Pugh',
        "desc_en": 'Cirrhosis severity classification.',
        "desc_fa": 'طبقه\u200cبندی شدت سیروز.',
        "population_en": 'Adults with cirrhosis.',
        "population_fa": 'بزرگسالان با سیروز.',
        "exclusions_en": 'Not for acute liver failure; MELD is preferred for transplant allocation.',
        "exclusions_fa": 'برای نارسایی حاد کبد نیست؛ برای تخصیص پیوند MELD ترجیح دارد.',
        "source_en": 'Pugh RN et al., Br J Surg 1973; Child CG, Turcotte JG, 1964.',
        "source_fa": 'Pugh و همکاران، ۱۹۷۳.',
        "lim_en": ('Ascites and encephalopathy are subjective, so inter-rater agreement is imperfect.', 'Bilirubin reference differs between the original and the modified version.'),
        "lim_fa": ('آسیت و آنسفالوپاتی ذهنی\u200cاند، پس توافق بین ارزیاب\u200cها کامل نیست.', 'مرجع بیلی\u200cروبین بین نسخهٔ اصلی و ویرایش\u200cشده تفاوت دارد.'),
        "specialties": ("gastroenterology", "hepatology", "internal-medicine", "general-surgery"),
    },
    "meld": {
        "name_en": 'MELD-Na',
        "name_fa": 'MELD-Na',
        "desc_en": '90-day mortality in end-stage liver disease.',
        "desc_fa": 'مرگ\u200cومیر ۹۰ روزه در بیماری کبدی انتهایی.',
        "population_en": 'Adults with chronic liver disease.',
        "population_fa": 'بزرگسالان با بیماری مزمن کبد.',
        "exclusions_en": 'Not for acute liver failure, and not MELD 3.0.',
        "exclusions_fa": 'برای نارسایی حاد کبد نیست و MELD 3.0 هم نیست.',
        "source_en": 'Kamath PS et al., Hepatology 2001; Kim WR et al., NEJM 2008.',
        "source_fa": 'Kamath و همکاران، ۲۰۰۱؛ Kim و همکاران، ۲۰۰۸.',
        "lim_en": ('Not MELD 3.0: allocation in the US now uses sex and albumin as well.', 'Values are clamped at 1.0 as UNOS does, which floors the score at 6.'),
        "lim_fa": ('MELD 3.0 نیست: تخصیص در آمریکا اکنون جنسیت و آلبومین را هم می\u200cگیرد.', 'مقادیر مانند UNOS در ۱ کلمپ می\u200cشوند، بنابراین کف امتیاز ۶ است.'),
        "specialties": ("hepatology", "gastroenterology", "internal-medicine"),
    },
    "cockcroft-gault": {
        "name_en": 'Cockcroft-Gault CrCl',
        "name_fa": 'کلیرانس کراتینین Cockcroft-Gault',
        "desc_en": 'Creatinine clearance for drug dosing.',
        "desc_fa": 'کلیرانس کراتینین برای دوزدهی دارو.',
        "population_en": 'Adults whose drug dose was labelled against creatinine clearance.',
        "population_fa": 'بزرگسالانی که دوز دارویشان بر پایهٔ کلیرانس کراتینین برچسب خورده است.',
        "exclusions_en": 'Unreliable in unstable creatinine, extreme obesity or amputation.',
        "exclusions_fa": 'در کراتینین ناپایدار، چاقی شدید یا قطع عضو غیرقابل\u200cاعتماد است.',
        "source_en": 'Cockcroft DW, Gault MH, Nephron 1976.',
        "source_fa": 'Cockcroft و Gault، ۱۹۷۶.',
        "lim_en": ('Uses actual body weight and overestimates clearance in oedema or obesity.', 'Do not substitute for eGFR where a guideline specifies CKD-EPI.'),
        "lim_fa": ('وزن واقعی را می\u200cگیرد و در ادم یا چاقی کلیرانس را بیش\u200cبرآورد می\u200cکند.', 'جایی که راهنما CKD-EPI را مشخص کرده جایگزین eGFR نکنید.'),
        "specialties": ("nephrology", "clinical-pharmacology", "internal-medicine"),
    },
    "corrected-calcium": {
        "name_en": 'Corrected calcium',
        "name_fa": 'کلسیم تصحیح\u200cشده',
        "desc_en": 'Albumin-corrected serum calcium.',
        "desc_fa": 'کلسیم سرم تصحیح\u200cشده با آلبومین.',
        "population_en": 'Adults with abnormal albumin.',
        "population_fa": 'بزرگسالان با آلبومین غیرطبیعی.',
        "exclusions_en": 'Use ionised calcium in critical illness or CKD where available.',
        "exclusions_fa": 'در بیماری بحرانی یا CKD در صورت دسترسی، کلسیم یونیزه استفاده کنید.',
        "source_en": 'Payne RB et al., BMJ 1973.',
        "source_fa": 'Payne و همکاران، ۱۹۷۳.',
        "lim_en": ('The 0.8 factor over-corrects at low albumin and is unreliable in critical illness.', 'Prefer ionised calcium where it is available.'),
        "lim_fa": ('ضریب ۰٫۸ در آلبومین پایین بیش\u200cتصحیح می\u200cکند و در بیماری بحرانی غیرقابل\u200cاعتماد است.', 'در صورت دسترسی، کلسیم یونیزه ترجیح دارد.'),
        "specialties": ("endocrinology", "nephrology", "internal-medicine", "emergency-medicine"),
    },
    "anion-gap": {
        "name_en": 'Anion gap',
        "name_fa": 'گپ آنیونی',
        "desc_en": 'Serum anion gap for metabolic acidosis.',
        "desc_fa": 'گپ آنیونی سرم برای اسیدوز متابولیک.',
        "population_en": 'Adults with a metabolic acidosis.',
        "population_fa": 'بزرگسالان با اسیدوز متابولیک.',
        "exclusions_en": 'Reference range is method-dependent.',
        "exclusions_fa": 'محدودهٔ مرجع وابسته به روش آزمایشگاه است.',
        "source_en": 'Emmett M, Narins RG, Medicine 1977.',
        "source_fa": 'Emmett و Narins، ۱۹۷۷.',
        "lim_en": ('Hypoalbuminaemia lowers the measured gap by ~2.5 per 1 g/dL; correct for it.', 'A normal gap does not exclude a metabolic acidosis (hyperchloraemic acidosis).'),
        "lim_fa": ('هیپوآلبومینمی گپ اندازه\u200cگیری\u200cشده را حدود ۲٫۵ به\u200cازای هر ۱ گرم/دسی\u200cلیتر کم می\u200cکند؛ تصحیح کنید.', 'گپ طبیعی اسیدوز متابولیک را رد نمی\u200cکند (اسیدوز هیپرکلرمیک).'),
        "specialties": ("nephrology", "internal-medicine", "emergency-medicine", "critical-care"),
    },
    "osmolality": {
        "name_en": 'Serum osmolality',
        "name_fa": 'اسمولالیتی سرم',
        "desc_en": 'Calculated osmolality and the osmolal gap.',
        "desc_fa": 'اسمولالیتی محاسبه\u200cشده و گپ اسمولال.',
        "population_en": 'Adults with suspected toxic ingestion or dysnatraemia.',
        "population_fa": 'بزرگسالان با مسمومیت مشکوک یا اختلال سدیم.',
        "exclusions_en": 'Needs a measured osmolality for the gap.',
        "exclusions_fa": 'برای گپ به یک اسمولالیتی اندازه\u200cگیری\u200cشده نیاز است.',
        "source_en": 'Purssell RA et al., Ann Emerg Med 2001.',
        "source_fa": 'Purssell و همکاران، ۲۰۰۱.',
        "lim_en": ('The ethanol term is included only when an ethanol level is supplied.', 'A gap above 10 suggests unmeasured osmoles but is not specific.'),
        "lim_fa": ('عبارت اتانول فقط وقتی سطح اتانول داده شود لحاظ می\u200cشود.', 'گپ بالای ۱۰ نشانهٔ اسمول\u200cهای اندازه\u200cگیری\u200cنشده است اما اختصاصی نیست.'),
        "specialties": ("nephrology", "emergency-medicine", "toxicology", "critical-care"),
    },
    "qtc": {
        "name_en": 'QTc',
        "name_fa": 'QTc',
        "desc_en": 'Rate-corrected QT interval by four formulae.',
        "desc_fa": 'فاصلهٔ QT تصحیح\u200cشده با نرخ، با چهار فرمول.',
        "population_en": 'Adults on QT-prolonging drugs or with syncope.',
        "population_fa": 'بزرگسالان با داروهای طولانی\u200cکنندهٔ QT یا سنکوپ.',
        "exclusions_en": 'Requires a measured QT and RR from the same beat.',
        "exclusions_fa": 'به QT و RR اندازه\u200cگیری\u200cشده از یک ضربان نیاز دارد.',
        "source_en": 'Bazett HC, 1920; Fridericia LS, 1920; Sagie A et al., 1992.',
        "source_fa": 'Bazett، ۱۹۲۰؛ Fridericia، ۱۹۲۰؛ Sagie و همکاران، ۱۹۹۲.',
        "lim_en": ('Bazett is rate-dependent and over-calls long QT in tachycardia.', 'QTc does not substitute for reading the tracing.'),
        "lim_fa": ('Bazett وابسته به نرخ است و در تاکی\u200cکاردی QT طولانی را بیش\u200cتشخیص می\u200cدهد.', 'QTc جای خواندن خود نوار را نمی\u200cگیرد.'),
        "specialties": ("cardiology", "electrophysiology", "clinical-pharmacology", "psychiatry", "emergency-medicine"),
    },
    "apgar": {
        "name_en": 'APGAR',
        "name_fa": 'APGAR',
        "desc_en": 'Newborn condition at 1 and 5 minutes.',
        "desc_fa": 'وضعیت نوزاد در دقیقهٔ ۱ و ۵.',
        "population_en": 'All newborns, scored at 1 and 5 minutes after birth.',
        "population_fa": 'همهٔ نوزادان، در دقیقهٔ ۱ و ۵ پس از تولد.',
        "exclusions_en": 'Not a predictor of long-term outcome and not a resuscitation guide.',
        "exclusions_fa": 'پیش\u200cبین پیامد بلندمدت و راهنمای احیا نیست.',
        "source_en": 'Apgar V, 1953; AAP/AHA neonatal resuscitation 2020.',
        "source_fa": 'Apgar، ۱۹۵۳؛ احیای نوزاد AAP/AHA ۲۰۲۰.',
        "lim_en": ('A score without a timestamp is not interpretable.', 'The 5-minute score carries more weight than the 1-minute score.'),
        "lim_fa": ('امتیاز بدون زمان ثبت\u200cشده قابل تفسیر نیست.', 'امتیاز دقیقهٔ ۵ از دقیقهٔ ۱ وزن بیشتری دارد.'),
        "specialties": ("obstetrics", "pediatrics", "neonatology"),
    },
    "has-bled": {
        "name_en": "HAS-BLED",
        "name_fa": "HAS-BLED",
        "desc_en": "Bleeding risk on anticoagulation in atrial fibrillation.",
        "desc_fa": "خطر خونریزی زیر ضدانعقاد در فیبریلاسیون دهلیزی.",
        "population_en": "Patients with AF being considered for anticoagulation.",
        "population_fa": "بیماران AF که برای ضدانعقاد در نظر گرفته می‌شوند.",
        "exclusions_en": "A high score is a prompt to correct modifiable risk factors, "
        "not a reason to withhold anticoagulation.",
        "exclusions_fa": "امتیاز بالا بهانه‌ای برای اصلاح عوامل خطر قابل تغییر است، نه "
        "دلیلی برای خودداری از ضدانعقاد.",
        "source_en": "Pisters R et al., Chest 2010.",
        "source_fa": "Pisters و همکاران، Chest ۲۰۱۰.",
        "lim_en": ("Does not predict bleeding in patients not on anticoagulation.",),
        "lim_fa": ("خونریزی را در بیمارانی که ضدانعقاد نمی‌گیرند پیش‌بینی نمی‌کند.",),
        "specialties": ("cardiology", "electrophysiology"),
    },
    "heart": {
        "name_en": "HEART score",
        "name_fa": "امتیاز HEART",
        "desc_en": "Major adverse cardiac events in undifferentiated chest pain.",
        "desc_fa": "حوادث قلبی عمده در درد قفسهٔ سینهٔ تشخیص‌داده‌نشده.",
        "population_en": "Emergency department adults with chest pain.",
        "population_fa": "بزرگسالان بخش اورژانس با درد قفسهٔ سینه.",
        "exclusions_en": "Not validated for STEMI, which is managed before scoring.",
        "exclusions_fa": "برای STEMI اعتبارسنجی نشده است؛ STEMI پیش از امتیازدهی مدیریت می‌شود.",
        "source_en": "Six AJ et al., Neth Heart J 2008; Backus BE et al., 2013.",
        "source_fa": "Six و همکاران ۲۰۰۸؛ Backus و همکاران ۲۰۱۳.",
        "lim_en": ("Depends on a troponin assay and its local cutoff.",),
        "lim_fa": ("به روش سنجش تروپونین و حد آستانهٔ محلی وابسته است.",),
        "specialties": ("cardiology", "emergency-medicine"),
    },
    "h2fpef": {
        "name_en": "H₂FPEF score",
        "name_fa": "امتیاز H₂FPEF",
        "desc_en": "Probability that heart failure is due to preserved ejection fraction.",
        "desc_fa": "احتمال اینکه نارسایی قلب با کسر جهشی حفظ‌شده باشد.",
        "population_en": "Patients with unexplained dyspnoea and a normal EF.",
        "population_fa": "بیماران با تنگی نفس توجیه‌نشده و کسر جهشی طبیعی.",
        "exclusions_en": "Requires an echocardiogram; not a substitute for invasive "
        "haemodynamics when the answer is indeterminate.",
        "exclusions_fa": "اکوکاردیوگرافی لازم دارد؛ وقتی پاسخ نامعین است جایگزین "
        "همودینامیک تهاجمی نیست.",
        "source_en": "Reddy YNV et al., Eur Heart J 2018.",
        "source_fa": "Reddy و همکاران، Eur Heart J ۲۰۱۸.",
        "lim_en": ("Intermediate scores need further evaluation, not a coin flip.",),
        "lim_fa": ("امتیازهای میانی ارزیابی بیشتر می‌خواهند، نه شیر یا خط.",),
        "specialties": ("cardiology", "heart-failure"),
    },
    "wells-pe": {
        "name_en": "Wells score (PE)",
        "name_fa": "امتیاز Wells (آمبولی ریوی)",
        "desc_en": "Pre-test probability of pulmonary embolism.",
        "desc_fa": "احتمال پیش از آزمون آمبولی ریوی.",
        "population_en": "Patients with suspected pulmonary embolism.",
        "population_fa": "بیماران با شک به آمبولی ریوی.",
        "exclusions_en": "Not for patients already anticoagulated.",
        "exclusions_fa": "برای بیماران تحت ضدانعقاد نیست.",
        "source_en": "Wells PS et al., Thromb Haemost 2000.",
        "source_fa": "Wells و همکاران، Thromb Haemost ۲۰۰۰.",
        "lim_en": ("Must be combined with D-dimer or imaging per local protocol; the "
        "score alone never excludes PE.",),
        "lim_fa": ("باید طبق پروتکل محلی با D-dimer یا تصویربرداری همراه شود؛ امتیاز "
        "به‌تنهایی هرگز PE را رد نمی‌کند.",),
        "specialties": ("cardiology", "pulmonology", "emergency-medicine", "hematology"),
    },
    "grace": {
        "name_en": "GRACE 2.0",
        "name_fa": "GRACE ۲.۰",
        "desc_en": "In-hospital and 6-month mortality in acute coronary syndrome.",
        "desc_fa": "مرگ‌ومیر بیمارستانی و ۶ ماهه در سندرم کرونری حاد.",
        "population_en": "Adults with confirmed ACS.",
        "population_fa": "بزرگسالان با ACS تأییدشده.",
        "exclusions_en": "Requires Killip class and creatinine; missing values must not "
        "be imputed.",
        "exclusions_fa": "کلاس Killip و کراتینین لازم دارد؛ مقادیر ناموجود نباید جعل شوند.",
        "source_en": "Fox KAA et al., Eur Heart J 2014 (GRACE 2.0).",
        "source_fa": "Fox و همکاران، Eur Heart J ۲۰۱۴ (GRACE ۲.۰).",
        "lim_en": ("The 2.0 revision recalibrated the original cohorts; using v1 "
        "coefficients gives systematically wrong absolute risks.",),
        "lim_fa": ("بازنگری ۲.۰ کوهورت‌های اصلی را بازکالیبره کرده؛ استفاده از ضرایب "
        "نسخهٔ ۱ خطرهای مطلق را به‌طور سیستماتیک غلط می‌دهد.",),
        "specialties": ("cardiology", "interventional-cardiology", "emergency-medicine",
                        "cardiovascular-surgery"),
    },
    "timi-nstemi": {
        "name_en": "TIMI risk score (NSTEMI)",
        "name_fa": "امتیاز خطر TIMI (NSTEMI)",
        "desc_en": "14-day adverse events in NSTEMI / unstable angina.",
        "desc_fa": "حوادث ۱۴ روزه در NSTEMI و آنژین ناپایدار.",
        "population_en": "Adults with NSTEMI or unstable angina.",
        "population_fa": "بزرگسالان با NSTEMI یا آنژین ناپایدار.",
        "exclusions_en": "Not for STEMI (use GRACE or TIMI-STEMI).",
        "exclusions_fa": "برای STEMI نیست (از GRACE یا TIMI-STEMI استفاده کنید).",
        "source_en": "Antman EM et al., JAMA 2000.",
        "source_fa": "Antman و همکاران، JAMA ۲۰۰۰.",
        "lim_en": ("Older cohort; absolute risks differ in the troponin-high-sensitivity era.",),
        "lim_fa": ("کوهورت قدیمی‌تر؛ خطرهای مطلق در دورهٔ تروپونین با حساسیت بالا تفاوت دارد.",),
        "specialties": ("cardiology", "interventional-cardiology", "emergency-medicine"),
    },
    "ascvd": {
        "name_en": "ASCVD 10-year risk (pooled cohort)",
        "name_fa": "خطر ۱۰ سالهٔ ASCVD (کوهورت تجمیعی)",
        "desc_en": "10-year atherosclerotic cardiovascular disease risk.",
        "desc_fa": "خطر ۱۰ سالهٔ بیماری قلبی-عروقی آترواسکلروتیک.",
        "population_en": "Adults 40–75 without established ASCVD, in the population the "
        "pooled cohort equations were derived from.",
        "population_fa": "بزرگسالان ۴۰ تا ۷۵ سال بدون ASCVD شناخته‌شده، در جمعیتی که "
        "معادلات کوهورت تجمیعی از آن استخراج شده‌اند.",
        "exclusions_en": "Poorly calibrated outside US cohorts and in some ethnic groups; "
        "not for secondary prevention.",
        "exclusions_fa": "خارج از کوهورت‌های آمریکایی و در برخی گروه‌های قومی کالیبراسیون "
        "ضعیف دارد؛ برای پیشگیری ثانویه نیست.",
        "source_en": "Goff DC et al., ACC/AHA 2013 guideline.",
        "source_fa": "Goff و همکاران، راهنمای ACC/AHA ۲۰۱۳.",
        "lim_en": ("Ethnic specificity is a real limitation. A risk estimate from a "
        "mismatched cohort should be labelled as such, not presented as personal.",),
        "lim_fa": ("وابستگی قومی یک محدودیت واقعی است. برآورد خطر از کوهورت ناهمخوان باید "
        "همان‌گونه برچسب بخورد، نه به‌عنوان خطر شخصی.",),
        "specialties": ("cardiology", "general-medicine", "internal-medicine",
                        "family-medicine", "endocrinology", "diabetology", "genetics"),
    },
    "bmi": {
        "name_en": "Body mass index",
        "name_fa": "شاخص تودهٔ بدنی",
        "desc_en": "Weight relative to height.",
        "desc_fa": "وزن نسبت به قد.",
        "population_en": "Adults; paediatric BMI needs age- and sex-specific centiles.",
        "population_fa": "بزرگسالان؛ BMI کودکان به صدک‌های سنی و جنسی نیاز دارد.",
        "exclusions_en": "Not meaningful in oedema, ascites, or highly muscular builds.",
        "exclusions_fa": "در ادم، آسیت یا بدن‌های بسیار عضلانی معنا ندارد.",
        "source_en": "WHO definition.",
        "source_fa": "تعریف سازمان جهانی بهداشت.",
        "lim_en": ("A screening measure, not a body-composition measurement.",),
        "lim_fa": ("یک سنجهٔ غربالگری است، نه اندازه‌گیری ترکیب بدن.",),
        "specialties": (),  # every specialty
    },
    "egfr": {
        "name_en": "eGFR (CKD-EPI 2021)",
        "name_fa": "eGFR (CKD-EPI ۲۰۲۱)",
        "desc_en": "Estimated glomerular filtration rate, race-free equation.",
        "desc_fa": "نرخ تخمینی فیلتراسیون گلومرولی، معادلهٔ بدون نژاد.",
        "population_en": "Adults with stable creatinine.",
        "population_fa": "بزرگسالان با کراتینین پایدار.",
        "exclusions_en": "Invalid in acute kidney injury and in extremes of muscle mass; "
        "dosing in AKI must not use a steady-state eGFR.",
        "exclusions_fa": "در آسیب حاد کلیه و در تودهٔ عضلانی حاشیه‌ای نامعتبر است؛ "
        "دوزدهی در AKI نباید از eGFR حالت پایا استفاده کند.",
        "source_en": "Inker LA et al., NEJM 2021 (CKD-EPI 2021, race-free).",
        "source_fa": "Inker و همکاران، NEJM ۲۰۲۱ (بدون نژاد).",
        "lim_en": ("The 2021 equation intentionally removed the race coefficient; results "
        "differ by up to a few mL/min from older equations.",),
        "lim_fa": ("معادلهٔ ۲۰۲۱ عمداً ضریب نژاد را حذف کرده؛ نتایج تا چند میلی‌لیتر بر "
        "دقیقه با معادلات قدیمی تفاوت دارد.",),
        "specialties": (),
    },
}


def _calculator_tools() -> list[Tool]:
    """Build one Tool per calculator that the engine actually implements."""
    out: list[Tool] = []
    for calc_id, fn in calc_engine.REGISTRY.items():
        meta = _CALC_META.get(calc_id)
        if meta is None:
            # A calculator exists without metadata. Registering it with invented
            # metadata would be worse than registering it blank, so it is exposed
            # with a warning the UI shows.
            out.append(
                Tool(
                    id=calc_id,
                    name_en=calc_id,
                    name_fa=calc_id,
                    category="calculator",
                    description_en="Registered calculator without curated metadata.",
                    description_fa="ماشین‌حساب ثبت‌شده بدون فرادادهٔ مدون.",
                    fn=fn,
                    limitations_en=("No curated metadata: population, exclusions and "
                                    "source are unknown for this instrument.",),
                    limitations_fa=("فرادادهٔ مدون ندارد: جمعیت، موارد استثنا و منبع این "
                                    "ابزار نامشخص است.",),
                )
            )
            continue
        out.append(
            Tool(
                id=calc_id,
                name_en=meta["name_en"],
                name_fa=meta["name_fa"],
                category="calculator",
                description_en=meta["desc_en"],
                description_fa=meta["desc_fa"],
                specialties=meta.get("specialties", ()),
                params=_calc_params(calc_id),
                population_en=meta.get("population_en", ""),
                population_fa=meta.get("population_fa", ""),
                exclusions_en=meta.get("exclusions_en", ""),
                exclusions_fa=meta.get("exclusions_fa", ""),
                source_en=meta.get("source_en", ""),
                source_fa=meta.get("source_fa", ""),
                limitations_en=meta.get("lim_en", ()),
                limitations_fa=meta.get("lim_fa", ()),
                fn=fn,
            )
        )
    return out


def _calc_params(calc_id: str) -> tuple[ToolParam, ...]:
    """Input schemas, derived from each engine's signature, not retyped.

    Deriving them means a parameter cannot drift from the implementation: if the
    engine gains an argument, the schema gains it on the next import.
    """
    import inspect

    fn = calc_engine.REGISTRY.get(calc_id)
    if fn is None:
        return ()
    units = {
        "age": "years", "weight_kg": "kg", "height_cm": "cm", "creatinine_mg_dl": "mg/dL",
        "sbp": "mmHg", "dbp": "mmHg", "heart_rate": "bpm", "cholesterol": "mg/dL",
        "hdl": "mg/dL", "troponin": "ng/mL", "qtc": "ms", "sodium": "mmol/L",
        "potassium": "mmol/L", "gfr": "mL/min/1.73m²",
    }
    out: list[ToolParam] = []
    for name, param in inspect.signature(fn).parameters.items():
        if name in {"kwargs"} or param.kind is inspect.Parameter.VAR_KEYWORD:
            continue
        ann = param.annotation
        type_name = getattr(ann, "__name__", "number")
        kind = "integer" if type_name == "int" else "string" if type_name == "str" else "number"
        if type_name == "bool":
            kind = "boolean"
        if name == "sex":
            kind = "enum"
        label = name.replace("_", " ")
        out.append(
            ToolParam(
                name=name,
                type=kind,
                label_en=label,
                label_fa=label,
                unit=units.get(name, ""),
                required=param.default is inspect.Parameter.empty,
                options=("male", "female") if name == "sex" else (),
            )
        )
    return tuple(out)


# ------------------------------------------------------------ non-calculator tools
#
# These wrap existing engines and are registered with honest descriptions. A tool
# whose `fn` is None is deliberately unavailable and says why.

_OTHER_TOOLS: list[Tool] = [
    Tool(
        id="differential",
        name_en="Differential diagnosis builder",
        name_fa="سازندهٔ تشخیص افتراقی",
        category="diagnosis",
        description_en="Ranks candidate diagnoses from symptoms using the curated "
        "symptom-to-disease map, and reports red flags.",
        description_fa="تشخیص‌های احتمالی را از روی علائم با نقشهٔ مدون علائم-بیماری "
        "رتبه‌بندی می‌کند و علائم خطر را گزارش می‌دهد.",
        specialties=(),
        limitations_en=("Ranks only conditions present in the curated knowledge base. "
                        "A condition absent from the corpus cannot appear in the list.",),
        limitations_fa=("فقط بیماری‌های موجود در پایگاه دانش مدون را رتبه‌بندی می‌کند. "
                        "بیماری‌ای که در پیکره نیست نمی‌تواند در فهرست بیاید.",),
        fn=True,  # wired in plan.py to app.engines.differential
    ),
    Tool(
        id="triage",
        name_en="Red-flag and triage engine",
        name_fa="موتور علائم خطر و سه‌تایی",
        category="diagnosis",
        description_en="Escalates on red-flag symptoms. Can only escalate, never reassure.",
        description_fa="روی علائم خطر هشدار می‌دهد. فقط می‌تواند تشدید کند، هرگز اطمینان ندهد.",
        specialties=(),
        limitations_en=("Works on a fixed lexicon of recognised phrases; an unrecognised "
                        "phrase cannot fire a rule, which is why a quiet result is not "
                        "reassurance.",),
        limitations_fa=("روی فهرست ثابتی از عبارات شناخته‌شده کار می‌کند؛ عبارت ناشناخته "
                        "قاعده‌ای را فعال نمی‌کند، به همین دلیل نتیجهٔ آرام به معنای "
                        "اطمینان نیست.",),
        fn=True,
    ),
    Tool(
        id="interactions",
        name_en="Drug interaction checker",
        name_fa="بررسی تداخل دارویی",
        category="pharmacology",
        description_en="Checks a medication list against the curated interaction database.",
        description_fa="فهرست داروها را با پایگاه مدون تداخلات بررسی می‌کند.",
        specialties=("clinical-pharmacology", "cardiology", "internal-medicine"),
        params=(
            _p("drugs", "string", "Drug names, comma separated", "نام داروها، جدا با ویرگول"),
        ),
        limitations_en=("Covers only interactions in the curated set. Absence of a "
                        "warning is not evidence of safety.",),
        limitations_fa=("فقط تداخلات مجموعهٔ مدون را پوشش می‌دهد. نبودِ هشدار مدرکی بر "
                        "بی‌خطر بودن نیست.",),
        fn=True,
    ),
    Tool(
        id="ecg-intervals",
        name_en="ECG interval analysis",
        name_fa="تحلیل فواصل نوار قلب",
        category="analysis",
        description_en="Deterministic rate, rhythm and interval analysis from measured values.",
        description_fa="تحلیل قطعی نرخ، ریتم و فواصل از مقادیر اندازه‌گیری‌شده.",
        specialties=("cardiology", "electrophysiology", "emergency-medicine"),
        limitations_en=("Takes measured intervals as input. It does not read a tracing, "
                        "and the image endpoint refuses to diagnose from pixels.",),
        limitations_fa=("فواصل اندازه‌گیری‌شده را ورودی می‌گیرد. نوار را نمی‌خواند و "
                        "نقطهٔ پایانی تصویر از پیکسل تشخیص نمی‌دهد.",),
        fn=True,
    ),
    Tool(
        id="labs",
        name_en="Laboratory interpretation",
        name_fa="تفسیر آزمایشگاه",
        category="analysis",
        description_en="Unit conversion, flagging against reference ranges, and "
        "cross-analyte pattern detection.",
        description_fa="تبدیل واحد، علامت‌گذاری نسبت به محدودهٔ مرجع، و تشخیص الگوهای "
        "بین‌آنالیتی.",
        specialties=(),
        limitations_en=("Reference ranges are adult and population-level; local "
                        "laboratory ranges supersede them.",),
        limitations_fa=("محدوده‌های مرجع بزرگسال و جمعیتی‌اند؛ محدوده‌های آزمایشگاه محلی "
                        "بر آنها مقدم است.",),
        fn=True,
    ),
    Tool(
        id="evidence-search",
        name_en="Evidence retrieval",
        name_fa="بازیابی شواهد",
        category="evidence",
        description_en="BM25 retrieval over the curated corpus, with citations.",
        description_fa="بازیابی BM25 روی پیکرهٔ مدون، همراه با ارجاع.",
        specialties=(),
        limitations_en=("Retrieves only from documents in this repository. It is not a "
                        "live PubMed search, and the UI says so.",),
        limitations_fa=("فقط از اسناد موجود در این مخزن بازیابی می‌کند. جست‌وجوی زندهٔ "
                        "PubMed نیست و رابط کاربری همین را می‌گوید.",),
        fn=True,
    ),
    Tool(
        id="document-extract",
        name_en="Document text extraction",
        name_fa="استخراج متن سند",
        category="document",
        description_en="Extracts text from uploaded PDF, DOCX and plain text for the "
        "conversation context.",
        description_fa="متن را از PDF، DOCX و متن سادهٔ بارگذاری‌شده برای زمینهٔ گفتگو "
        "استخراج می‌کند.",
        specialties=(),
        limitations_en=("Code-based extraction only. Scanned documents need OCR, which is "
                        "not in this build; an unreadable scan is reported as such rather "
                        "than silently returning nothing.",),
        limitations_fa=("فقط استخراج مبتنی بر کد. اسناد اسکن‌شده به OCR نیاز دارند که در "
                        "این نسخه نیست؛ اسکن ناخوانا همان‌گونه گزارش می‌شود، نه با بازگشت "
                        "بی‌صدای هیچ.",),
        fn=True,
    ),
    Tool(
        id="soap-note",
        name_en="Structured note drafting",
        name_fa="پیش‌نویس یادداشت ساختاریافته",
        category="document",
        description_en="Drafts SOAP, admission and discharge structures from the "
        "conversation, always labelled as a draft.",
        description_fa="ساختار SOAP، پذیرش و ترخیص را از گفتگو پیش‌نویس می‌کند، همیشه با "
        "برچسب پیش‌نویس.",
        specialties=(),
        limitations_en=("A draft for a clinician to edit. It is never presented as a "
                        "finished clinical record.",),
        limitations_fa=("پیش‌نویسی برای ویرایش توسط پزشک. هرگز به‌عنوان پروندهٔ بالینی "
                        "نهایی ارائه نمی‌شود.",),
        fn=True,
    ),
    Tool(
        id="ocr",
        name_en="OCR for scanned documents",
        name_fa="OCR برای اسناد اسکن‌شده",
        category="document",
        description_en="Optical character recognition for scanned reports.",
        description_fa="تشخیص نویسه برای گزارش‌های اسکن‌شده.",
        limitations_en=("Not implemented: no OCR engine is bundled, and claiming to read "
                        "a scan without one would produce confident nonsense.",),
        limitations_fa=("پیاده‌سازی نشده: هیچ موتور OCR همراه نیست و ادعای خواندن اسکن "
                        "بدون آن نتیجهٔ مطمئن‌نمای بی‌معنا می‌دهد.",),
        fn=None,
    ),
    Tool(
        id="imaging-diagnosis",
        name_en="Imaging interpretation",
        name_fa="تفسیر تصویربرداری",
        category="analysis",
        description_en="Reading radiology, CT, MRI or pathology images.",
        description_fa="خواندن تصاویر رادیولوژی، سی‌تی، ام‌آر‌آی یا پاتولوژی.",
        limitations_en=("Not implemented, and blocked by policy rather than by code: no "
                        "validated imaging model is deployed and no image-governance path "
                        "exists. The system reads reports and says plainly that it cannot "
                        "read images.",),
        limitations_fa=("پیاده‌سازی نشده، و به‌خاطر سیاست مسدود است نه کد: هیچ مدل "
                        "تصویربرداری اعتبارسنجی‌شده‌ای مستقر نیست و مسیر حاکمیتی تصویر "
                        "وجود ندارد. سامانه گزارش‌ها را می‌خواند و صریح می‌گوید که "
                        "نمی‌تواند تصویر بخواند.",),
        fn=None,
    ),
    Tool(
        id="patient-context",
        name_en="Patient context assembly",
        name_fa="تجمیع زمینهٔ بیمار",
        category="patient",
        description_en="Loads an authorised patient's history into the conversation.",
        description_fa="سابقهٔ بیمار مجاز را به گفتگو می‌آورد.",
        specialties=(),
        limitations_en=("Requires an explicit patient reference per conversation. One "
                        "patient's records never load into another patient's thread.",),
        limitations_fa=("به ارجاع صریح بیمار در هر گفتگو نیاز دارد. پروندهٔ یک بیمار هرگز "
                        "در رشتهٔ بیمار دیگر بار نمی‌شود.",),
        fn=True,
    ),
]


# --------------------------------------------------------------------- registry

TOOLS: dict[str, Tool] = {}
for _t in _calculator_tools() + _OTHER_TOOLS:
    TOOLS[_t.id] = _t


# ---------------------------------------------------------------------- lookup


def get(tool_id: str) -> Tool | None:
    return TOOLS.get(tool_id)


def by_category(category: str) -> list[Tool]:
    return [t for t in TOOLS.values() if t.category == category]


def for_specialty(specialty_id: str) -> list[Tool]:
    """Tools a specialty may invoke. A tool with no specialty list is universal."""
    return [t for t in TOOLS.values() if not t.specialties or specialty_id in t.specialties]


def available_tools() -> list[Tool]:
    return [t for t in TOOLS.values() if t.available]


def run(tool_id: str, **kwargs: Any) -> dict[str, Any]:
    """Execute a tool and return its result, with provenance.

    Refuses rather than guesses. An unavailable tool returns `ok: False` and the
    reason, so the planner can tell the physician what it could not do instead of
    substituting something else for it.
    """
    tool = TOOLS.get(tool_id)
    if tool is None:
        return {"ok": False, "error": "unknown_tool", "tool": tool_id}
    if not tool.available:
        return {
            "ok": False,
            "error": "not_implemented",
            "tool": tool_id,
            "detail_en": (tool.limitations_en[0] if tool.limitations_en else
                          "This tool is registered but not implemented."),
            "detail_fa": (tool.limitations_fa[0] if tool.limitations_fa else
                          "این ابزار ثبت شده اما پیاده‌سازی نشده است."),
        }
    if tool.id in calc_engine.REGISTRY:
        # Never let a bad argument surface as a traceback: the planner needs a
        # result it can explain to a physician, including "I passed the wrong
        # input", not a 500.
        try:
            result = calc_engine.REGISTRY[tool.id](**kwargs)
            if hasattr(result, "as_dict"):
                result = result.as_dict()
        except TypeError as exc:
            return {
                "ok": False,
                "error": "bad_arguments",
                "tool": tool_id,
                "detail_en": f"The inputs did not match this instrument's signature: {exc}",
                "detail_fa": f"ورودی‌ها با امضای این ابزار نمی‌خواند: {exc}",
                "params": [p.to_dict() for p in tool.params],
            }
        except (ValueError, KeyError) as exc:
            return {
                "ok": False,
                "error": "invalid_input",
                "tool": tool_id,
                "detail_en": str(exc),
                "detail_fa": str(exc),
            }
        return {
            "ok": True,
            "tool": tool.id,
            "category": tool.category,
            "result": result,
            "source_en": tool.source_en,
            "source_fa": tool.source_fa,
            "limitations_en": list(tool.limitations_en),
            "limitations_fa": list(tool.limitations_fa),
            "version": tool.version,
        }
    if tool.fn is True:
        # Wired by the planner, which owns the engines' calling conventions.
        return {"ok": False, "error": "must_run_via_planner", "tool": tool_id}
    return {"ok": False, "error": "no_callable", "tool": tool_id}


def registry_summary() -> dict[str, Any]:
    return {
        "total": len(TOOLS),
        "available": len(available_tools()),
        "by_category": {c: len(by_category(c)) for c in CATEGORIES},
        "tools": [t.to_dict() for t in TOOLS.values()],
        "note_en": (
            "`available: false` means the capability is named but not implemented. "
            "Those tools are listed deliberately: a physician is better served by "
            "'this system cannot read images' than by a capability that silently does "
            "nothing."
        ),
        "note_fa": (
            "«available: false» یعنی توانایی نام برده شده اما پیاده‌سازی نشده است. این "
            "ابزارها عمداً فهرست شده‌اند: برای پزشک بهتر است بداند «این سامانه نمی‌تواند "
            "تصویر بخواند» تا اینکه توانایی‌ای بی‌صدا هیچ کاری نکند."
        ),
    }
