"""
The universal catalogue: every ICD-10 code and every ATC-described drug.

WHAT THIS IS
------------
The curated corpus (19 diseases, 81 drugs) is depth: symptoms, diagnostics,
treatment, interactions, each written and referenced. It can never be breadth,
because somebody has to write each entry and check it.

This module is breadth: the complete WHO ICD-10 index (22 chapters, 274 blocks,
12,246 codes) and the FDA/ATC drug index (1,896 ATC5 substances, 542 therapeutic
groups). Every one of them is searchable and addressable by its own code.

WHAT THIS IS NOT
----------------
Neither file carries clinical content. An ICD-10 row is a code and an official
title; an ATC row is a code, an ingredient name, and a therapeutic class. So:

  - A catalogue entry reports `depth: "catalogue"` — code and title only.
  - If the same condition also has a curated record, the entry reports
    `depth: "curated"` and links to it.
  - The UI must never render a catalogue entry as though it were advice. The
    depth field exists so that this is checkable rather than remembered.

WHY THE FILES ARE VENDORED
--------------------------
Both are static public-domain references, not a live service. They are committed
because a serverless host has no writable disk to download into at request time,
and because a catalogue that changes silently underneath a clinician is worse
than one that is a year old and says so. `version` and `source` travel with every
response.

PROVENANCE
----------
  ICD-10: WHO International Statistical Classification of Diseases, 10th
          revision (2019), via StefanoTrv/simple_icd_10 (CC0-1.0).
  ATC:    FDA NDC Directory with ATC5/ATC4 and ingredients (2020-06-17),
          via fabkury/ndc_map. US Government work, no copyright.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

ICD_FILE = "icd10-catalog.json"
NAMES_FA_FILE = "icd10-names-fa.json"
DRUG_FILE = "drug-catalog.json"

ICD_SOURCE = {
    "title": "WHO ICD-10 (2019)",
    "licence": "CC0-1.0",
    "via": "StefanoTrv/simple_icd_10",
}
DRUG_SOURCE = {
    "title": "FDA NDC Directory with ATC5/ATC4 and ingredients",
    "version": "2020-06-17",
    "licence": "US Government work — no copyright",
    "via": "fabkury/ndc_map",
}


def _data_dir() -> Path:
    from app.core.config import settings

    configured = Path(settings.data_dir)
    if configured.is_absolute():
        return configured
    here = Path(__file__).resolve()
    for base in (here.parents[2], here.parents[3], Path.cwd()):
        candidate = (base / configured).resolve()
        if candidate.is_dir():
            return candidate
    return (here.parents[2] / configured).resolve()


# Persian names for conditions that people search for and that Wikidata did not
# label. Two kinds, deliberately not mixed:
#   * a synonym of an existing title (اسکیزوفرنی for روانگسیختگی)
#   * a title for a code that has none at all (زخم معده for K25)
# Every entry was written by hand; none is machine-translated. Coverage gained
# this way is counted separately from Wikidata coverage so the two never blur.
_PERSIAN_SYNONYMS: dict[str, list[str]] = {
    "F20": ["اسکیزوفرنی", "جنون جوانی"],
    "F20.0": ["اسکیزوفرنی پارانوئید"],
    "F25": ["اسکیزوفرنی"],
    "K25": ["زخم معده", "اولسر معده"],
    "K26": ["زخم اثنی عشر", "زخم دوازدهه"],
    "K27": ["زخم پپتیک", "زخم گوارشی"],
    "K21": ["ریفلاکس", "برگشت اسید", "سوزش سردل"],
    "K29": ["گاستریت", "ورم معده"],
    "K20": ["ازوفاژیت", "التهاب مری"],
    "I10": ["فشار خون", "فشار خون بالا", "پرفشاری خون"],
    "I11": ["بیماری قلبی ناشی از فشار خون"],
    "J45": ["آسم", "تنگی نفس آلرژیک"],
    "J15": ["ذات الریه"],
    "E11.9": ["دیابت نوع ۲"],
    "E03": ["کم کاری تیروئید"],
    "E05": ["پرکاری تیروئید"],
    "N20": ["سنگ کلیه", "سنگ کلیوی"],
    "C50": ["سرطان سینه"],
    "K70": ["سیروز"],
    "M54.5": ["کمردرد", "درد کمر"],
    "G43": ["میگرن"],
    "G40": ["صرع", "تشنج"],
    "B86": ["جرب", "گال"],
    "A09": ["اسهال", "گاستروانتریت"],
    "A91": ["تب دنگی"],
    "U07.1": ["کرونا", "کووید ۱۹", "کووید"],
    "U07.2": ["کرونا", "کووید ۱۹", "کووید"],
    "N39.0": ["عفونت ادراری", "سوزش ادرار"],
    "L20": ["اگزما"],
    "L70": ["جوش", "آکنه"],
}


class IcdCatalogue:
    """The complete ICD-10 index, with a code → row map built once."""

    def __init__(self, data: dict[str, Any], names_fa: dict[str, Any] | None = None):
        self.chapters: list[dict[str, Any]] = data.get("chapters", [])
        self.blocks: list[dict[str, Any]] = data.get("blocks", [])
        self.codes: list[dict[str, Any]] = data.get("codes", [])
        self._by_code = {c["code"]: c for c in self.codes}
        self._chapter_by_roman = {c["roman"]: c for c in self.chapters}

        # Persian titles are a partial overlay, never a translation of the whole
        # index — see import_wikidata_names_fa for why 9% is the ceiling here.
        # Kept separate from `codes` so that "does this code have a Persian name"
        # stays answerable, and so a missing name is visibly missing.
        self.names_fa: dict[str, str] = (names_fa or {}).get("names", {})
        self.names_fa_coverage: dict[str, Any] = (names_fa or {}).get("coverage", {})

        # A Persian title is one name for a disease. Patients use another, and
        # often several: Wikidata calls schizophrenia «روانگسیختگی», while every
        # Iranian says «اسکیزوفرنی». Synonyms are kept in their own map so that
        # a title stays a title — the display never silently shows a synonym as
        # if it were the label, but search finds both.
        self.synonyms_fa: dict[str, list[str]] = {}
        for code, words in _PERSIAN_SYNONYMS.items():
            self.synonyms_fa.setdefault(code, []).extend(words)

    # ------------------------------------------------------------------ read

    def code(self, icd: str) -> dict[str, Any] | None:
        return self._by_code.get(icd.strip().upper())

    def chapter(self, roman: str) -> dict[str, Any] | None:
        return self._chapter_by_roman.get(roman)

    def codes_in_chapter(self, roman: str) -> list[dict[str, Any]]:
        return [c for c in self.codes if c.get("chapter") == roman]

    def codes_in_block(self, block: str) -> list[dict[str, Any]]:
        return [c for c in self.codes if c.get("block") == block]

    def name_fa(self, icd: str) -> str | None:
        """The Persian title for a code, or None. Never a guess, never a fallback."""
        return self.names_fa.get(icd.strip().upper())

    def synonyms(self, icd: str) -> list[str]:
        """Other Persian names for a code, for search only."""
        return self.synonyms_fa.get(icd.strip().upper(), [])

    def block_for(self, icd: str) -> dict[str, Any] | None:
        row = self.code(icd)
        if not row or not row.get("block"):
            return None
        return next((b for b in self.blocks if b["code"] == row["block"]), None)

    @property
    def counts(self) -> dict[str, int]:
        return {
            "chapters": len(self.chapters),
            "blocks": len(self.blocks),
            "codes": len(self.codes),
            "codes_with_persian_title": len(self.names_fa),
        }


class DrugCatalogue:
    """The ATC drug index, keyed by ATC5 code and by ingredient name."""

    def __init__(self, data: dict[str, Any]):
        self.version = data.get("version", "")
        self.source = data.get("source", "")
        self.drugs: list[dict[str, Any]] = data.get("drugs", [])
        self._by_atc5 = {d["atc5"]: d for d in self.drugs}
        self._by_name: dict[str, list[dict[str, Any]]] = {}
        for d in self.drugs:
            for name in d.get("names", []):
                self._by_name.setdefault(name.lower(), []).append(d)

    # ------------------------------------------------------------------ read

    def atc(self, code: str) -> dict[str, Any] | None:
        return self._by_atc5.get(code.strip().upper())

    def by_name(self, name: str) -> list[dict[str, Any]]:
        return self._by_name.get(name.strip().lower(), [])

    def groups(self) -> list[dict[str, Any]]:
        """ATC4 therapeutic groups, with how many substances sit behind each."""
        seen: dict[str, dict[str, Any]] = {}
        for d in self.drugs:
            a4 = d.get("atc4") or ""
            if not a4:
                continue
            entry = seen.setdefault(
                a4,
                {
                    "atc4": a4,
                    "name": d.get("atc4_name") or "",
                    "letter": a4[0],
                    "substances": 0,
                },
            )
            entry["substances"] += 1
        return sorted(seen.values(), key=lambda x: x["atc4"])

    def in_group(self, atc4: str) -> list[dict[str, Any]]:
        return [d for d in self.drugs if d.get("atc4") == atc4.strip().upper()]

    @property
    def counts(self) -> dict[str, int]:
        return {
            "substances": len(self.drugs),
            "groups": len(self.groups()),
            "with_ddd": sum(1 for d in self.drugs if d.get("ddd")),
        }


@lru_cache(maxsize=1)
def _load_icd() -> IcdCatalogue:
    path = _data_dir() / ICD_FILE
    if not path.exists():
        return IcdCatalogue({})
    names_path = _data_dir() / NAMES_FA_FILE
    names = json.loads(names_path.read_text(encoding="utf-8")) if names_path.exists() else None
    return IcdCatalogue(json.loads(path.read_text(encoding="utf-8")), names)


@lru_cache(maxsize=1)
def _load_drugs() -> DrugCatalogue:
    path = _data_dir() / DRUG_FILE
    if not path.exists():
        return DrugCatalogue({})
    return DrugCatalogue(json.loads(path.read_text(encoding="utf-8")))


def get_icd_catalogue() -> IcdCatalogue:
    return _load_icd()


def get_drug_catalogue() -> DrugCatalogue:
    return _load_drugs()


def clear_cache() -> None:
    _load_icd.cache_clear()
    _load_drugs.cache_clear()


# ------------------------------------------------------- curated ↔ catalogue

# The curated records carry ICD-10-CM (US) codes; the catalogue is WHO ICD-10.
# They diverge at the fourth character — "I50.20" (systolic heart failure) is an
# American subdivision of WHO "I50" (heart failure). Rather than guess from the
# string, each curated record names the WHO stem it belongs to. A record without
# a listed stem falls back to its own code, which then simply will not link.
WHO_STEM: dict[str, str] = {
    "hfref": "I50",
    "hfpef": "I50",
    "af": "I48",
    "pulmonary-embolism": "I26",
    "long-qt": "I45",
    "takotsubo": "I51",
}


def who_code_for(slug: str, icd10: str) -> str:
    """The WHO ICD-10 code a curated record belongs to."""
    return WHO_STEM.get(slug, icd10)
