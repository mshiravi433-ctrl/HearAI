"""
Catalogue API: the complete ICD-10 and ATC indices.

These endpoints answer "does medicine contain X?" for the whole of medicine, but
they answer it about an index, not an explanation. Every response carries the
depth of what it returned, and the code paths never present a catalogue row as
advice.

Design decisions worth stating:

  - The curated corpus is joined onto the catalogue, not merged into it. A code
    that has a written record says so and links to it; a code that does not is
    still addressable and still honest about being a title and nothing more.
  - Listing is paginated with an explicit `total`, because 12,246 rows in one
    response is not a feature.
  - Search here is prefix/substring over codes and titles. It is deliberately
    separate from `/search`, which ranks across the curated collections; mixing
    an exact code lookup into a relevance ranking makes both worse.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.core.catalogue import (
    DRUG_SOURCE,
    ICD_SOURCE,
    get_drug_catalogue,
    get_icd_catalogue,
    who_code_for,
)
from app.core.knowledge import get_kb

router = APIRouter(prefix="/catalogue", tags=["catalogue"])

CATALOGUE_NOTE_EN = (
    "This is an index, not an explanation: a code and its official title. "
    "No symptoms, diagnostics or treatment are attached to it here. Conditions with a "
    "written record are marked depth='curated' and link to it."
)
CATALOGUE_NOTE_FA = (
    "این یک نمایه است، نه توضیح: یک کد و عنوان رسمی آن. هیچ علامت، تشخیص یا درمانی "
    "به آن پیوست نشده است. مواردی که پروندهٔ نوشته‌شده دارند با depth='curated' "
    "علامت خورده‌اند و به آن پیوند می‌دهند."
)


def _iran_status() -> dict[str, Any]:
    from app.core.iran_brands import get_iran_brands_atc

    return get_iran_brands_atc().status()


def _iran_brands(atc5: str) -> list[dict[str, Any]]:
    from app.core.iran_brands import get_iran_brands_atc

    return get_iran_brands_atc().for_atc5(atc5)


def _display_fa(icd, code: str) -> tuple[str | None, str]:
    """
    The Persian name to show, and where it came from.

    A Wikidata title wins. Without one, a hand-written synonym is shown — but the
    caller is told it is a synonym (`title_fa_source`), because a synonym is one
    common name for the condition, not the label a medical record would carry.
    """
    title = icd.name_fa(code)
    if title:
        return title, "wikidata"
    alias = icd.synonyms(code)
    if alias:
        return alias[0], "synonym"
    return None, "none"


def _iran_name_fa(atc5: str) -> str | None:
    from app.core.iran_brands import get_iran_brands_atc

    return get_iran_brands_atc().name_fa(atc5)


def _curated_for_code(kb, code: str) -> dict[str, Any] | None:
    """
    The written record a code belongs to, if any.

    A record is keyed on its own code (stemi = I21.0), but a reader arrives at the
    parent (I21, "Acute myocardial infarction") far more often than at the leaf.
    So a code matches a record when it is the record's code or a prefix of it —
    never the other way round, because a parent code must not claim one child's
    write-up while hiding its siblings.
    """
    for disease in kb.diseases:
        target = who_code_for(disease["slug"], disease.get("icd10", ""))
        if not target:
            continue
        if code == target or target.startswith(code + ".") or code == target:
            return disease
    return None


# --------------------------------------------------------------------- summary

@router.get("")
def catalogue_summary() -> dict[str, Any]:
    """How much of medicine this build can name, and how much of it it can explain."""
    icd = get_icd_catalogue()
    drugs = get_drug_catalogue()
    kb = get_kb()

    curated_codes = {
        who_code_for(d["slug"], d.get("icd10", "")) for d in kb.diseases
    }
    catalogue_codes = {c["code"] for c in icd.codes}
    linked = len(curated_codes & catalogue_codes)

    return {
        "diseases": {
            **icd.counts,
            "curated_records": len(kb.diseases),
            "curated_linked_to_catalogue": linked,
            "persian_titles": len(icd.names_fa),
            "persian_coverage": icd.names_fa_coverage,
            "source": ICD_SOURCE,
        },
        "drugs": {
            **drugs.counts,
            "curated_records": len(kb.drugs),
            "iran_brands": _iran_status(),
            "source": DRUG_SOURCE,
        },
        "depth_note_en": CATALOGUE_NOTE_EN,
        "depth_note_fa": CATALOGUE_NOTE_FA,
    }


# ---------------------------------------------------------------------- ICD-10

@router.get("/icd10/chapters")
def icd10_chapters() -> dict[str, Any]:
    """The 22 WHO chapters, each with its code blocks."""
    icd = get_icd_catalogue()
    out = []
    for chapter in icd.chapters:
        out.append(
            {
                **chapter,
                "codes": len(icd.codes_in_chapter(chapter["roman"])),
                "block_list": [b for b in icd.blocks if b["chapter"] == chapter["roman"]],
            }
        )
    return {
        "chapters": out,
        "total_codes": len(icd.codes),
        "source": ICD_SOURCE,
        "note_en": CATALOGUE_NOTE_EN,
        "note_fa": CATALOGUE_NOTE_FA,
    }


@router.get("/icd10/codes")
def icd10_codes(
    q: str | None = Query(default=None, max_length=120, description="Filter by code or title"),
    chapter: str | None = Query(default=None, description="Roman chapter numeral, e.g. IX"),
    block: str | None = Query(default=None, description="Block code, e.g. I20-I25"),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """
    Browse or filter the complete code set.

    `total` counts the filtered set, not the page, so a caller can tell "twelve
    thousand codes" from "twelve thousand and this is the first fifty".
    """
    icd = get_icd_catalogue()
    rows = icd.codes
    if chapter:
        rows = [c for c in rows if c.get("chapter", "").upper() == chapter.strip().upper()]
    if block:
        rows = [c for c in rows if c.get("block") == block.strip().upper()]
    if q:
        needle = q.strip().lower()
        rows = [
            c
            for c in rows
            if needle in c["code"].lower() or needle in c["title"].lower()
        ]

    page = rows[offset : offset + limit]
    kb = get_kb()

    items = []
    for row in page:
        record = _curated_for_code(kb, row["code"])
        items.append(
            {
                **row,
                "depth": "curated" if record else "catalogue",
                "curated_slug": record["slug"] if record else None,
                "curated_name_en": record["name_en"] if record else None,
                "curated_name_fa": record["name_fa"] if record else None,
            }
        )

    return {
        "items": items,
        "total": len(rows),
        "returned": len(items),
        "offset": offset,
        "source": ICD_SOURCE,
        "note_en": CATALOGUE_NOTE_EN,
        "note_fa": CATALOGUE_NOTE_FA,
    }


@router.get("/icd10/codes/{code}")
def icd10_code(code: str) -> dict[str, Any]:
    """One code: its title, its chapter and block, and any written record."""
    icd = get_icd_catalogue()
    row = icd.code(code)
    if row is None:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "icd_code_not_found",
                "code": code,
                "hint": "Codes are WHO ICD-10 (e.g. 'I21'). American ICD-10-CM "
                "subdivisions such as 'I21.09' may not exist in this index.",
            },
        )

    kb = get_kb()
    record = _curated_for_code(kb, row["code"])
    chapter = icd.chapter(row.get("chapter", ""))
    block = next((b for b in icd.blocks if b["code"] == row.get("block")), None)

    return {
        "code": row["code"],
        "title": row["title"],
        # Null when Wikidata has no Persian label for this code. The UI falls
        # back to the English title rather than inventing a translation.
        "title_fa": _display_fa(icd, row["code"])[0],
        # "wikidata" | "synonym" | "none" — so a hand-written name is never
        # mistaken for a sourced label.
        "title_fa_source": _display_fa(icd, row["code"])[1],
        # Other Persian names people search with (اسکیزوفرنی for روان‌گسیختگی).
        # Shown as aliases, never substituted for the title.
        "also_known_as_fa": icd.synonyms(row["code"]),
        "chapter": chapter,
        "block": block,
        "depth": "curated" if record else "catalogue",
        "curated": (
            {
                "slug": record["slug"],
                "name_en": record["name_en"],
                "name_fa": record["name_fa"],
                "href": f"/diseases/{record['slug']}",
            }
            if record
            else None
        ),
        "source": ICD_SOURCE,
        "note_en": CATALOGUE_NOTE_EN,
        "note_fa": CATALOGUE_NOTE_FA,
    }


# ------------------------------------------------------------------------ ATC

@router.get("/atc/groups")
def atc_groups() -> dict[str, Any]:
    """The 542 ATC4 therapeutic groups, with their substance counts."""
    drugs = get_drug_catalogue()
    return {
        "groups": drugs.groups(),
        "total": len(drugs.groups()),
        "source": DRUG_SOURCE,
        "note_en": CATALOGUE_NOTE_EN,
        "note_fa": CATALOGUE_NOTE_FA,
    }


@router.get("/atc/drugs")
def atc_drugs(
    q: str | None = Query(default=None, max_length=120, description="Filter by name or ATC code"),
    group: str | None = Query(default=None, description="ATC4 group, e.g. C09A"),
    letter: str | None = Query(default=None, max_length=1, description="ATC top letter, e.g. C"),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    drugs = get_drug_catalogue()
    rows = drugs.drugs
    if group:
        rows = [d for d in rows if d.get("atc4") == group.strip().upper()]
    if letter:
        rows = [d for d in rows if d["atc5"][:1] == letter.strip().upper()]
    if q:
        needle = q.strip().lower()
        rows = [
            d
            for d in rows
            if needle in d["atc5"].lower()
            or any(needle in n for n in d.get("names", []))
        ]

    page = rows[offset : offset + limit]
    kb = get_kb()
    curated = {d["slug"]: d for d in kb.drugs}

    items = []
    for row in page:
        record = curated.get(row["names"][0].replace(" ", "-")) if row.get("names") else None
        items.append(
            {
                **row,
                "name_fa": _iran_name_fa(row["atc5"]),
                "iran_brands": len(_iran_brands(row["atc5"])),
                "depth": "curated" if record else "catalogue",
                "curated_slug": record["slug"] if record else None,
                "curated_name_fa": record.get("name_fa") if record else None,
            }
        )

    return {
        "items": items,
        "total": len(rows),
        "returned": len(items),
        "offset": offset,
        "source": DRUG_SOURCE,
        "note_en": CATALOGUE_NOTE_EN,
        "note_fa": CATALOGUE_NOTE_FA,
    }


@router.get("/atc/drugs/{code}")
def atc_drug(code: str) -> dict[str, Any]:
    """One ATC5 substance: its name, its class, and its WHO daily dose if known."""
    drugs = get_drug_catalogue()
    row = drugs.atc(code)
    if row is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "atc_code_not_found", "code": code},
        )

    from app.core.iran_brands import get_iran_brands_atc

    iran_atc = get_iran_brands_atc()
    kb = get_kb()
    record = None
    for name in row.get("names", []):
        record = next(
            (
                d
                for d in kb.drugs
                if name in (d.get("generic_name") or "").lower()
                or (d.get("generic_name") or "").lower() in name
            ),
            None,
        )
        if record:
            break

    return {
        **row,
        "depth": "curated" if record else "catalogue",
        "curated": (
            {
                "slug": record["slug"],
                "name_fa": record.get("name_fa"),
                "href": f"/drugs/{record['slug']}",
            }
            if record
            else None
        ),
        # Persian generic name and Iranian trade names, keyed by ATC5 so they
        # exist for the whole catalogue and not only for the 81 written pages.
        "name_fa": iran_atc.name_fa(row["atc5"]),
        "iran_brands": iran_atc.for_atc5(row["atc5"]),
        "iran_brands_note_en": (
            "Trade names registered in Iran for this substance, as printed by the "
            "Iranian source. A brand may appear under more than one ATC code when it "
            "is sold in both a plain and a combined form."
        ),
        "iran_brands_note_fa": (
            "نام‌های تجاری ثبت‌شده در ایران برای این ماده، همان‌گونه که منبع ایرانی "
            "چاپ کرده است. یک برند ممکن است زیر بیش از یک کد ATC بیاید، چون هم شکل "
            "خالص و هم ترکیبی‌اش عرضه می‌شود."
        ),
        "ddd_note_en": (
            "A defined daily dose is a statistical unit for drug-utilisation "
            "research. It is not a recommended dose for any patient."
        ),
        "ddd_note_fa": (
            "دوز روزانهٔ تعریفشده یک واحد آماری برای پژوهش مصرف داروست، "
            "نه دوز توصیه‌شده برای هیچ بیمار."
        ),
        "source": DRUG_SOURCE,
        "note_en": CATALOGUE_NOTE_EN,
        "note_fa": CATALOGUE_NOTE_FA,
    }
