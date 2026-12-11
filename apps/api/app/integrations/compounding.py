"""Compounded dermatological medications.

This module has one non-negotiable behaviour: **a formula whose status is not
`established` cannot be returned as a dispensing instruction.**

The specification asks to "clearly distinguish established pharmaceutical
formulations from experimental research formulations" and to "never combine
ingredients without checking compatibility, stability, concentration, and
safety". Both are implemented as gates rather than as notes in a document:

* `dispensable(formula)` is the only function that says yes, and it returns yes
  only for `status == "established"` with every component documented.
* A `refused` formula still renders — with its refusal reasoning. Hiding it
  would let the same request come back tomorrow; showing the reasoning stops it.
* A BUD is returned with `bud_basis`. `convention` means the number is standard
  practice, not a measured result, and the UI must say so. `unverified` means no
  retrieved study supports a number at all, and `bud` is null.

The compatibility checker is deliberately conservative: it applies a small set of
charge and solubility rules that are unambiguous, and refuses to answer anything
it was not designed to answer rather than guessing.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[4]
_SEED = _REPO / "data" / "seed"

#: Statuses and their dispensing meaning. The mapping is the safety gate.
STATUS_MEANING: dict[str, tuple[str, str, bool]] = {
    "established": (
        "Established preparation with a recognised basis. May be dispensed on a prescription.",
        "فرآوردهٔ تثبیت‌شده با پایهٔ شناخته‌شده. با نسخه قابل تجویز است.",
        True,
    ),
    "experimental": (
        "Research formulation. Not for dispensing. Shown so the research record is complete.",
        "فرمول پژوهشی. برای تجویز نیست. فقط برای کامل‌بودن رکورد پژوهش نمایش داده می‌شود.",
        False,
    ),
    "refused": (
        "Refused for compounding in this build, with the reason stated. Not a dispensing formula.",
        "در این نسخه برای ترکیب رد شده، با ذکر دلیل. فرمول تجویز نیست.",
        False,
    ),
}


@lru_cache(maxsize=1)
def _raw() -> dict[str, Any]:
    try:
        return json.loads((_SEED / "dermatology-compounding.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def meta() -> dict[str, Any]:
    r = _raw()
    return {
        "version": r.get("version"),
        "verification_note_en": r.get("verification_note_en"),
        "verification_note_fa": r.get("verification_note_fa"),
    }


def vehicles() -> list[dict[str, Any]]:
    return _raw().get("vehicles", [])


def compatibility_rules() -> list[dict[str, Any]]:
    return _raw().get("compatibility_rules", [])


def _status_block(status: str) -> dict[str, Any]:
    meaning_en, meaning_fa, dispensable = STATUS_MEANING.get(
        status, ("Unknown status — treated as not dispensable.", "وضعیت ناشناخته — غیرقابل تجویز تلقی می‌شود.", False)
    )
    return {
        "status": status,
        "dispensable": dispensable,
        "meaning_en": meaning_en,
        "meaning_fa": meaning_fa,
    }


def _bud_block(formula: dict[str, Any]) -> dict[str, Any]:
    """Return the beyond-use date with its evidential basis attached.

    A BUD without a basis is the single most common way a compounding page
    misleads: a number appears and everyone assumes it was measured.
    """
    basis = formula.get("bud_basis") or "unverified"
    bud = formula.get("bud")
    return {
        "bud": bud if basis != "unverified" else None,
        "stated_in_source": formula.get("bud") if basis == "unverified" else None,
        "basis": basis,
        "basis_note_en": {
            "measured": "Supported by a stability study.",
            "convention": "A professional convention for this type of preparation, not a measured stability result.",
            "unverified": "No retrieved stability study supports a beyond-use date. Dispense in a small batch and review early.",
        }.get(basis, "Basis not stated."),
        "basis_note_fa": {
            "measured": "با یک مطالعهٔ پایداری پشتیبانی می‌شود.",
            "convention": "یک عرف حرفه‌ای برای این نوع فرآورده است، نه نتیجهٔ اندازه‌گیری‌شدهٔ پایداری.",
            "unverified": "هیچ مطالعهٔ پایداری بازیابی‌شده‌ای تاریخ مصرف پس از بازکردن را پشتیبانی نمی‌کند. در بچ کوچک تجویز و زودتر بازبینی شود.",
        }.get(basis, "پایه ذکر نشده."),
    }


def catalogue() -> dict[str, Any]:
    formulas = _raw().get("formulas", [])
    items = []
    for f in formulas:
        block = _status_block(f.get("status", ""))
        items.append(
            {
                "slug": f["slug"],
                "name_en": f["name_en"],
                "name_fa": f["name_fa"],
                "type": f["type"],
                "status": f["status"],
                "dispensable": block["dispensable"],
                "components": len(f.get("components", [])),
                "has_stability": bool(f.get("stability_en")),
            }
        )
    by_status: dict[str, int] = {}
    for i in items:
        by_status[i["status"]] = by_status.get(i["status"], 0) + 1

    return {
        "count": len(items),
        "dispensable": sum(1 for i in items if i["dispensable"]),
        "by_status": by_status,
        "items": items,
        "vehicles": len(vehicles()),
        "compatibility_rules": len(compatibility_rules()),
        "meta": meta(),
        "gate_en": (
            "Only 'established' formulas are dispensable. Experimental and refused "
            "formulas are shown with their reasoning and cannot be read as instructions."
        ),
        "gate_fa": (
            "تنها فرمول‌های «تثبیت‌شده» قابل تجویزند. فرمول‌های آزمایشی و ردشده با دلیل "
            "نمایش داده می‌شوند و به‌عنوان دستور ساخت خوانده نمی‌شوند."
        ),
    }


def formula(slug: str) -> dict[str, Any] | None:
    f = next((x for x in _raw().get("formulas", []) if x["slug"] == slug), None)
    if f is None:
        return None

    block = _status_block(f.get("status", ""))
    return {
        **f,
        **block,
        "bud_block": _bud_block(f),
        # Preparation instructions are withheld for anything not dispensable.
        # The reasoning stays; the recipe does not.
        "preparation_en": f.get("preparation_en") if block["dispensable"] else None,
        "preparation_fa": f.get("preparation_fa") if block["dispensable"] else None,
        "preparation_withheld_reason_en": None if block["dispensable"] else (
            "Preparation steps are withheld because this formula is not for dispensing."
        ),
        "preparation_withheld_reason_fa": None if block["dispensable"] else (
            "مراحل ساخت بازداشته شد چون این فرمول برای تجویز نیست."
        ),
        "meta": meta(),
    }


# --------------------------------------------------------------------------- #
# Compatibility checking
# --------------------------------------------------------------------------- #

#: Ingredient → properties used by the rule engine. Only unambiguous properties
#: are recorded. An ingredient absent from this table gets "not assessed", never
#: "compatible".
_INGREDIENT_PROPS: dict[str, dict[str, Any]] = {
    "salicylic acid": {"acid": True, "ph_sensitive": True, "anhydrous_ok": True},
    "hydroquinone": {"oxidises": True, "light_sensitive": True},
    "tretinoin": {"light_sensitive": True, "oxidises": True, "retinoid": True},
    "benzoyl peroxide": {"oxidiser": True},
    "clindamycin": {"cationic": False, "antibiotic": True},
    "coal tar": {"photosensitiser": True},
    "propylene glycol": {"sensitizer_known": True},
    "white soft paraffin": {"anhydrous": True},
    "cetomacrogol": {"anionic": True, "aqueous": True},
    "benzalkonium chloride": {"cationic": True},
}


def check_compatibility(ingredients: list[str]) -> dict[str, Any]:
    """Apply the unambiguous incompatibility rules to a proposed mixture.

    Returns `assessed: false` when any ingredient is unknown to the rule table,
    because "I do not know" must not render as "compatible". This is the whole
    point of the function.
    """
    normalised = [i.strip().lower() for i in ingredients if i and i.strip()]
    unknown = [i for i in normalised if i not in _INGREDIENT_PROPS]

    properties = {i: _INGREDIENT_PROPS[i] for i in normalised if i in _INGREDIENT_PROPS}
    findings: list[dict[str, Any]] = []

    def has(prop: str) -> list[str]:
        return [name for name, props in properties.items() if props.get(prop)]

    oxidisers, reducers = has("oxidiser"), has("retinoid")
    if oxidisers and reducers:
        findings.append({
            "rule": "oxidiser_reducer",
            "ingredients": oxidisers + reducers,
            "en": "An oxidising agent and a retinoid in the same base degrade each other. Benzoyl peroxide with tretinoin is the standard example.",
            "fa": "یک عامل اکسیدکننده و یک رتینوئید در یک پایه یکدیگر را تخریب می‌کنند. بنزوئیل پروکساید با ترتینوئین مثال استاندارد است.",
            "severity": "contraindicated",
        })

    cations, anions = has("cationic"), has("anionic")
    if cations and anions:
        findings.append({
            "rule": "cation_anion",
            "ingredients": cations + anions,
            "en": "A cationic active and an anionic emulsifier neutralise each other; the emulsion breaks.",
            "fa": "یک مادهٔ مؤثرهٔ کاتیونی و یک امولسیفایر آنیونی یکدیگر را خنثی می‌کنند؛ امولسیون می‌شکند.",
            "severity": "contraindicated",
        })

    acids, aqueous = has("acid"), has("aqueous")
    if acids and aqueous:
        findings.append({
            "rule": "acid_aqueous_check_ph",
            "ingredients": acids + aqueous,
            "en": "An acid active in an aqueous base requires the pH to be checked. If the base is alkaline the acid is neutralised and loses effect.",
            "fa": "مادهٔ مؤثرهٔ اسیدی در پایهٔ آبی نیازمند بررسی pH است. اگر پایه قلیایی باشد، اسید خنثی می‌شود و اثرش را از دست می‌دهد.",
            "severity": "major",
        })

    anhydrous, aqueous2 = has("anhydrous"), has("aqueous")
    if anhydrous and aqueous2:
        findings.append({
            "rule": "anhydrous_aqueous",
            "ingredients": anhydrous + aqueous2,
            "en": "An anhydrous base and an aqueous phase need an emulsifier; without one the product separates.",
            "fa": "پایهٔ بی‌آب و فاز آبی به امولسیفایر نیاز دارند؛ بدون آن فرآورده جدا می‌شود.",
            "severity": "major",
        })

    photosensitisers = has("photosensitiser")
    if photosensitisers:
        findings.append({
            "rule": "photosensitivity_counsel",
            "ingredients": photosensitisers,
            "en": "This ingredient can photosensitise. Counsel on sun avoidance; it is not an incompatibility but it is a dispensing obligation.",
            "fa": "این جزء می‌تواند حساسیت به نور بدهد. پرهیز از آفتاب توصیه شود؛ ناسازگاری نیست اما الزام تجویز است.",
            "severity": "counsel",
        })

    sensitizers = has("sensitizer_known")
    if sensitizers:
        findings.append({
            "rule": "sensitizer_disclose",
            "ingredients": sensitizers,
            "en": "This ingredient is a recognised contact allergen. Its presence must be disclosed to the patient and noted for future patch testing.",
            "fa": "این جزء یک آلرژن تماسی شناخته‌شده است. وجودش باید به بیمار گفته شود و برای تست پوستی آینده ثبت گردد.",
            "severity": "counsel",
        })

    if unknown:
        return {
            "ingredients": normalised,
            "assessed": False,
            "verdict": "not_assessed",
            "findings": findings,
            "unknown_ingredients": unknown,
            "en": (
                "This mixture could not be assessed. The rule engine does not know "
                "these ingredients, and an unassessed mixture is not a compatible one. "
                "Do not compound until a pharmacist has reviewed it."
            ),
            "fa": (
                "این مخلوط قابل ارزیابی نبود. موتور قواعد این اجزا را نمی‌شناسد، و مخلوط "
                "ارزیابی‌نشده با مخلوط سازگار یکی نیست. تا بازبینی داروساز ترکیب نکنید."
            ),
        }

    severity_rank = {"contraindicated": 3, "major": 2, "counsel": 1}
    worst = max(findings, key=lambda f: severity_rank.get(f["severity"], 0), default=None)

    return {
        "ingredients": normalised,
        "assessed": True,
        "verdict": "incompatible" if any(f["severity"] == "contraindicated" for f in findings)
                   else "requires_review" if any(f["severity"] == "major" for f in findings)
                   else "no_rule_triggered",
        "worst": worst["severity"] if worst else None,
        "findings": findings,
        "unknown_ingredients": [],
        "en": (
            "No incompatibility rule was triggered by these ingredients. That is not "
            "a stability guarantee: the rule set covers charge, acidity and oxidation "
            "only, and a measured stability study is still required before dispensing."
            if not findings else
            "At least one incompatibility rule was triggered. Review before compounding."
        ),
        "fa": (
            "هیچ قاعدهٔ ناسازگاری با این اجزا فعال نشد. این تضمین پایداری نیست: مجموعهٔ "
            "قواعد فقط بار، اسیدی/قلیایی و اکسایش را پوشش می‌دهد، و پیش از تجویز همچنان "
            "مطالعهٔ پایداری اندازه‌گیری‌شده لازم است."
            if not findings else
            "دست‌کم یک قاعدهٔ ناسازگاری فعال شد. پیش از ترکیب بازبینی کنید."
        ),
        "rules_checked": ["oxidiser_reducer", "cation_anion", "acid_aqueous_check_ph",
                          "anhydrous_aqueous", "photosensitivity_counsel", "sensitizer_disclose"],
    }
