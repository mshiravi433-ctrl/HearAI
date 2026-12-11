"""Biopsy and histopathology intelligence.

The single hard rule from the specification is implemented as a type, not a
paragraph: **AI cannot produce a definitive histopathological diagnosis.**

`draft_report()` returns a report whose `diagnosis` field is structurally a
*provisional impression* with `review_required: True` and `signed_by: None`. There
is no code path that returns a final diagnosis, because a final diagnosis requires
a pathologist's signature and this module has none to give.

The procedure catalogue and the report builder are separate:

* `procedures()` tells a clinician how to take, handle and transport a specimen.
* `draft_report()` builds the structured draft a pathologist would then review,
  amend and sign — or reject.

Where the repository holds authored histopathology rows for a condition (from
`dermatology-deep.json`), those are surfaced as *expected findings with a source*,
never as this patient's findings.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[4]
_SEED = _REPO / "data" / "seed"

#: The procedures the specification lists, with what each is actually for.
PROCEDURES: list[dict[str, Any]] = [
    {
        "slug": "punch-biopsy",
        "name_en": "Punch biopsy",
        "name_fa": "بیوپسی پانچ",
        "diameter": "3–6 mm, 4 mm most common for inflammatory dermatoses",
        "indication_en": "The default for inflammatory dermatoses and for any lesion where full-thickness dermis is needed to interpret the pattern.",
        "indication_fa": "انتخاب پیش‌فرض برای درماتوزهای التهابی و هر ضایعه‌ای که درم تمام‌ضخامت برای تفسیر الگو لازم دارد.",
        "location_en": "The advancing edge of an active lesion, or a fully developed lesion that has not been treated. Avoid the centre of an old lesion and avoid previously biopsied sites.",
        "location_fa": "لبهٔ پیشروندهٔ ضایعهٔ فعال، یا ضایعهٔ کاملاً توسعه‌یافتهٔ درمان‌نشده. از مرکز ضایعهٔ قدیمی و از محل‌های قبلاً بیوپسی‌شده پرهیز کنید.",
        "sampling_en": "Include epidermis, full dermis and a little subcutis. Orient the specimen. Do not crush with forceps.",
        "sampling_fa": "اپیدرم، درم کامل و کمی زیرجلد را در بر بگیرید. نمونه را جهت‌دار کنید. با پنس خرد نکنید.",
        "handling_en": "Place immediately in 10% neutral buffered formalin. For direct immunofluorescence, place in Michel's medium or transport fresh — formalin destroys the immunoreactants.",
        "handling_fa": "فوراً در فرمالین بافری خنثی ۱۰٪ بگذارید. برای ایمونوفلورسانس مستقیم، در محیط میشل بگذارید یا تازه حمل کنید — فرمالین ایمونوراکتانس‌ها را تخریب می‌کند.",
        "limitations_en": "A 4 mm punch samples one point. Patchy disease can be missed; a second site may be needed.",
        "limitations_fa": "پانچ ۴ میلی‌متری یک نقطه را نمونه‌گیری می‌کند. بیماری ناهمگن می‌تواند از دست برود؛ ممکن است محل دوم لازم شود.",
        "anaesthesia_en": "Local infiltration with lidocaine; avoid intralesional adrenaline in an extremity with poor perfusion.",
        "anaesthesia_fa": "تزریق موضعی لیدوکائین؛ از آدرنالین داخل ضایعه در اندام با خون‌رسانی ضعیف پرهیز کنید.",
        "closure_en": "Single suture or adhesive strip; a 4 mm punch on the trunk usually closes with one suture.",
        "closure_fa": "یک بخیه یا نوار چسب؛ پانچ ۴ میلی‌متری روی تنه معمولاً با یک بخیه بسته می‌شود.",
    },
    {
        "slug": "shave-biopsy",
        "name_en": "Shave biopsy",
        "name_fa": "بیوپسی شیو (تراشه‌ای)",
        "diameter": "Superficial to deep shave depending on the lesion",
        "indication_en": "Raised, exophytic or superficial lesions where the deep dermis is not needed — epidermal naevi, seborrhoeic keratoses, superficial basal cell carcinomas.",
        "indication_fa": "ضایعات برجسته، اگزوفیتیک یا سطحی که درم عمیق لازم نیست — نوی اپیدرمی، کراتوز سبورئیک، کارسینوم سلول بازال سطحی.",
        "location_en": "Across the whole lesion in one pass rather than nibbling at the edge.",
        "location_fa": "در یک گذر از سراسر ضایعه، نه گاز گرفتن از لبه.",
        "sampling_en": "Take the full lesion including its base if malignancy is possible. A shave that transects a melanoma makes staging impossible.",
        "sampling_fa": "اگر بدخیمی ممکن است، تمام ضایعه شامل پایه‌اش را بگیرید. شیویی که ملانوم را قطع کند مرحله‌بندی را ناممکن می‌کند.",
        "handling_en": "Formalin. Place flat on filter paper before fixing so the base can be oriented.",
        "handling_fa": "فرمالین. پیش از تثبیت روی کاغذ صافی صاف بگذارید تا پایه جهت‌دار شود.",
        "limitations_en": "Inadequate for suspected melanoma and for lesions whose diagnosis depends on the dermis.",
        "limitations_fa": "برای ملانوم مشکوک و ضایعاتی که تشخیصشان به درم بسته است ناکافی است.",
        "anaesthesia_en": "Local infiltration.",
        "anaesthesia_fa": "تزریق موضعی.",
        "closure_en": "Chemical cautery or a single suture for larger shaves.",
        "closure_fa": "کوتر شیمیایی یا یک بخیه برای شیوهای بزرگ‌تر.",
    },
    {
        "slug": "excisional-biopsy",
        "name_en": "Excisional biopsy",
        "name_fa": "بیوپسی برداشتی",
        "diameter": "Ellipse with 2–3 mm margin for a diagnostic excision",
        "indication_en": "Small lesions where diagnosis and definitive removal coincide, and any lesion where complete architectural assessment is required — suspected melanoma, suspected vasculitis with a deep component.",
        "indication_fa": "ضایعات کوچک که تشخیص و برداشت قطعی هم‌زمان اتفاق می‌افتند، و هر ضایعه‌ای که ارزیابی کامل معماری لازم دارد — ملانوم مشکوک، واسکولیت مشکوک با جزء عمیق.",
        "location_en": "The lesion in its entirety with a margin. Do not incise through a suspected melanoma.",
        "location_fa": "تمام ضایعه با حاشیه. از برش از میان ملانوم مشکوک پرهیز کنید.",
        "sampling_en": "Full-thickness ellipse including subcutis. Orient with a suture or a mark.",
        "sampling_fa": "بیضی تمام‌ضخامت شامل زیرجلد. با بخیه یا علامت جهت‌دار کنید.",
        "handling_en": "Formalin, oriented. For deep suspected melanoma or for direct immunofluorescence, discuss with the laboratory first.",
        "handling_fa": "فرمالین، جهت‌دار. برای ملانوم عمیق مشکوک یا ایمونوفلورسانس مستقیم، ابتدا با آزمایشگاه مشورت کنید.",
        "limitations_en": "Larger defects; scars may distort a later re-excision.",
        "limitations_fa": "نقص‌های بزرگ‌تر؛ اسکار ممکن است بازبرداشت بعدی را تحریف کند.",
        "anaesthesia_en": "Local infiltration.",
        "anaesthesia_fa": "تزریق موضعی.",
        "closure_en": "Suture; a 2–3 mm diagnostic margin may need re-excision with wider margins if malignancy is confirmed.",
        "closure_fa": "بخیه؛ اگر بدخیمی تأیید شود، حاشیهٔ تشخیصی ۲ تا ۳ میلی‌متری ممکن است بازبرداشت با حاشیهٔ وسیع‌تر بخواهد.",
    },
    {
        "slug": "incisional-biopsy",
        "name_en": "Incisional biopsy",
        "name_fa": "بیوپسی برشی",
        "diameter": "A wedge or ellipse that includes part of the lesion",
        "indication_en": "A large lesion where excision would be disfiguring, and where a representative diagnostic sample is enough.",
        "indication_fa": "ضایعهٔ بزرگ که برداشتش بدشکلی می‌دهد، و جایی که نمونهٔ تشخیصی نماینده کافی است.",
        "location_en": "The most active or most indurated part of the lesion, avoiding necrotic or ulcerated centres.",
        "location_fa": "فعال‌ترین یا سفت‌ترین بخش ضایعه، پرهیز از مرکز نکروتیک یا زخمی.",
        "sampling_en": "Full thickness through the lesion margin so both involved and adjacent normal skin are present.",
        "sampling_fa": "تمام‌ضخامت از لبهٔ ضایعه تا هر دو پوست درگیر و سالم مجاور در نمونه باشد.",
        "handling_en": "Formalin, oriented.",
        "handling_fa": "فرمالین، جهت‌دار.",
        "limitations_en": "Sampling error is the main risk; the portion sampled may not represent the whole lesion.",
        "limitations_fa": "خطای نمونه‌گیری خطر اصلی است؛ بخش نمونه‌گیری‌شده ممکن است نمایندهٔ کل ضایعه نباشد.",
        "anaesthesia_en": "Local infiltration.",
        "anaesthesia_fa": "تزریق موضعی.",
        "closure_en": "Suture.",
        "closure_fa": "بخیه.",
    },
    {
        "slug": "direct-immunofluorescence",
        "name_en": "Direct immunofluorescence (DIF)",
        "name_fa": "ایمونوفلورسانس مستقیم (DIF)",
        "diameter": "4 mm punch from perilesional skin",
        "indication_en": "Suspected autoimmune blistering disease, lupus, lichen planus, and vasculitis where immune deposition is diagnostic.",
        "indication_fa": "بیماری تاولی خودایمنی مشکوک، لوپوس، لیکن پلان، و واسکولیت که رسوب ایمنی در آن تشخیصی است.",
        "location_en": "Perilesional normal-appearing skin within 1–2 cm of a fresh blister, not the blister roof or the ulcer base.",
        "location_fa": "پوست به‌ظاهر سالم مجاور ضایعه در فاصلهٔ ۱ تا ۲ سانتی‌متری تاول تازه، نه سقف تاول یا کف زخم.",
        "sampling_en": "DIF must be collected BEFORE or at the same time as the H&E biopsy, in a separate container, in Michel's medium or transported fresh.",
        "sampling_fa": "DIF باید پیش از بیوپسی H&E یا هم‌زمان با آن، در ظرف جدا، در محیط میشل یا به‌صورت تازه حمل شود.",
        "handling_en": "Michel's medium or fresh transport. Formalin destroys immunoreactants and makes DIF uninterpretable — this is the commonest fatal error in this procedure.",
        "handling_fa": "محیط میشل یا حمل تازه. فرمالین ایمونوراکتانس‌ها را تخریب می‌کند و DIF را غیرقابل تفسیر می‌سازد — این شایع‌ترین خطای مهلک در این اقدام است.",
        "limitations_en": "A DIF taken from the wrong site or fixed in formalin is uninterpretable, and an uninterpretable DIF must be reported as such, not as negative.",
        "limitations_fa": "DIF گرفته‌شده از محل نادرست یا تثبیت‌شده در فرمالین غیرقابل تفسیر است، و DIF غیرقابل تفسیر باید همین‌طور گزارش شود، نه منفی.",
        "anaesthesia_en": "Local infiltration, avoiding adrenaline at the site.",
        "anaesthesia_fa": "تزریق موضعی، پرهیز از آدرنالین در محل.",
        "closure_en": "Single suture.",
        "closure_fa": "یک بخیه.",
    },
    {
        "slug": "skin-scraping",
        "name_en": "Skin scraping",
        "name_fa": "تراشیدن پوست",
        "diameter": "n/a",
        "indication_en": "Fungal microscopy and culture, and scabies preparation.",
        "indication_fa": "میکروسکوپی و کشت قارچی، و آماده‌سازی برای گال.",
        "location_en": "The advancing edge of a scaly lesion; for scabies, the burrow or a fresh papule.",
        "location_fa": "لبهٔ پیشروندهٔ ضایعهٔ شوره‌ای؛ برای گال، دالان یا پاپول تازه.",
        "sampling_en": "Scrape with a scalpel blade held perpendicular; collect into a container, not onto a dry swab.",
        "sampling_fa": "با تیغهٔ اسکالپل عمود بتراشید؛ در ظرف جمع کنید، نه روی سواب خشک.",
        "handling_en": "For KOH: examine immediately or in a sealed slide. For culture: send in a sterile container; some dermatophytes are fastidious.",
        "handling_fa": "برای KOH: فوراً بررسی کنید یا در لام مهروموم. برای کشت: در ظرف استریل بفرستید؛ برخی درماتوفیت‌ها سخت‌رشدند.",
        "limitations_en": "Operator-dependent; a negative scraping does not exclude.",
        "limitations_fa": "وابسته به اپراتور؛ تراشیدن منفی رد نمی‌کند.",
        "anaesthesia_en": "None.",
        "anaesthesia_fa": "ندارد.",
        "closure_en": "None.",
        "closure_fa": "ندارد.",
    },
]

#: Stains and special techniques, with what each is actually for.
STAINS: list[dict[str, Any]] = [
    {"slug": "h-and-e", "name_en": "Haematoxylin and eosin (H&E)", "name_fa": "هماتوکسیلین و ائوزین (H&E)", "purpose_en": "The default stain. Shows architecture, cell morphology and most inflammatory patterns.", "purpose_fa": "رنگ‌آمیزی پیش‌فرض. معماری، مورفولوژی سلولی و بیشتر الگوهای التهابی را نشان می‌دهد."},
    {"slug": "pas", "name_en": "Periodic acid–Schiff (PAS)", "name_fa": "اسید پریودیک–شیف (PAS)", "purpose_en": "Fungal elements, basement membrane, and mucin.", "purpose_fa": "عناصر قارچی، غشای پایه و موسین."},
    {"slug": "gms", "name_en": "Grocott methenamine silver (GMS)", "name_fa": "نقرهٔ متنامین گروکات (GMS)", "purpose_en": "Fungal organisms, particularly when sparse.", "purpose_fa": "ارگانیسم‌های قارچی، خصوصاً وقتی کم‌تعدادند."},
    {"slug": "gram", "name_en": "Gram stain", "name_fa": "رنگ‌آمیزی گرم", "purpose_en": "Bacterial organisms in tissue.", "purpose_fa": "ارگانیسم‌های باکتریایی در بافت."},
    {"slug": "congo-red", "name_en": "Congo red", "name_fa": "کنگو رد", "purpose_en": "Amyloid deposition.", "purpose_fa": "رسوب آمیلوئید."},
    {"slug": "ihc-s100", "name_en": "Immunohistochemistry — S100 / SOX10", "name_fa": "ایمونوهیستوشیمی — S100 / SOX10", "purpose_en": "Melanocytic lineage in a suspected melanoma.", "purpose_fa": "تبار ملانوسیتی در ملانوم مشکوک."},
    {"slug": "ihc-ck5-6", "name_en": "Immunohistochemistry — CK5/6, p63", "name_fa": "ایمونوهیستوشیمی — CK5/6، p63", "purpose_en": "Squamous differentiation, and distinguishing squamous from basaloid tumours.", "purpose_fa": "تمایز سنگفرشی، و تفکیک تومور سنگفرشی از بازالوئید."},
    {"slug": "ihc-cd3-cd20", "name_en": "Immunohistochemistry — CD3 / CD20", "name_fa": "ایمونوهیستوشیمی — CD3 / CD20", "purpose_en": "T- versus B-cell lineage in a lymphoid infiltrate.", "purpose_fa": "تبار T در برابر B در نفوذ لنفوئیدی."},
]


@lru_cache(maxsize=1)
def _deep_histopathology() -> dict[str, list[dict[str, Any]]]:
    try:
        payload = json.loads((_SEED / "dermatology-deep.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    out: dict[str, list[dict[str, Any]]] = {}
    for c in payload.get("conditions", []):
        rows = c.get("histopathology", [])
        if rows:
            out[c["slug"]] = rows
    return out


def procedures() -> list[dict[str, Any]]:
    return PROCEDURES


def procedure(slug: str) -> dict[str, Any] | None:
    p = next((x for x in PROCEDURES if x["slug"] == slug), None)
    if p is None:
        return None
    return {**p, "stains_available": STAINS}


def stains() -> list[dict[str, Any]]:
    return STAINS


def expected_findings(slug: str) -> dict[str, Any]:
    """What histopathology the repository has sourced for a condition.

    Clearly separated from any patient's findings: these are *reference* findings
    from the literature, and the response says so.
    """
    rows = _deep_histopathology().get(slug)
    if rows is None:
        return {
            "slug": slug,
            "available": False,
            "rows": [],
            "note_en": "No authored histopathology was retrieved for this condition in this build.",
            "note_fa": "هیچ هیستوپاتولوژی نگاشته‌شده‌ای برای این بیماری در این نسخه بازیابی نشد.",
        }
    return {
        "slug": slug,
        "available": True,
        "rows": rows,
        "note_en": (
            "These are reference findings from the cited literature, not this patient's "
            "biopsy result. A pathologist interprets the actual specimen."
        ),
        "note_fa": (
            "این‌ها یافته‌های مرجع از ادبیات ارجاع‌شده‌اند، نه نتیجهٔ بیوپسی این بیمار. "
            "پاتولوژیست نمونهٔ واقعی را تفسیر می‌کند."
        ),
    }


def draft_report(payload: dict[str, Any]) -> dict[str, Any]:
    """Build a structured draft report for pathologist review.

    The output is deliberately incomplete in the one place that matters: the
    diagnosis field is `provisional_impression`, `review_required` is True, and
    `signed_by` is None. There is no parameter that can set it to a final
    diagnosis, because this engine is not authorised to sign one.
    """
    specimen = (payload.get("specimen_description") or "").strip()
    microscopic = (payload.get("microscopic_findings") or "").strip()
    impression = (payload.get("provisional_impression") or "").strip()
    differential = payload.get("differential_considerations") or []
    clinical = (payload.get("clinical_history") or "").strip()

    missing: list[dict[str, str]] = []
    if not specimen:
        missing.append({"field": "specimen_description",
                        "en": "Specimen description", "fa": "توصیف نمونه"})
    if not microscopic:
        missing.append({"field": "microscopic_findings",
                        "en": "Microscopic findings", "fa": "یافته‌های میکروسکوپی"})
    if not clinical:
        missing.append({"field": "clinical_history",
                        "en": "Clinical history for correlation", "fa": "شرح بالینی برای تطبیق"})

    return {
        "status": "draft",
        "provisional_impression": impression or None,
        "is_final_diagnosis": False,
        "review_required": True,
        "signed_by": None,
        "sections": {
            "specimen_description": specimen or None,
            "microscopic_findings": microscopic or None,
            "provisional_impression": impression or None,
            "differential_considerations": differential,
            "clinical_pathological_correlation": (
                None if not clinical else
                "Correlation with the supplied clinical history is required before this "
                "draft can be read as supporting a diagnosis."
            ),
        },
        "missing_for_review": missing,
        "disclaimer_en": (
            "This is a structured draft prepared for a pathologist. It is not a "
            "diagnosis. No histopathological diagnosis is final until a qualified "
            "pathologist has reviewed the slides and signed the report. This system "
            "cannot sign one and does not claim to."
        ),
        "disclaimer_fa": (
            "این یک پیش‌نویس ساختاریافته برای پاتولوژیست است. تشخیص نیست. هیچ تشخیص "
            "هیستوپاتولوژیک نهایی نیست تا زمانی که پاتولوژیست واجد شرایط لام‌ها را بررسی "
            "و گزارش را امضا کند. این سیستم نمی‌تواند امضا کند و ادعای آن را ندارد."
        ),
        "signature_block": {
            "pathologist_name": None,
            "registration_number": None,
            "signed_at": None,
            "note_en": "Left blank by design. The draft is not valid until signed.",
            "note_fa": "تعمداً خالی. پیش‌نویس تا امضا نشود معتبر نیست.",
        },
    }
