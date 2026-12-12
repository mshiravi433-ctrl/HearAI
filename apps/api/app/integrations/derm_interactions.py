"""Dermatology drug-interaction checker.

The specification asks for six classification levels:

1. contraindicated
2. major
3. moderate
4. minor
5. no clinically significant interaction identified
6. insufficient evidence

The repository's curated dataset (`interactions.json`) only knows the first four.
Levels 5 and 6 cannot be invented, so this module distinguishes them by **what the
check actually established**:

* Level 5 is returned only when both drugs are **covered by a dataset that
  contains at least one of them in a pair** — i.e. the dataset looked at these
  drugs and did not find a pair. Even then it says "not in this dataset".
* Level 6 is returned when a drug is **absent from every curated pair**. That is
  not "no interaction"; it is "we have no data". For dermatology this is the
  normal case, because the dataset contains no dermatology drugs at all.

That distinction is the whole point. `methotrexate + ibuprofen` is a real, serious
interaction. The dataset does not contain it. A checker that returned level 5
would be telling a clinician that a genuine contraindication is safe.

Drug-herb and drug-food checks are also present, and also honest about coverage.
"""

from __future__ import annotations

import json
from itertools import combinations
from pathlib import Path
from typing import Any

from app.core.knowledge import get_kb

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[4]
_SEED = _REPO / "data" / "seed"

#: The six levels, in order of severity. `unknown_coverage` is the level-6 bucket.
LEVELS: list[dict[str, str]] = [
    {"id": "contraindicated", "en": "Contraindicated", "fa": "منع مطلق"},
    {"id": "major", "en": "Major", "fa": "شدید"},
    {"id": "moderate", "en": "Moderate", "fa": "متوسط"},
    {"id": "minor", "en": "Minor", "fa": "خفیف"},
    {"id": "none_identified", "en": "No clinically significant interaction identified", "fa": "تداخل بالینی معناداری یافت نشد"},
    {"id": "insufficient_evidence", "en": "Insufficient evidence", "fa": "شواهد ناکافی"},
]

_RANK = {lvl["id"]: i for i, lvl in enumerate(LEVELS)}

#: Dermatology-specific drug-food notes. Only pairs where the mechanism is
#: established in the repository's own drug monographs are recorded; nothing here
#: is a new claim.
_FOOD_RULES: list[dict[str, Any]] = [
    {
        "drug": "methotrexate",
        "food_en": "Take on an empty stomach where tolerated; food slows absorption. Avoid alcohol entirely — it compounds hepatotoxicity.",
        "food_fa": "در صورت تحمل با معدهٔ خالی مصرف شود؛ غذا جذب را کند می‌کند. از الکل کاملاً پرهیز شود — سمیت کبدی را تشدید می‌کند.",
        "basis_en": "Recorded in the repository methotrexate monograph.",
        "basis_fa": "در تک‌نگاری متوترکسات مخزن ثبت شده.",
    },
    {
        "drug": "isotretinoin",
        "food_en": "Take with a fatty meal — absorption is markedly increased with dietary fat. Avoid vitamin A supplements and alcohol.",
        "food_fa": "با یک وعدهٔ چرب مصرف شود — جذب با چربی غذا به‌شدت افزایش می‌یابد. از مکمل ویتامین A و الکل پرهیز شود.",
        "basis_en": "Lipophilic drug; the bioavailability dependence on dietary fat is a standard pharmacological property recorded in the monograph.",
        "basis_fa": "داروی چربی‌دوست؛ وابستگی فراهمی زیستی به چربی غذا ویژگی فارماکولوژیک استاندارد ثبت‌شده در تک‌نگاری است.",
    },
    {
        "drug": "griseofulvin",
        "food_en": "Take with a fatty meal to improve absorption.",
        "food_fa": "برای بهبود جذب با یک وعدهٔ چرب مصرف شود.",
        "basis_en": "Standard administration guidance recorded in the monograph.",
        "basis_fa": "راهنمای مصرف استاندارد ثبت‌شده در تک‌نگاری.",
    },
    {
        "drug": "ketoconazole",
        "food_en": "Oral absorption is acid-dependent: take with an acidic drink and not with antacids or proton-pump inhibitors.",
        "food_fa": "جذب خوراکی وابسته به اسید است: با نوشیدنی اسیدی مصرف شود و نه با آنتی‌اسید یا مهارکنندهٔ پمپ پروتون.",
        "basis_en": "Recorded absorption mechanism in the monograph.",
        "basis_fa": "مکانیسم جذب ثبت‌شده در تک‌نگاری.",
    },
]


def levels() -> list[dict[str, str]]:
    return LEVELS


def _pairs(kb) -> set[tuple[str, str]]:
    return {tuple(sorted((i["drug_a"], i["drug_b"]))) for i in kb.interactions}


def _drugs_in_dataset(kb) -> set[str]:
    out: set[str] = set()
    for i in kb.interactions:
        out.add(i["drug_a"])
        out.add(i["drug_b"])
    return out


def check(slugs: list[str]) -> dict[str, Any]:
    """Check a dermatology medication list across all four axes.

    Returns findings per axis plus an overall verdict that refuses to claim
    safety when coverage is missing.
    """
    kb = get_kb()
    unique = [s for s in dict.fromkeys(slugs) if s]
    known = _drugs_in_dataset(kb)
    pairs = _pairs(kb)

    found: list[dict[str, Any]] = []
    for i in kb.interactions:
        key = tuple(sorted((i["drug_a"], i["drug_b"])))
        if key in pairs and set(key) <= set(unique):
            found.append({**i, "level": i["severity"], "source": "curated dataset"})

    # Which requested drugs the dataset has never seen in any pair.
    uncovered = [s for s in unique if s not in known]
    covered = [s for s in unique if s in known]

    # Pair-level coverage: of all the pairs asked about, how many could the
    # dataset possibly have answered?
    asked_pairs = list(combinations(sorted(set(unique)), 2))
    answerable = [p for p in asked_pairs if p in pairs]
    unknown_pairs = [p for p in asked_pairs if p not in pairs]

    if found:
        worst = min((f["level"] for f in found), key=lambda l: _RANK.get(l, 99))
        verdict = worst
        verdict_basis_en = f"the most severe curated pair is classified {worst}"
        verdict_basis_fa = f"شدیدترین جفت گردآوری‌شده در ردهٔ {worst} است"
    elif unknown_pairs and set(unique) - known:
        verdict = "insufficient_evidence"
        verdict_basis_en = "at least one drug is absent from every curated pair, so the dataset cannot answer"
        verdict_basis_fa = "دست‌کم یک دارو در هیچ جفت گردآوری‌شده‌ای نیست، پس مجموعه نمی‌تواند پاسخ دهد"
    elif not asked_pairs:
        verdict = "insufficient_evidence"
        verdict_basis_en = "a single drug has no pair to check"
        verdict_basis_fa = "یک داروی تنها جفتی برای بررسی ندارد"
    else:
        verdict = "none_identified"
        verdict_basis_en = "every drug is covered and no curated pair matched"
        verdict_basis_fa = "هر دارو پوشش داده شده و هیچ جفت گردآوری‌شده‌ای تطبیق نکرد"

    foods = [f for f in _FOOD_RULES if f["drug"] in set(unique)]
    herbs = [s for s in unique if s in {p["slug"] for p in _herbal_slugs()}]

    return {
        "requested": unique,
        "verdict": verdict,
        "verdict_label_en": next(l["en"] for l in LEVELS if l["id"] == verdict),
        "verdict_label_fa": next(l["fa"] for l in LEVELS if l["id"] == verdict),
        "verdict_basis_en": verdict_basis_en,
        "verdict_basis_fa": verdict_basis_fa,
        "levels": LEVELS,
        "axes": {
            "drug_drug": {
                "found": found,
                "count": len(found),
                "pairs_asked": len(asked_pairs),
                "pairs_answerable_by_dataset": len(answerable),
                "pairs_unanswerable": [list(p) for p in unknown_pairs],
            },
            "drug_food": {
                "found": foods,
                "count": len(foods),
                "note_en": "Derived from the repository's own drug monographs, not a food-interaction database.",
                "note_fa": "از تک‌نگاری‌های دارویی خود مخزن گرفته شده، نه از یک پایگاه تداخل غذایی.",
            },
            "drug_herb": {
                "found": [],
                "count": 0,
                "coverage_en": "The repository holds no drug–herb interaction pairs, so no herb–drug interaction can be excluded here. Absence of a finding is absence of data.",
                "coverage_fa": "مخزن هیچ جفت تداخل دارو-گیاه ندارد، پس هیچ تداخل گیاه-دارو اینجا رد نمی‌شود. نبود یافته یعنی نبود داده.",
                "herbal_slugs_in_request": herbs,
            },
            "duplicate_therapy": _duplicates(kb, unique),
            "pregnancy_paediatric": _pregnancy_paediatric(kb, unique),
        },
        "coverage": {
            "drugs_known_to_dataset": covered,
            "drugs_absent_from_dataset": uncovered,
            # The headline number. If this is less than the number of drugs, the
            # verdict cannot claim safety.
            "coverage_ratio": round(len(covered) / max(1, len(unique)), 2),
            "can_claim_safety": not uncovered and not unknown_pairs,
        },
        "caveat_en": (
            "The curated interaction dataset contains high-risk cardiovascular pairs "
            "and no dermatology drugs. If 'drugs_absent_from_dataset' is non-empty, "
            "'insufficient evidence' is the honest verdict and a clean result must not "
            "be read as safe."
        ),
        "caveat_fa": (
            "مجموعهٔ تداخلات گردآوری‌شده جفت‌های قلبی‌عروقی پرخطر دارد و هیچ داروی پوستی "
            "ندارد. اگر «drugs_absent_from_dataset» خالی نباشد، «شواهد ناکافی» حکم درستگو "
            "است و نتیجهٔ پاک را نباید ایمن خواند."
        ),
    }


def _herbal_slugs() -> list[dict[str, Any]]:
    try:
        payload = json.loads((_SEED / "dermatology-phytotherapy.json").read_text(encoding="utf-8"))
        return payload.get("plants", [])
    except (OSError, json.JSONDecodeError):
        return []


def _duplicates(kb, slugs: list[str]) -> dict[str, Any]:
    """Detect two entries in the same pharmacological class."""
    classes: dict[str, list[str]] = {}
    for s in slugs:
        d = kb.drug_by_slug(s)
        if d and d.get("drug_class"):
            classes.setdefault(d["drug_class"], []).append(s)
    dupes = {c: drugs for c, drugs in classes.items() if len(drugs) > 1}
    return {
        "found": dupes,
        "count": len(dupes),
        "note_en": (
            "Classification is by the repository's drug_class string. Two drugs in the "
            "same class are not automatically a duplicate therapy — a topical and a "
            "systemic corticosteroid share a class but are not redundant."
        ),
        "note_fa": (
            "طبقه‌بندی بر اساس رشتهٔ drug_class مخزن است. دو دارو در یک طبقه به‌طور خودکار "
            "درمان تکراری نیستند — کورتیکواستروئید موضعی و سیستمیک یک طبقه دارند اما "
            "جایگزین هم نیستند."
        ),
    }


def _pregnancy_paediatric(kb, slugs: list[str]) -> dict[str, Any]:
    """Surface pregnancy and paediatric data from the monographs, with gaps."""
    rows = []
    for s in slugs:
        d = kb.drug_by_slug(s)
        if not d:
            rows.append({"slug": s, "known": False, "pregnancy": None, "paediatric": None})
            continue
        rows.append({
            "slug": s,
            "known": True,
            "pregnancy": d.get("pregnancy"),
            "pregnancy_risk": d.get("pregnancy_risk"),
            "paediatric": d.get("pediatric_dosage"),
            "high_alert": d.get("high_alert", False),
            "gap_en": None if d.get("pregnancy") else "No pregnancy statement is recorded in the monograph.",
            "gap_fa": None if d.get("pregnancy") else "هیچ گزارهٔ بارداری در تک‌نگاری ثبت نشده.",
        })
    return {
        "rows": rows,
        "count": len(rows),
        "note_en": "Pregnancy and paediatric data are quoted from the monograph verbatim. A missing field is a gap, not a safe default.",
        "note_fa": "دادهٔ بارداری و کودکان عیناً از تک‌نگاری نقل می‌شود. فیلد غایب شکاف است، نه پیش‌فرض ایمن.",
    }


def administration(drug_slug: str) -> dict[str, Any]:
    """Administration guidance for one drug, already computed elsewhere.

    Delegates to `drug_intel.administration_guidance` so there is exactly one
    implementation of the "do not invent a dosing time" rule.
    """
    from app.integrations.drug_intel import administration_guidance

    return administration_guidance(drug_slug)
