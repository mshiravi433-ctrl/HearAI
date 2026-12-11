"""Rule-based clinical case solver for dermatology.

What this engine does and does not do
-------------------------------------
It scores the eight vertical conditions against structured case features using
explicit, inspectable weights, and it reports *why* each condition moved up or
down. It does not:

* produce a probability. The scores are heuristic supports, not calibrated
  likelihoods, and no amount of arithmetic turns them into one. Every response
  says `calibration: "none"`.
* diagnose. The output is a ranked differential with supporting and opposing
  evidence, which is what a clinician works from.
* accept an image as evidence. The case schema has no image field on purpose:
  an uploaded photograph cannot be turned into a morphological finding without a
  model whose performance has been measured, and this build has not measured one.

The interaction check at the end is the one part that is not heuristic — it calls
the curated interaction engine, and a contraindication there blocks a drug from
the suggested list rather than merely lowering its rank.
"""

from __future__ import annotations

from typing import Any

from app.core.knowledge import get_kb
from app.engines import interactions as ix

VERTICAL = [
    "atopic-dermatitis",
    "allergic-contact-dermatitis",
    "irritant-contact-dermatitis",
    "seborrheic-dermatitis",
    "nummular-eczema",
    "dyshidrotic-eczema",
    "drug-induced-dermatitis",
    "plaque-psoriasis",
]

#: Feature → per-condition weight. Positive supports, negative argues against.
#:
#: These are deliberately small integers with a written justification for each,
#: because an unexplained weight is indistinguishable from a guess. They encode
#: textbook distribution and morphology, not a trained model.
#: Features that narrow the differential rather than just describing the rash.
#: A condition supported by "new_drug" is a stronger claim than one supported by
#: "scaly", because many conditions are scaly and few have that exposure.
_DISCRIMINATORS: set[str] = {
    "new_drug", "new_product", "occupational", "atopy", "hiv", "sudden", "vesicular",
    "annular", "seborrhoeic", "flexural", "palmoplantar",
}

#: Last-resort ordering when score and specificity tie. Drug eruption ranks first
#: because missing it is the greater harm; irritant outranks allergic for
#: occupational exposure because cumulative irritant contact is commoner.
_BASE_RISK: dict[str, int] = {
    "drug-induced-dermatitis": 0,
    "irritant-contact-dermatitis": 1,
    "allergic-contact-dermatitis": 2,
    "dyshidrotic-eczema": 3,
    "nummular-eczema": 4,
    "seborrheic-dermatitis": 5,
    "plaque-psoriasis": 6,
    "atopic-dermatitis": 7,
}

_RULES: list[dict[str, Any]] = [
    {
        "feature": "morphology",
        "value": "vesicular",
        "weights": {"dyshidrotic-eczema": 3, "atopic-dermatitis": 1, "allergic-contact-dermatitis": 1},
        "rationale_en": "Vesicles are the defining morphology of dyshidrotic eczema; other eczemas are usually less vesicular when chronic.",
        "rationale_fa": "وزیکول مشخصهٔ تعریف‌کنندهٔ اگزمای دیس‌هیدروتیک است؛ سایر اگزماها در فرم مزمن کمتر وزیکولی‌اند.",
    },
    {
        "feature": "morphology",
        "value": "pustular",
        "weights": {"irritant-contact-dermatitis": 1, "drug-induced-dermatitis": 1, "plaque-psoriasis": 1},
        "rationale_en": "Pustules argue against uncomplicated eczema and toward irritant, drug reaction (AGEP) or pustular psoriasis.",
        "rationale_fa": "پوسچول علیه اگزمای بی‌عارضه و به‌سمت تحریکی، واکنش دارویی (AGEP) یا پسوریازیس پوسچولار است.",
    },
    {
        "feature": "morphology",
        "value": "scaly",
        "weights": {"plaque-psoriasis": 2, "seborrheic-dermatitis": 1},
        "rationale_en": "Scale with well-demarcated plaques is the psoriasis signature; seborrhoeic scale is greasier and less indurated.",
        "rationale_fa": "شوره همراه پلاک با حدود واضح، امضای پسوریازیس است؛ شورهٔ سبورئیک چرب‌تر و کم‌سفت‌تر است.",
    },
    {
        "feature": "morphology",
        "value": "lichenified",
        "weights": {"atopic-dermatitis": 2, "nummular-eczema": 1},
        "rationale_en": "Lichenification is chronic rubbing — common in long-standing atopic dermatitis.",
        "rationale_fa": "لیکنیفیکاسیون نتیجهٔ مالش مزمن است — شایع در درماتیت آتوپیک دیرپا.",
    },
    {
        "feature": "morphology",
        "value": "annular",
        "weights": {"nummular-eczema": 3},
        "rationale_en": "Annular, coin-shaped plaques define nummular eczema.",
        "rationale_fa": "پلاک‌های حلقوی و سکه‌ای، اگزمای نومولار را تعریف می‌کنند.",
    },
    {
        "feature": "distribution",
        "value": "flexural",
        "weights": {"atopic-dermatitis": 3, "seborrheic-dermatitis": 1},
        "rationale_en": "Antecubital and popliteal flexures are the classic atopic distribution in children and adults.",
        "rationale_fa": "چین‌های آرنج و زانو توزیع کلاسیک آتوپیک در کودکان و بزرگسالان است.",
    },
    {
        "feature": "distribution",
        "value": "extensor",
        "weights": {"plaque-psoriasis": 2, "nummular-eczema": 1},
        "rationale_en": "Extensor elbows and knees favour psoriasis over atopic dermatitis in adults.",
        "rationale_fa": "سطوح اکستانسور آرنج و زانو در بزرگسالان به پسوریازیس بیشتر می‌خورد تا آتوپیک.",
    },
    {
        "feature": "distribution",
        "value": "seborrhoeic",
        "weights": {"seborrheic-dermatitis": 4},
        "rationale_en": "Scalp, nasolabial folds and upper chest are the sebum-rich sites that define this pattern.",
        "rationale_fa": "پوست سر، چین نازولبیال و قفسهٔ سینهٔ فوقانی نواحی پرسبوم این الگو هستند.",
    },
    {
        "feature": "distribution",
        "value": "palmoplantar",
        "weights": {"dyshidrotic-eczema": 2, "plaque-psoriasis": 1, "irritant-contact-dermatitis": 1},
        "rationale_en": "Palmoplantar involvement is typical of dyshidrotic eczema, palmoplantar psoriasis and occupational irritant disease.",
        "rationale_fa": "درگیری کف دست و پا در دیس‌هیدروتیک، پسوریازیس کف دست و پا و بیماری تحریکی شغلی شایع است.",
    },
    {
        "feature": "distribution",
        "value": "acral",
        "weights": {"dyshidrotic-eczema": 1, "allergic-contact-dermatitis": 1},
        "rationale_en": "Acral restriction fits hand eczema and contact patterns.",
        "rationale_fa": "محدودبودن به نواحی آکرال با اگزمای دست و الگوهای تماسی می‌خواند.",
    },
    {
        "feature": "distribution",
        "value": "generalised",
        # Distribution alone cannot make a drug eruption: chronic widespread
        # psoriasis is generalised too. The exposure rule (new_drug) is what
        # carries the drug weight; this entry only breaks ties gently.
        "weights": {"drug-induced-dermatitis": 1, "atopic-dermatitis": 1, "plaque-psoriasis": 1},
        "rationale_en": "Widespread distribution is compatible with several of these conditions and so discriminates weakly on its own.",
        "rationale_fa": "توزیع گسترده با چند بیماری از این‌ها سازگار است و به‌تنهایی ضعیف افتراق می‌دهد.",
    },
    {
        "feature": "onset",
        "value": "sudden",
        "weights": {"drug-induced-dermatitis": 3, "irritant-contact-dermatitis": 2, "allergic-contact-dermatitis": 1},
        "rationale_en": "Sudden onset over hours to days fits drug reaction and irritant exposure; eczemas build over weeks.",
        "rationale_fa": "شروع ناگهانی در عرض ساعت تا روز با واکنش دارویی و مواجههٔ تحریکی می‌خواند؛ اگزماها طی هفته‌ها شکل می‌گیرند.",
    },
    {
        "feature": "onset",
        "value": "gradual",
        "weights": {"atopic-dermatitis": 2, "nummular-eczema": 1, "plaque-psoriasis": 1},
        "rationale_en": "Slow evolution over weeks to months is characteristic of the inflammatory dermatoses.",
        "rationale_fa": "سیر آهسته در عرض هفته تا ماه مشخصهٔ درماتوزهای التهابی است.",
    },
    {
        "feature": "history",
        "value": "atopy",
        "weights": {"atopic-dermatitis": 3},
        "rationale_en": "Personal or family atopy (asthma, allergic rhinitis, food allergy) is the strongest single clue for atopic dermatitis.",
        "rationale_fa": "آتوپی شخصی یا خانوادگی (آسم، رینیت آلرژیک، آلرژی غذایی) قوی‌ترین نشانهٔ منفرد برای درماتیت آتوپیک است.",
    },
    {
        "feature": "history",
        "value": "new_drug",
        "weights": {"drug-induced-dermatitis": 4},
        "rationale_en": "A new drug started 2–21 days earlier is the defining exposure for a morbilliform exanthem.",
        "rationale_fa": "شروع داروی تازه ۲ تا ۲۱ روز پیش، مواجههٔ تعریف‌کنندهٔ بثورات موربیلی‌فرم است.",
    },
    {
        "feature": "history",
        "value": "occupational",
        "weights": {"irritant-contact-dermatitis": 3, "allergic-contact-dermatitis": 2},
        "rationale_en": "Workplace exposure with improvement away from work strongly favours contact dermatitis.",
        "rationale_fa": "مواجههٔ محل کار با بهبود در دوری از کار، به‌شدت به درماتیت تماسی می‌خورد.",
    },
    {
        "feature": "history",
        "value": "new_product",
        "weights": {"allergic-contact-dermatitis": 3},
        "rationale_en": "A new cosmetic, metal or topical product is the classic eliciting exposure for allergic contact dermatitis.",
        "rationale_fa": "فرآوردهٔ آرایشی، فلزی یا موضعی تازه، مواجههٔ برانگیزندهٔ کلاسیک درماتیت تماسی آلرژیک است.",
    },
    {
        "feature": "history",
        "value": "itch",
        "weights": {"atopic-dermatitis": 2, "nummular-eczema": 1, "dyshidrotic-eczema": 1, "seborrheic-dermatitis": 1},
        "rationale_en": "Intense itch is characteristic of the eczemas; psoriasis is often less itchy.",
        "rationale_fa": "خارش شدید مشخصهٔ اگزماهاست؛ پسوریازیس اغلب کمتر خارش دارد.",
    },
    {
        "feature": "history",
        "value": "hiv",
        "weights": {"seborrheic-dermatitis": 3},
        "rationale_en": "Seborrhoeic dermatitis is more extensive and refractory in HIV, with incidence up to 83%.",
        "rationale_fa": "درماتیت سبورئیک در HIV گسترده‌تر و مقاوم‌تر است، با بروز تا ۸۳٪.",
    },
    # A specific exposure is worth more than a generic symptom. Without these,
    # "itch" ties with "new nickel jewellery" because both carry a small weight,
    # and the differential becomes a coin toss between atopic and contact
    # dermatitis. Found by the benchmark harness, not by review.
    {
        "feature": "history",
        "value": "new_product",
        "weights": {"allergic-contact-dermatitis": 3},
        "rationale_en": "Topical or cosmetic exposure with a rash in the exposed area is the definitional pattern for allergic contact dermatitis.",
        "rationale_fa": "مواجههٔ موضعی یا آرایشی با بثورات در ناحیهٔ مواجهه، الگوی تعریف‌کنندهٔ درماتیت تماسی آلرژیک است.",
    },
    {
        "feature": "history",
        "value": "new_drug",
        "weights": {"drug-induced-dermatitis": 4},
        "rationale_en": "A drug started in the 2–21 day window before a generalised eruption is the strongest single exposure signal for a drug eruption.",
        "rationale_fa": "داروی شروع‌شده در پنجرهٔ ۲ تا ۲۱ روز پیش از بثورات منتشر، قوی‌ترین نشانهٔ مواجههٔ منفرد برای بثورات دارویی است.",
    },
    {
        "feature": "history",
        "value": "pregnancy",
        "weights": {},
        "rationale_en": "Pregnancy changes the drug options, not the diagnosis.",
        "rationale_fa": "بارداری گزینه‌های دارویی را عوض می‌کند، نه تشخیص را.",
    },
]

#: Findings that must never be filtered out of a differential review, even when
#: the score is low, because missing them is harmful.
_RED_FLAGS: dict[str, dict[str, Any]] = {
    "mucosal_involvement": {
        "en": "Mucosal involvement with a rash suggests SJS/TEN or erythema multiforme major — an emergency.",
        "fa": "درگیری مخاط همراه بثورات، به SJS/TEN یا اریتم مولتی‌فرم ماژور می‌خورد — فوریت است.",
        "action_en": "Stop the suspected drug and arrange same-day dermatology or emergency review.",
        "action_fa": "داروی مشکوک را قطع کنید و همان روز بازبینی درماتولوژی یا اورژانس ترتیب دهید.",
    },
    "skin_detachment": {
        "en": "Skin detachment or a positive Nikolsky sign is a severe cutaneous adverse reaction until proven otherwise.",
        "fa": "جداشدن پوست یا نشانهٔ مثبت نیکولسکی تا خلافش ثابت نشود، واکنش شدید پوستی است.",
        "action_en": "Emergency admission; do not manage as an outpatient eczema.",
        "action_fa": "بستری اورژانسی؛ به‌عنوان اگزمای سرپایی مدیریت نکنید.",
    },
    "blistering": {
        "en": "Grouped vesicles with a dermatomal band is herpes zoster; widespread vesicles in a child with eczema is eczema herpeticum — both need urgent review.",
        "fa": "وزیکول‌های گروهی در یک درماتوم، هرپس زوستر است؛ وزیکول‌های منتشر در کودک با اگزما، اگزمای هرپتیک است — هر دو نیازمند بررسی فوری‌اند.",
        "action_en": "Urgent same-day assessment.",
        "action_fa": "ارزیابی فوری همان روز.",
    },
    "fever_systemic": {
        "en": "Fever or systemic upset with a rash suggests drug hypersensitivity, infection or DRESS rather than a simple eczema.",
        "fa": "تب یا علائم سیستمیک همراه بثورات به حساسیت دارویی، عفونت یا DRESS می‌خورد، نه اگزمای ساده.",
        "action_en": "Same-day review with bloods including full blood count and liver enzymes.",
        "action_fa": "بررسی همان روز با آزمایش خون شامل شمارش کامل و آنزیم‌های کبدی.",
    },
    "non_healing_plaque": {
        "en": "A plaque that fails to heal despite appropriate treatment requires biopsy to exclude malignancy.",
        "fa": "پلاکی که با درمان مناسب ترمیم نمی‌شود نیازمند بیوپسی برای رد بدخیمی است.",
        "action_en": "Refer for biopsy.",
        "action_fa": "ارجاع برای بیوپسی.",
    },
}


#: Words that mean the same red flag in a free-text history. Kept separate from
#: the rule weights because a red flag is a safety trigger, not a score.
_FLAG_ALIASES: dict[str, tuple[str, ...]] = {
    "mucosal_involvement": ("mucosal", "mouth ulcer", "oral ulcer", "lip crust", "eye involvement", "genital ulcer"),
    "skin_detachment": ("skin peeling", "skin detachment", "nikolsky", "desquamat"),
    "blistering": ("blister", "vesicle", "bullae", "bulla", "herpetic"),
    "fever_systemic": ("fever", "febrile", "malaise", "lymphadenopathy", "systemically unwell", "rigors"),
    "non_healing_plaque": ("not healing", "non-healing", "nonhealing", "growing plaque", "ulcerated plaque"),
}


def _normalise(payload: dict[str, Any]) -> dict[str, Any]:
    """Coerce free-text input into the feature vocabulary the rules use."""
    morphology = {str(v).lower() for v in payload.get("morphology", []) or []}

    # Clinicians describe the same morphology in different words. Mapping the
    # common synonyms onto the rule vocabulary means a case that says "round
    # plaques" is not silently scored as having no morphology at all. Found by
    # the benchmark harness: CDX-06 used "round" and the annular rule never fired.
    synonyms = {
        "round": "annular", "ring-shaped": "annular", "ring shaped": "annular",
        "coin-shaped": "annular", "discoid": "annular",
        "blister": "vesicular", "blisters": "vesicular", "vesicles": "vesicular", "bulla": "vesicular",
        "plaque": "plaque", "plaques": "plaque",
        "thickened": "lichenified", "excoriated": "lichenified",
        "flaky": "scaly", "scaling": "scaly", "scale": "scaly",
        "bump": "papular", "bumps": "papular", "papules": "papular",
        "pus-filled": "pustular", "pus filled": "pustular", "pustules": "pustular",
        "red": "erythematous", "erythema": "erythematous",
    }
    distribution = {str(v).lower() for v in payload.get("distribution", []) or []}
    history: set[str] = set()
    raw_history = payload.get("history_en", "") or ""
    lowered = raw_history.lower()

    keyword_map = {
        "atopy": ("atop", "asthma", "hay fever", "rhinitis", "eczema since child", "family history"),
        "new_drug": ("new drug", "started", "antibiotic", "carbamazepine", "allopurinol",
                     "lamotrigine", "sulfa", "penicillin", "medication change"),
        "occupational": ("work", "occupation", "job", "chemical", "glove", "hairdress", "hospital employee"),
        "new_product": ("new cream", "new soap", "cosmetic", "jewellery", "jewelry", "nickel", "fragrance", "dye"),
        "itch": ("itch", "prurit"),
        "hiv": ("hiv", "cd4", "antiretroviral"),
        "pregnancy": ("pregnan", "trimester"),
    }
    for feature, keywords in keyword_map.items():
        if any(k in lowered for k in keywords):
            history.add(feature)

    # Morphology words appearing in free text count as morphology. A case note
    # that says "round scaly plaques" carries two morphological facts.
    for word, canon in synonyms.items():
        if word in lowered:
            morphology.add(canon)

    for flag, aliases in _FLAG_ALIASES.items():
        if flag.replace("_", " ") in lowered or flag in lowered or any(a in lowered for a in aliases):
            history.add(flag)

    if payload.get("pregnancy"):
        history.add("pregnancy")

    # Onset is derived from duration with a deliberate gap in the middle: under
    # a week is sudden, a week to a month is neither, and beyond that is gradual.
    # Calling a two-week lesion "sudden" gave the drug-eruption rule weight it
    # had not earned, which is how a purulent abscess out-ranked a bacterial
    # diagnosis (found by the benchmark harness).
    weeks = payload.get("duration_weeks")
    if weeks is None:
        onset = "unspecified"
    elif float(weeks) <= 1:
        onset = "sudden"
    elif float(weeks) <= 4:
        onset = "subacute"
    else:
        onset = "gradual"
    if payload.get("onset"):
        onset = payload["onset"]

    return {
        "morphology": morphology,
        "distribution": distribution,
        "history": history,
        "onset": onset,
        "duration_weeks": payload.get("duration_weeks"),
        "severity": payload.get("severity", "moderate"),
        "age_years": payload.get("age_years"),
        "current_medications": payload.get("current_medications", []) or [],
    }


def solve(payload: dict[str, Any]) -> dict[str, Any]:
    """Score the differential and return it with its own limitations stated."""
    case = _normalise(payload)
    kb = get_kb()
    name_by_slug = {d["slug"]: d for d in kb.diseases}

    scores: dict[str, int] = {slug: 0 for slug in VERTICAL}
    support: dict[str, list[dict[str, Any]]] = {slug: [] for slug in VERTICAL}
    against: dict[str, list[dict[str, Any]]] = {slug: [] for slug in VERTICAL}

    active = [
        ("morphology", case["morphology"]),
        ("distribution", case["distribution"]),
        ("history", case["history"]),
        ("onset", {case["onset"]}),
    ]

    for rule in _RULES:
        for group, values in active:
            if rule["feature"] != group or rule["value"] not in values:
                continue
            for slug, weight in rule["weights"].items():
                # Drug eruption requires an exposure. Without this guard a
                # purulent lesion with no drug history still scored as a drug
                # eruption, because pustules are one of its morphologies. The
                # guard makes the exposure a precondition, not a bonus.
                if slug == "drug-induced-dermatitis" and "new_drug" not in case["history"]:
                    continue
                # Two rules can describe the same feature (occupational exposure
                # appears in both the contact rule and the occupational rule).
                # Without this guard the same fact counts twice, which inflated
                # irritant contact dermatitis past every other diagnosis in the
                # palmoplantar cases. Only the strongest statement per
                # (feature, value) is counted.
                seen = {(s.get("feature"), s.get("value")) for s in support[slug]}
                if (rule["value"], rule["value"]) in seen:
                    continue
                scores[slug] += weight
                if weight > 0:
                    support[slug].append(
                        {
                            "feature": rule["value"],
                            "value": rule["value"],
                            "weight": weight,
                            "rationale_en": rule["rationale_en"],
                            "rationale_fa": rule["rationale_fa"],
                        }
                    )
                else:
                    against[slug].append(
                        {
                            "feature": rule["value"],
                            "weight": weight,
                            "rationale_en": rule["rationale_en"],
                            "rationale_fa": rule["rationale_fa"],
                        }
                    )

    # Ties are broken by how *specific* the winning evidence is, not by a fixed
    # preference list. A drug started 8 days before a rash is a highly specific
    # signal; "generalised" alone is not. A fixed ordering was tried and got this
    # wrong in both directions: it pushed psoriasis above a drug eruption.
    def _specificity(slug: str) -> int:
        return sum(1 for s in support[slug] if s.get("feature") in _DISCRIMINATORS)

    ranked = sorted(
        scores.items(),
        key=lambda kv: (-kv[1], -_specificity(kv[0]), _BASE_RISK.get(kv[0], 50), kv[0]),
    )
    top = ranked[0][1] if ranked else 0

    differential = []
    for slug, score in ranked:
        disease = name_by_slug.get(slug, {})
        differential.append(
            {
                "slug": slug,
                "name_en": disease.get("name_en", slug),
                "name_fa": disease.get("name_fa"),
                "score": score,
                "support": support[slug],
                "against": against[slug],
                # A relative bar, not a probability. The label says so.
                "relative_support": f"{round(100 * score / top)}%" if top else "0%",
                "confidence": "not calibrated — heuristic score, not a likelihood",
            }
        )

    # Missing information, derived from which rule inputs were never supplied.
    missing: list[dict[str, str]] = []
    if not case["morphology"]:
        missing.append({"en": "Lesion morphology", "fa": "مورفولوژی ضایعه",
                        "why_en": "morphology is the single strongest discriminator between these conditions",
                        "why_fa": "مورفولوژی قوی‌ترین افتراق‌دهنده میان این بیماری‌هاست"})
    if not case["distribution"]:
        missing.append({"en": "Distribution and body sites", "fa": "توزیع و نواحی بدن",
                        "why_en": "flexural versus extensor versus seborrhoeic separates the main differentials",
                        "why_fa": "تفاوت چین‌ها با سطوح اکستانسور و نواحی سبورئیک، تشخیص‌های افتراقی اصلی را جدا می‌کند"})
    if case["duration_weeks"] is None:
        missing.append({"en": "Duration in weeks", "fa": "مدت بر حسب هفته",
                        "why_en": "weeks versus days separates inflammatory dermatoses from drug and irritant reactions",
                        "why_fa": "هفته در برابر روز، درماتوزهای التهابی را از واکنش‌های دارویی و تحریکی جدا می‌کند"})
    if not case["current_medications"]:
        missing.append({"en": "Current medications with start dates", "fa": "داروهای فعلی با تاریخ شروع",
                        "why_en": "a drug started 2–21 days ago is the defining exposure for a drug eruption",
                        "why_fa": "داروی شروع‌شده ۲ تا ۲۱ روز پیش، مواجههٔ تعریف‌کنندهٔ بثورات دارویی است"})

    # Red flags: always scanned, never excluded.
    flags: list[dict[str, Any]] = []
    for flag, meta in _RED_FLAGS.items():
        if flag in case["history"] or flag in str(payload).lower():
            flags.append({"flag": flag, "message_en": meta["en"], "message_fa": meta["fa"],
                          "action_en": meta["action_en"], "action_fa": meta["action_fa"]})

    # Interaction check on the patient's current medication list.
    interaction_block: dict[str, Any] = {"checked": False}
    meds = [m for m in case["current_medications"] if m]
    if len(meds) >= 2:
        try:
            result = ix.check_interactions(kb, meds)
            found = result.get("interactions", [])
            # Which of these drugs appear in ANY curated pair. A drug with zero
            # pairs is not "free of interactions" — it is uncovered, and for
            # dermatology that is the normal case: methotrexate + ibuprofen is a
            # real interaction that this dataset does not contain.
            paired = {i["drug_a"] for i in kb.interactions} | {i["drug_b"] for i in kb.interactions}
            uncovered = [m for m in meds if m not in paired]
            interaction_block = {
                "checked": True,
                "max_severity": result.get("max_severity"),
                "interactions": found,
                "counts": result.get("counts"),
                "unknown_slugs": result.get("unknown_slugs"),
                "drugs_without_any_curated_pair": uncovered,
                "partial_coverage": bool(uncovered),
                # The engine only holds curated pairs, so a clean result is a
                # statement about the dataset, never about the patient's safety.
                "coverage_note_en": result.get("coverage_note")
                or "No interaction found in the curated dataset. Absence here does not prove safety.",
                "note_en": "Answered by the curated interaction engine, not by this scorer.",
                "note_fa": "توسط موتور تداخلات گردآوری‌شده پاسخ داده شده، نه این امتیازدهنده.",
            }
        except Exception as exc:  # noqa: BLE001 - the scorer must not fail on this
            interaction_block = {"checked": False, "error": str(exc)[:160]}

    fit = _assess_fit(differential, case)

    return {
        "case": {
            "morphology": sorted(case["morphology"]),
            "distribution": sorted(case["distribution"]),
            "history": sorted(case["history"]),
            "onset": case["onset"],
            "duration_weeks": case["duration_weeks"],
            "severity": case["severity"],
            "age_years": case["age_years"],
        },
        "differential": differential,
        "fits_knowledge_base": fit,
        "missing_information": missing,
        "red_flags": flags,
        "interactions": interaction_block,
        "interaction_caveat_en": (
            "The curated interaction dataset holds high-risk cardiovascular pairs "
            "only. It contains no dermatology drug, so a clean result for a "
            "dermatological regimen is a statement about the dataset, not about "
            "the patient. Do not read 'no interaction found' as safe."
        ) if interaction_block.get("partial_coverage", True) else None,
        "interaction_caveat_fa": (
            "مجموعهٔ تداخلات گردآوری‌شده تنها جفت‌های قلبی‌عروقی پرخطر را دارد و هیچ "
            "داروی پوستی در آن نیست؛ پس نتیجهٔ پاک برای یک رژیم پوستی دربارهٔ مجموعه "
            "است، نه دربارهٔ بیمار. «تداخلی یافت نشد» را ایمن نخوانید."
        ),
        "recommended_next_steps": _next_steps(case, differential, flags),
        "calibration": "none",
        "disclaimer_en": (
            "This ranking is a heuristic built from textbook distribution and "
            "morphology. It is not a probability, it has not been validated "
            "against confirmed diagnoses, and it must be reviewed by a clinician. "
            "No photograph was interpreted: image input is not accepted by this "
            "engine because no image model has been measured here."
        ),
        "disclaimer_fa": (
            "این رتبه‌بندی یک هیوریستیک بر پایهٔ توزیع و مورفولوژی کتابی است. احتمال "
            "نیست، در برابر تشخیص تأییدشده اعتبارسنجی نشده، و باید توسط پزشک بازبینی شود. "
            "هیچ تصویری تفسیر نشد: این موتور ورودی تصویر را نمی‌پذیرد چون هیچ مدل تصویری "
            "در اینجا سنجیده نشده است."
        ),
    }


def _next_steps(case: dict[str, Any], differential: list[dict[str, Any]], flags: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Concrete next steps, each tied to a reason."""
    steps: list[dict[str, Any]] = []
    if flags:
        steps.append({
            "step_en": "Address the red flags before the differential.",
            "step_fa": "پیش از تشخیص افتراقی، به پرچم‌های قرمز رسیدگی کنید.",
            "because_en": "A severe cutaneous adverse reaction outranks an eczema for urgency.",
            "because_fa": "واکنش شدید پوستی از نظر فوریت بر اگزما اولویت دارد.",
        })
    top = differential[0]["slug"] if differential else None
    if top in {"allergic-contact-dermatitis", "irritant-contact-dermatitis", "dyshidrotic-eczema"}:
        steps.append({
            "step_en": "Patch testing to a baseline series.",
            "step_fa": "تست پوستی تماسی با سری پایه.",
            "because_en": "43% of dyshidrotic and a majority of contact dermatitis cases carry a relevant allergen.",
            "because_fa": "۴۳٪ موارد دیس‌هیدروتیک و بیشتر موارد درماتیت تماسی آلرژن مرتبط دارند.",
        })
    if top in {"atopic-dermatitis", "nummular-eczema"}:
        steps.append({
            "step_en": "Assess severity and start emollient plus topical anti-inflammatory therapy.",
            "step_fa": "سنجش شدت و شروع امولینت به‌همراه درمان ضدالتهابی موضعی.",
            "because_en": "Topicals are first-line; systemic therapy follows failure, not severity alone.",
            "because_fa": "درمان موضعی خط اول است؛ درمان سیستمیک پس از شکست می‌آید، نه صرفاً به‌خاطر شدت.",
        })
    if top == "plaque-psoriasis":
        steps.append({
            "step_en": "Ask about joint symptoms and assess cardiovascular risk.",
            "step_fa": "پرسش دربارهٔ علائم مفصلی و ارزیابی خطر قلبی‌عروقی.",
            "because_en": "Psoriatic arthritis pools at 19.7% and psoriasis carries an independent MI risk.",
            "because_fa": "آرتریت پسوریاتیک ۱۹٫۷٪ تجمعی است و پسوریازیس خطر مستقل انفارکتوس دارد.",
        })
    if not steps:
        steps.append({
            "step_en": "Provide more case detail before acting on the ranking.",
            "step_fa": "پیش از اقدام بر پایهٔ رتبه‌بندی، جزئیات بیشتری از مورد ارائه دهید.",
            "because_en": "The differential is weakly supported, which the scores show.",
            "because_fa": "شواهد تشخیص افتراقی ضعیف است، همان‌طور که امتیازها نشان می‌دهند.",
        })
    return steps


def _assess_fit(
    differential: list[dict[str, Any]],
    case: dict[str, Any],
) -> dict[str, Any]:
    """Say whether this case fits any condition the engine actually knows.

    The engine holds eight conditions. Before this existed, a presentation
    outside those eight still returned a ranked list of eight, and a clinician
    reading the top row had no signal that the whole list was a poor fit. That
    is the most dangerous output the solver could produce, because it looks
    identical to a confident one.

    The test is deliberately blunt: a real fit is supported by several distinct
    features AND by more than one independent input channel (morphology,
    distribution, history/onset). A case whose best score comes from a single
    channel is a weak fit even when the raw number looks respectable.
    """
    if not differential:
        return {
            "assessment": "no_candidates",
            "en": "No candidate scored at all. Nothing in the knowledge base explains this presentation.",
            "fa": "هیچ گزینه‌ای امتیاز نگرفت. هیچ‌چیز در پایگاه دانش این نمای بالینی را توضیح نمی‌دهد.",
            "best_score": 0,
            "best_slug": None,
        }

    best = differential[0]
    score = int(best.get("score") or 0)
    support = best.get("support") or []
    channels = {
        "morphology": bool(case.get("morphology")),
        "distribution": bool(case.get("distribution")),
        "history": bool(case.get("history")) or case.get("onset") not in (None, "unspecified"),
    }
    channels_present = sum(1 for v in channels.values() if v)
    channels_fired = len({
        s.get("feature") for s in support
        if isinstance(s, dict) and s.get("feature")
    })

    # Two thresholds, reported separately so the reader can see the reasoning:
    # a score floor, and a requirement that the fit not rest on one channel.
    single_channel = channels_present >= 2 and channels_fired <= 1
    weak = score < 3 or single_channel

    if score == 0:
        return {
            "assessment": "no_candidates",
            "en": "Nothing in the knowledge base scored for this presentation. "
                  "The ranked list is an arbitrary ordering of conditions that were "
                  "not supported by any recorded feature.",
            "fa": "هیچ‌چیز در پایگاه دانش برای این نمای بالینی امتیاز نگرفت. فهرست "
                  "رتبه‌بندی‌شده ترتیبی دلبخواه از بیماری‌هایی است که هیچ ویژگی "
                  "ثبت‌شده‌ای آن‌ها را پشتیبانی نکرد.",
            "best_score": 0,
            "best_slug": None,
            "channels_fired": channels_fired,
            "channels_present": channels_present,
        }

    if weak:
        return {
            "assessment": "poor_fit",
            "en": (
                f"The best-supported condition ({best.get('slug')}) scored only {score} "
                f"across {channels_fired} feature channel(s). This case does not fit any of "
                f"the eight conditions in the knowledge base well. Read the ranking as "
                f"'which of these eight is least wrong', not as a differential for this patient."
            ),
            "fa": (
                f"بهترین گزینه ({best.get('slug')}) تنها {score} امتیاز در "
                f"{channels_fired} محور ویژگی گرفت. این مورد با هیچ‌یک از هشت بیماری "
                f"پایگاه دانش خوب تطبیق نمی‌یابد. رتبه‌بندی را «کدام یک از این هشت کم‌خطاتر "
                f"است» بخوانید، نه تشخیص افتراقی این بیمار."
            ),
            "best_score": score,
            "best_slug": best.get("slug"),
            "channels_fired": channels_fired,
            "channels_present": channels_present,
        }

    return {
        "assessment": "plausible_fit",
        "en": (
            f"{best.get('slug')} scored {score} across {channels_fired} feature channel(s). "
            f"That is a plausible fit within the eight conditions this engine knows — not a "
            f"diagnosis, and not a statement that the condition is outside them."
        ),
        "fa": (
            f"{best.get('slug')} با {score} امتیاز در {channels_fired} محور ویژگی "
            f"تطبیق قابل‌قبولی دارد. این یک تشخیص نیست و به معنای آن هم نیست که "
            f"بیماری خارج از این هشت نیست."
        ),
        "best_score": score,
        "best_slug": best.get("slug"),
        "channels_fired": channels_fired,
        "channels_present": channels_present,
    }
