"""Side-by-side comparison of conditions and medications.

Comparison is where a knowledge base most easily lies, because a table invites
the reader to read across a row and conclude "A and B differ" when one of the
cells is simply unfilled. Every comparison here therefore reports, per row, how
many of the compared subjects actually answered — and a row where only one
answered is marked `not_comparable` rather than rendered as a difference.

The output is deliberately wide-of-a-single-score: no "similarity index". Two
conditions differ in ways that cannot be collapsed into a number.
"""

from __future__ import annotations

from typing import Any

from app.integrations import derm_intel

MAX_SUBJECTS = 4


def _profile(slug: str) -> dict[str, Any] | None:
    try:
        return derm_intel.profile(slug)
    except KeyError:
        return None


def _first_claim(section: Any) -> dict[str, Any] | None:
    if isinstance(section, list) and section:
        row = section[0]
        if isinstance(row, dict):
            return row
    if isinstance(section, dict):
        return section
    return None


def compare_conditions(slugs: list[str]) -> dict[str, Any]:
    """Compare up to four conditions across the schema rows that both filled."""
    slugs = [s for s in (slugs or []) if s]
    if len(slugs) < 2:
        raise ValueError("compare at least two conditions")
    if len(slugs) > MAX_SUBJECTS:
        raise ValueError(f"compare at most {MAX_SUBJECTS} conditions at once")

    profiles: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    for slug in slugs:
        p = _profile(slug)
        if p is None or not p.get("authored"):
            missing.append(slug)
            continue
        profiles[slug] = p

    if len(profiles) < 2:
        raise ValueError(
            "fewer than two of the requested conditions have an authored profile; "
            f"unavailable: {', '.join(missing) or 'none'}"
        )

    present = list(profiles)

    # The rows worth comparing: every schema field at least one profile filled.
    section_keys: set[str] = set()
    for p in profiles.values():
        section_keys.update((p.get("sections") or {}).keys())

    rows: list[dict[str, Any]] = []
    for section in sorted(section_keys):
        field_rows: list[dict[str, Any]] = []
        field_names: set[str] = set()
        for p in profiles.values():
            body = (p.get("sections") or {}).get(section)
            if isinstance(body, dict):
                field_names.update(body.keys())

        for field in sorted(field_names):
            cells: dict[str, Any] = {}
            answered = 0
            for slug in present:
                body = (profiles[slug].get("sections") or {}).get(section)
                value = body.get(field) if isinstance(body, dict) else None
                claim = _first_claim(value)
                text = None
                source = None
                if claim:
                    text = claim.get("text_en")
                    source = claim.get("source")
                cells[slug] = {"text": text, "source": source, "answered": bool(text)}
                if text:
                    answered += 1
            if answered == 0:
                continue
            field_rows.append({
                "field": field,
                "cells": cells,
                "answered_by": answered,
                "of": len(present),
                "comparable": answered == len(present),
            })

        if field_rows:
            rows.append({"section": section, "rows": field_rows})

    incomplete = sum(1 for block in rows for r in block["rows"] if not r["comparable"])

    return {
        "subjects": [
            {
                "slug": slug,
                "name_en": (profiles[slug].get("sections", {}).get("identity") or {}).get("name_en", slug),
                "name_fa": (profiles[slug].get("sections", {}).get("identity") or {}).get("name_fa", slug),
                "completeness": profiles[slug]["audit"]["completeness"],
                "declared_gaps": profiles[slug]["audit"]["declared_gaps"],
            }
            for slug in present
        ],
        "unavailable": missing,
        "rows": rows,
        "stats": {
            "sections_compared": len(rows),
            "rows_compared": sum(len(b["rows"]) for b in rows),
            "rows_not_comparable": incomplete,
        },
        "rule_en": "A row only reads as a difference when every compared condition answered it. "
                   "Rows where only one answered are marked, because an empty cell is missing "
                   "data, not a clinical distinction.",
        "rule_fa": "یک ردیف تنها زمانی تفاوت خوانده می‌شود که همهٔ بیماری‌های مقایسه‌شده به آن پاسخ "
                   "داده باشند. ردیف‌هایی که تنها یکی پاسخ داده علامت می‌خورند، چون خانهٔ خالی "
                   "دادهٔ غایب است، نه تفاوت بالینی.",
    }


def compare_medications(ids: list[str]) -> dict[str, Any]:
    """Compare drugs on the fields the drug seed actually holds."""
    from app.integrations import universal_search as us

    ids = [str(i) for i in (ids or []) if i]
    if len(ids) < 2:
        raise ValueError("compare at least two medications")
    if len(ids) > MAX_SUBJECTS:
        raise ValueError(f"compare at most {MAX_SUBJECTS} medications at once")

    catalogue = {str(d.get("id")): d for d in us._drugs()}
    found = {i: catalogue[i] for i in ids if i in catalogue}
    missing = [i for i in ids if i not in catalogue]
    if len(found) < 2:
        raise ValueError(f"fewer than two medications found; missing: {', '.join(missing) or 'none'}")

    FIELDS = [
        ("generic_name", "drug name", "نام دارو"),
        ("drug_class", "class", "گروه"),
        ("class_code", "class code", "کد گروه"),
        ("adult_dosage_en", "adult dose (as sourced)", "دوز بزرگسال (به‌همان‌صورت منبع)"),
        ("pediatric_dosage", "paediatric dose (as sourced)", "دوز کودکان (به‌همان‌صورت منبع)"),
        ("pregnancy_risk", "pregnancy (as sourced)", "بارداری (به‌همان‌صورت منبع)"),
        ("hepatic_adjustment", "hepatic adjustment", "تنظیم کبدی"),
        ("contraindications", "contraindications", "موارد منع"),
        ("monitoring", "monitoring", "پایش"),
        ("high_alert", "high alert", "پرخطر"),
        ("otc", "over the counter", "بدون نسخه"),
        ("brand_names", "brands", "نام‌های تجاری"),
    ]

    rows = []
    for key, en, fa in FIELDS:
        cells = {}
        answered = 0
        for ident, drug in found.items():
            value = drug.get(key)
            if isinstance(value, list):
                value = "; ".join(str(v) for v in value if v) or None
            ok = value not in (None, "", [])
            cells[ident] = {"value": value if ok else None, "answered": ok}
            if ok:
                answered += 1
        rows.append({
            "field": key,
            "label_en": en,
            "label_fa": fa,
            "cells": cells,
            "answered_by": answered,
            "of": len(found),
            "comparable": answered == len(found),
        })

    return {
        "subjects": [
            {
                "id": ident,
                "name_en": drug.get("generic_name"),
                "name_fa": drug.get("name_fa"),
                "drug_class": drug.get("drug_class"),
                "high_alert": drug.get("high_alert"),
            }
            for ident, drug in found.items()
        ],
        "unavailable": missing,
        "rows": rows,
        "stats": {
            "rows_compared": len(rows),
            "rows_not_comparable": sum(1 for r in rows if not r["comparable"]),
        },
        "rule_en": "Paediatric and pregnancy values are shown exactly as the source records them. "
                   "Where the source is silent the cell is empty and the row is marked, rather than "
                   "filled by extrapolation from the adult value.",
        "rule_fa": "مقادیر کودکان و بارداری دقیقاً همان‌گونه که منبع ثبت کرده نمایش داده می‌شوند. "
                   "جایی که منبع ساکت است خانه خالی می‌ماند و ردیف علامت می‌خورد، نه آنکه با "
                   "تعمیم از مقدار بزرگسال پر شود.",
    }
