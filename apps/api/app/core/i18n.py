"""Bilingual (fa/en) localisation helpers shared by API and UI payloads."""

from __future__ import annotations

from typing import Any, Literal

Lang = Literal["en", "fa"]


def pick(record: dict[str, Any], base: str, lang: Lang, default: str = "") -> str:
    """Return record[f"{base}_{lang}"] and fall back to the other language.

    The seed data uses `_en` / `_fa` suffixed keys. Translation must never
    break the UI: if a Persian string is missing we return the English one and
    flag it in the content audit (see Master Spec §12.5).
    """
    primary = record.get(f"{base}_{lang}")
    if primary:
        return primary
    other: Lang = "en" if lang == "fa" else "fa"
    return record.get(f"{base}_{other}", default)


def localise_list(items: list[Any], base: str, lang: Lang) -> list[str]:
    """Localise a list of strings or of {en, fa, ...} objects."""
    out: list[str] = []
    for item in items or []:
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, dict):
            value = item.get(lang) or item.get("en") or item.get("fa")
            if value:
                out.append(str(value))
    return out


DISCLAIMER = {
    "en": (
        "CardioAI is a clinical decision-support and educational tool. It does not "
        "provide a diagnosis, prescription or treatment. All outputs must be reviewed "
        "by a qualified clinician, and in an emergency call your local emergency number."
    ),
    "fa": (
        "CardioAI یک ابزار آموزشی و پشتیبان تصمیم بالینی است و تشخیص، نسخه یا درمان "
        "ارائه نمی‌دهد. همه خروجی‌ها باید توسط پزشک واجد شرایط بررسی شود؛ در موارد اورژانسی "
        "با شماره اورژانس محلی تماس بگیرید."
    ),
}

EMERGENCY_NOTICE = {
    "en": (
        "EMERGENCY: These symptoms may indicate a life-threatening cardiac event. "
        "Call emergency services (e.g. 112 / 911) or go to the nearest emergency department now. "
        "Do not drive yourself."
    ),
    "fa": (
        "اورژانس: این علائم ممکن است نشانه یک رویداد قلبی تهدیدکننده حیات باشد. همین حالا با "
        "شماره اورژانس (مثلاً ۱۱۵ یا ۱۱۲) تماس بگیرید یا به نزدیک‌ترین اورژانس بروید. "
        "خودتان رانندگی نکنید."
    ),
}
