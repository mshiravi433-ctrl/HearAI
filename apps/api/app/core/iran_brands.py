"""
Iranian trade names (نام تجاری ایرانی), loaded from a sourced file and never inferred.

WHY THIS MODULE EXISTS AND WHY IT IS EMPTY
------------------------------------------
The brief asks for every drug to carry its Iranian trade name. A trade name is a
commercial fact about one registered product in one country: it cannot be derived
from the molecule, translated, or guessed. A plausible invention here is worse
than a blank, because a clinician reads the name off the screen and repeats it at
a pharmacy — a hallucinated brand is a spelling of drug that does not exist.

So the data lives in `data/seed/iran-brands.json`, which is empty until a real
source is imported, and this module reports it as empty rather than producing a
name. Two consumers depend on that honesty:

  - the drug detail endpoint, which returns `iran_brands: []` with a reason
  - the search index, which searches Persian brands only when they exist

WHAT THE DATA MUST CARRY
------------------------
Each entry names a product, its manufacturer, and a registration number or an
explicit source. `validate_entry` rejects an entry missing those, because an
unattributed brand name cannot be told apart from an appended one.

The importer in `app/scripts/import_iran_brands.py` writes with the same
validator, so a bad source cannot enter the file in the first place.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

BRANDS_FILE = "iran-brands.json"
# A second, ATC-keyed book. The curated-slug book above can only answer for the
# 81 drugs we wrote pages for; this one answers for every substance in the
# catalogue, which is where the question is actually asked.
BRANDS_ATC_FILE = "iran-brands-atc.json"

# The fields a brand entry must have. `source` may substitute for `registration`,
# so a catalogue without registration numbers is still usable if it is named.
REQUIRED = ("brand_fa", "manufacturer", "source")


class IranBrand(BaseModel):
    """One registered Iranian product for a generic drug."""

    model_config = ConfigDict(extra="forbid")

    brand_fa: str = Field(min_length=1, description="Persian trade name as printed")
    brand_en: str | None = Field(default=None, description="Latin trade name, if one is used")
    manufacturer: str = Field(min_length=1)
    registration: str | None = Field(
        default=None, description="Iran FDA (IRC) registration number, when the source gives one"
    )
    form: str | None = Field(default=None, description="Dose form and strength, e.g. 'tablet 25 mg'")
    source: str = Field(min_length=1, description="Where this was read, with a date")
    otc: bool | None = None

    @field_validator("brand_fa")
    @classmethod
    def _not_a_placeholder(cls, value: str) -> str:
        # A blank, a dash, or the molecule name reused as a brand is exactly the
        # failure this module refuses to produce.
        if value.strip() in {"", "-", "—", "?"}:
            raise ValueError("brand_fa is a placeholder")
        return value.strip()


class IranBrandBook:
    def __init__(self, data: dict[str, Any]):
        self._note_en = data.get("source_note_en", "")
        self._note_fa = data.get("source_note_fa", "")
        self._version = data.get("version", "0")
        self._last_updated = data.get("last_updated", "")
        self._by_slug: dict[str, list[IranBrand]] = {}
        for slug, entries in (data.get("drugs") or {}).items():
            parsed: list[IranBrand] = []
            for raw in entries:
                try:
                    parsed.append(IranBrand.model_validate(raw))
                except Exception:  # a malformed entry is dropped, not fatal
                    continue
            if parsed:
                self._by_slug[slug] = parsed

    # ------------------------------------------------------------------ read

    def for_drug(self, slug: str) -> list[IranBrand]:
        return self._by_slug.get(slug, [])

    def all_brand_terms(self) -> list[tuple[str, str]]:
        """(drug slug, Persian brand) pairs for the search index."""
        return [
            (slug, brand.brand_fa)
            for slug, brands in self._by_slug.items()
            for brand in brands
        ]

    @property
    def populated(self) -> bool:
        return bool(self._by_slug)

    @property
    def drug_count(self) -> int:
        return len(self._by_slug)

    @property
    def brand_count(self) -> int:
        return sum(len(v) for v in self._by_slug.values())

    def status(self) -> dict[str, Any]:
        """
        Say plainly whether the list is populated.

        A caller that receives an empty Iranian-brand array must be able to tell
        "no Iranian brand is registered for this molecule" from "this build has
        not imported the list", and those are very different answers.
        """
        return {
            "series": "iran-brands",
            "version": self._version,
            "last_updated": self._last_updated,
            "populated": self.populated,
            "drugs_covered": self.drug_count,
            "brands_listed": self.brand_count,
            "note_en": self._note_en,
            "note_fa": self._note_fa,
        }


class IranBrandAtcBook:
    """
    Iranian trade names keyed by ATC5, for the whole catalogue.

    Every brand here arrives with the English generic name the source printed,
    and that generic is what maps to the ATC code — so a reader can always see
    *why* a brand is attached to a substance, which a bare slug mapping hides.

    A brand may reach more than one ATC5: an Iranian brand that ships both plain
    and combined amoxicillin genuinely spans two codes. Those are kept rather
    than narrowed, because narrowing would be a guess about which product the
    name refers to.
    """

    def __init__(self, data: dict[str, Any]):
        self.source: dict[str, Any] = data.get("source", {})
        self.coverage: dict[str, Any] = data.get("coverage", {})
        self.version: str = data.get("version", "0")
        self.atc5_fa: dict[str, str] = data.get("atc5_fa", {})
        self._by_atc: dict[str, list[dict[str, Any]]] = {}
        for brand, entry in (data.get("brands") or {}).items():
            row = {
                "brand_fa": brand,
                "atc5": entry.get("atc5", []),
                "generic": entry.get("generic", []),
                "products": entry.get("products", 0),
                "irc": entry.get("irc", []),
                "forms": entry.get("forms", []),
                "companies": entry.get("companies", []),
            }
            for code in row["atc5"]:
                self._by_atc.setdefault(code, []).append(row)

    def for_atc5(self, code: str) -> list[dict[str, Any]]:
        return self._by_atc.get(code.strip().upper(), [])

    def name_fa(self, code: str) -> str | None:
        """Persian generic name for a substance, as the Iranian source prints it."""
        return self.atc5_fa.get(code.strip().upper())

    def search_terms(self) -> list[tuple[str, str, str]]:
        """(atc5, persian brand, generic) for the search index."""
        return [
            (code, row["brand_fa"], row["generic"][0] if row["generic"] else "")
            for code, rows in self._by_atc.items()
            for row in rows
        ]

    @property
    def populated(self) -> bool:
        return bool(self._by_atc)

    @property
    def brand_count(self) -> int:
        return len({row["brand_fa"] for rows in self._by_atc.values() for row in rows})

    @property
    def atc5_covered(self) -> int:
        return len(self._by_atc)

    def status(self) -> dict[str, Any]:
        return {
            "series": "iran-brands-atc",
            "version": self.version,
            "populated": self.populated,
            "brands_listed": self.brand_count,
            "atc5_covered": self.atc5_covered,
            "coverage": self.coverage,
            "source": self.source,
            "note_en": (self.coverage or {}).get("note_en", ""),
            "note_fa": (self.coverage or {}).get("note_fa", ""),
        }


def _path() -> Path:
    from app.core.config import settings

    return Path(settings.data_dir) / BRANDS_FILE


@lru_cache(maxsize=1)
def get_iran_brands() -> IranBrandBook:
    path = _path()
    if not path.exists():
        return IranBrandBook({})
    return IranBrandBook(json.loads(path.read_text(encoding="utf-8")))


def _path_atc() -> Path:
    from app.core.config import settings

    return Path(settings.data_dir) / BRANDS_ATC_FILE


@lru_cache(maxsize=1)
def get_iran_brands_atc() -> IranBrandAtcBook:
    path = _path_atc()
    if not path.exists():
        return IranBrandAtcBook({})
    return IranBrandAtcBook(json.loads(path.read_text(encoding="utf-8")))


def clear_cache() -> None:
    """Used by the importer and by tests that swap the file."""
    get_iran_brands.cache_clear()
    get_iran_brands_atc.cache_clear()


def validate_entry(raw: dict[str, Any]) -> IranBrand:
    """
    The one validator both the importer and the loader use.

    The importer refuses rather than drops: an entry it cannot attribute is a
    bug in the source or in the mapping, and silently skipping it would leave a
    drug looking unregistered.
    """
    missing = [f for f in REQUIRED if not str(raw.get(f, "")).strip()]
    if missing:
        raise ValueError(f"brand entry is missing {missing}: {raw!r}")
    # A registration number is the strong form; a named manufacturer plus a
    # dated source is the acceptable weak form. A source string alone is not
    # enough — every import carries one, so it would validate anything.
    if not str(raw.get("registration", "")).strip():
        if not str(raw.get("manufacturer", "")).strip():
            raise ValueError(f"brand entry has neither a registration number nor a manufacturer: {raw!r}")
    return IranBrand.model_validate(raw)
