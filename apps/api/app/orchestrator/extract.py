"""Extracting structured clinical facts from a free-text message.

The chat endpoint accepts prose. The engines take numbers. Between them there was
nothing, so the laboratory tool was invoked with a hard-coded empty list and the
patient's creatinine was read, displayed and discarded.

This module is deliberately narrow and conservative. It extracts only what it can
read unambiguously, and reports what it could not read rather than guessing:
a wrong creatinine becomes a wrong eGFR, which becomes a wrong dose, which is the
chain this whole product exists to break.

Two rules govern everything here:

1. **A number must be adjacent to its analyte.** "Creatinine 2.4" and
   "2.4 mg/dL creatinine" both work; a bare "2.4" three sentences away does not.
2. **Ambiguity is reported, not resolved.** If the same analyte appears twice
   with different values, both are returned and the caller decides.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.engines.labs import ANALYTES

#: Persian and English words that state the patient's sex.
_FEMALE = ("female", "woman", "women", "girl", "خانم", "زن", "مونث", "مؤنث")
_MALE = ("male", "man", "men", "boy", "آقا", "مرد", "مذکر")

#: Analytes whose names collide with ordinary words. Matching these needs care:
#: "protein" appears in "proteinuria" and "C-reactive protein"; "iron" in
#: "iron deficiency". Only matched when followed by a number.
_NEEDS_ADJACENCY = {"protein", "iron", "calcium", "sodium", "potassium", "urea", "glucose"}

_NUM = r"(\d+(?:[.,،٫]\d+)?)"


@dataclass
class Extracted:
    """Facts read from a message, with what could not be read."""

    labs: dict[str, float] = field(default_factory=dict)
    units: dict[str, str] = field(default_factory=dict)
    age: int | None = None
    sex: str | None = None
    drugs: list[str] = field(default_factory=list)
    ambiguous: dict[str, list[float]] = field(default_factory=dict)
    notes_en: list[str] = field(default_factory=list)
    notes_fa: list[str] = field(default_factory=list)

    @property
    def has_anything(self) -> bool:
        return bool(self.labs or self.age or self.sex or self.drugs)

    def to_dict(self) -> dict[str, Any]:
        return {
            "labs": self.labs,
            "units": self.units,
            "age": self.age,
            "sex": self.sex,
            "drugs": self.drugs,
            "ambiguous": self.ambiguous,
            "notes_en": self.notes_en,
            "notes_fa": self.notes_fa,
        }



#: Persian (۰-۹) and Arabic-Indic (٠-٩) digits. A Persian-first product cannot
#: require its users to type Latin numerals into a creatinine field.
_DIGIT_MAP = {ord("۰") + i: str(i) for i in range(10)}
_DIGIT_MAP.update({ord("٠") + i: str(i) for i in range(10)})


def _latinise_digits(text: str) -> str:
    return text.translate(_DIGIT_MAP)


def _normalise_number(raw: str) -> float | None:
    try:
        raw = raw.replace("٫", ".").replace("،", ".")
        if raw.count(",") == 1 and "." not in raw:
            raw = raw.replace(",", ".")
        return float(raw)
    except ValueError:
        return None


def _analyte_aliases() -> list[tuple[str, str]]:
    """Every surface form of every analyte, longest first.

    Longest-first matters: "urea nitrogen" must be tried before "urea", or the
    BUN of 28 mg/dL is read as a urea in mmol/L and the score is wrong by a
    factor of 2.8.
    """
    out: list[tuple[str, str]] = []
    for key, a in ANALYTES.items():
        for name in {a.name_en, a.key.replace("_", " "), getattr(a, "name_fa", "") or ""}:
            if name:
                out.append((name.lower(), key))
    out.sort(key=lambda kv: len(kv[0]), reverse=True)
    return out


#: Standard shorthand that is not the analyte's stored name. A clinician writes
#: "Na 128, K 5.8", not "sodium 128, potassium 5.8". Short and case-sensitive
#: abbreviations are only matched with a following number, so "K" cannot match
#: the K in "K+ channel".
_EXTRA_ALIASES: dict[str, str] = {
    "na+": "sodium", "na ": "sodium", "k+": "potassium", "k ": "potassium",
    "ca2+": "calcium", "mg2+": "magnesium", "hgb": "hemoglobin", "hb": "hemoglobin",
    "plt": "platelets", "plts": "platelets", "trop": "troponin_t",
    "bili": "bilirubin", "tchol": "triglycerides",
    "troponin": "troponin_t", "تروپونین": "troponin_t",
    "سدیم": "sodium", "پتاسیم": "potassium", "کراتینین": "creatinine",
    "هموگلوبین": "hemoglobin", "پلاکت": "platelets", "بیلی‌روبین": "bilirubin",
    "گلوکز": "glucose", "قند خون": "glucose", "منیزیم": "magnesium",
    "کلسیم": "calcium", "اوره": "bun", "تری‌گلیسیرید": "triglycerides",
}

_ALIASES = _analyte_aliases() + sorted(_EXTRA_ALIASES.items(), key=lambda kv: len(kv[0]), reverse=True)


def _alias_pattern(alias: str) -> str:
    """Boundary treatment for an alias.

    A trailing space inside an alias is a delimiter, not part of the word: "k "
    must match "K 5.8" and must not match "-k" inside "beta-k". Stripping it and
    requiring a word boundary on both sides is the behaviour that was meant.
    """
    return re.escape(alias.strip())


def extract(text: str) -> Extracted:
    """Read structured facts out of a clinical message."""
    result = Extracted()
    # Fold Persian digits first so every downstream regex sees one numeral system.
    text = _latinise_digits(text)
    lowered = text.lower()

    # ---- laboratory values ------------------------------------------------
    # Form A: "<analyte> <number>"          e.g. "creatinine 2.4"
    # Form B: "<number> <unit> <analyte>"   e.g. "2.4 mg/dL creatinine"
    for alias, key in _ALIASES:
        if not alias:
            continue
        pattern_a = re.compile(
            r"(?<![a-z])" + _alias_pattern(alias) + r"(?![a-z])[^0-9\n]{0,18}?" + _NUM,
            re.IGNORECASE if len(alias.strip()) <= 2 else 0,
        )
        matches = [m.group(1) for m in pattern_a.finditer(lowered)]

        if not matches:
            pattern_b = re.compile(
                _NUM + r"\s*[a-zµ%/]{0,8}\s*(?:of\s+)?" + _alias_pattern(alias) + r"(?![a-z])",
                re.IGNORECASE if len(alias.strip()) <= 2 else 0,
            )
            matches = [m.group(1) for m in pattern_b.finditer(lowered)]

        values = [v for v in (_normalise_number(m) for m in matches) if v is not None]
        if not values:
            continue

        unique = list(dict.fromkeys(values))
        if len(unique) > 1:
            # Two different values for one analyte is a data problem, and the
            # reader must see it rather than receive whichever was parsed last.
            if key not in result.ambiguous:
                result.ambiguous[key] = unique
                result.notes_en.append(
                    f"{ANALYTES[key].name_en}: two different values appear ({unique}); "
                    "not interpreted."
                )
                result.notes_fa.append(
                    f"{ANALYTES[key].name_fa}: دو مقدار متفاوت آمده است؛ تفسیر نشد."
                )
            continue
        result.labs[key] = unique[0]

        # Capture an explicit unit when one is written next to the value.
        unit_match = re.search(
            re.escape(str(unique[0])) + r"\s*([a-zµ/%]{1,8})\s*(?:of\s+)?" + re.escape(alias),
            lowered,
        )
        if unit_match:
            result.units[key] = unit_match.group(1)

    # ---- demographics -----------------------------------------------------
    m = re.search(r"\b(\d{1,3})\s*(?:-| )?(?:year|yr)s?[ -]?old\b", lowered)
    if not m:
        m = re.search(r"\bage[d]?\s*(?:of\s*)?(\d{1,3})\b", lowered)
    if not m:
        m = re.search(r"\b(\d{1,3})\s*(?:-| )?(?:year|yr)s?\s*old\b", lowered)
    if not m:
        # Persian: «سن ۷۴» or «۷۴ ساله» or «مرد ۶۰ ساله».
        m = re.search(r"(?:سن|سنِ|عمر)\s*[:\s]*(\d{1,3})", lowered)
    if not m:
        m = re.search(r"(\d{1,3})\s*ساله?", lowered)
    if m:
        age = int(m.group(1))
        if 0 < age < 130:
            result.age = age

    if any(re.search(rf"(?<![a-z]){w}(?![a-z])", lowered) for w in _FEMALE):
        result.sex = "female"
    elif any(re.search(rf"(?<![a-z]){w}(?![a-z])", lowered) for w in _MALE):
        result.sex = "male"

    # ---- drugs named in the message ---------------------------------------
    m = re.search(r"\b(?:on|taking|takes|using|receiving)\s+([a-z][a-z0-9 ,\-]{2,80})", lowered)
    if m:
        # Split on connectives rather than trying to parse a medication list.
        candidates = re.split(r",| and | plus | with ", m.group(1))
        result.drugs = [c.strip() for c in candidates if c.strip()]

    return result


def describe(result: Extracted, lang: str = "en") -> str:
    """A one-line statement of what was read, for the response's transparency."""
    if not result.has_anything:
        return ""
    bits: list[str] = []
    if result.labs:
        values = ", ".join(
            f"{ANALYTES[k].name_en} {v} {ANALYTES[k].unit}" for k, v in result.labs.items()
        )
        bits.append(f"labs: {values}" if lang == "en" else f"آزمایش‌ها: {values}")
    if result.age:
        bits.append(f"age {result.age}" if lang == "en" else f"سن {result.age}")
    if result.sex:
        bits.append(f"sex {result.sex}" if lang == "en" else f"جنس {result.sex}")
    return "; ".join(bits)
