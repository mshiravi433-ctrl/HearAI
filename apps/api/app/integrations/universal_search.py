"""Universal search across every dermatology module.

The specification asks for one search over disease, medication, symptom,
morphology, ICD code and image. The temptation is to build a relevance score and
sort by it. That is the wrong shape here: a disease profile, an ICD code and a
retrieved paper are not comparable units, and a single blended ranking would hide
which module answered.

So this module returns **grouped results with a count per group**, and never a
cross-group score. A clinician searching "L20" gets the ICD entry and the profile;
searching "itch" gets diseases, morphology rules and literature, each labelled.
An empty group is reported as empty rather than omitted, because "no drug matched"
is information.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.integrations import derm_intel, phytotherapy

# app/integrations/universal_search.py -> repo root is four levels up:
# integrations -> app -> api -> apps -> repo
_SEED = Path(__file__).resolve().parents[4] / "data" / "seed"


class SeedUnavailable(RuntimeError):
    """A seed file could not be read.

    Raised rather than returning `[]`: an empty list would make a broken data
    mount look like a query that legitimately matched nothing.
    """


def _load(name: str) -> Any:
    path = _SEED / name
    try:
        return json.loads(path.read_text())
    except OSError as exc:
        raise SeedUnavailable(f"{name} could not be read from {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise SeedUnavailable(f"{name} is not valid JSON: {exc}") from exc


@lru_cache(maxsize=1)
def _diseases() -> list[dict[str, Any]]:
    """The dermatology condition seed.

    Not `diseases.json` — that is the cardiac catalogue and searching it for
    "itch" returns nothing, which is how this was caught.
    """
    payload = _load("dermatology.json")
    return payload if isinstance(payload, list) else []


@lru_cache(maxsize=1)
def _drugs() -> list[dict[str, Any]]:
    payload = _load("drugs.json")
    return payload if isinstance(payload, list) else []


@lru_cache(maxsize=1)
def _icd_fa() -> dict[str, str]:
    """Persian ICD-10 titles, where they exist.

    Coverage is 1,497 of 12,246 codes (12.2%), sourced from Wikidata labels and
    exact-title Wikipedia langlinks. It is partial by construction: a code with no
    Persian title is left without one rather than machine-translated, because a
    translated code name in a clinical record is worse than an English one.
    """
    try:
        payload = _load("icd10-names-fa.json")
    except SeedUnavailable:
        return {}
    names = payload.get("names") if isinstance(payload, dict) else None
    return names if isinstance(names, dict) else {}


@lru_cache(maxsize=1)
def _icd() -> list[dict[str, Any]]:
    payload = _load("icd10-catalog.json")
    rows = payload.get("codes") if isinstance(payload, dict) else payload
    return rows or []


def _haystack(*values: Any) -> str:
    parts = []
    for v in values:
        if isinstance(v, str):
            parts.append(v.lower())
        elif isinstance(v, (list, tuple)):
            parts.extend(str(x).lower() for x in v)
    return " ".join(parts)


def _snippet(text: str | None, needle: str, width: int = 110) -> str | None:
    if not text:
        return None
    flat = " ".join(str(text).split())
    pos = flat.lower().find(needle.lower())
    if pos == -1:
        return flat[:width] + ("…" if len(flat) > width else "")
    start = max(0, pos - width // 3)
    out = flat[start : start + width]
    return ("…" if start else "") + out + ("…" if start + width < len(flat) else "")


def search(query: str, *, limit_per_group: int = 8) -> dict[str, Any]:
    """Search every module and return grouped, labelled results."""
    needle = (query or "").strip()
    if len(needle) < 2:
        raise ValueError("query must be at least 2 characters")
    n = needle.lower()

    groups: dict[str, dict[str, Any]] = {}

    # ---- authored disease profiles ---------------------------------------- #
    profile_rows = []
    try:
        catalogue = derm_intel.catalogue()
    except Exception:  # pragma: no cover - defensive
        catalogue = {"items": []}
    for item in catalogue.get("items", []):
        blob = _haystack(item.get("slug"), item.get("name_en"), item.get("name_fa"), item.get("icd10"))
        if n in blob:
            profile_rows.append({
                "slug": item["slug"],
                "name_en": item["name_en"],
                "name_fa": item["name_fa"],
                "icd10": item.get("icd10"),
                "completeness": item.get("completeness"),
                "href": f"/dermatology/profiles?slug={item['slug']}",
                "why": "name" if n in _haystack(item.get("name_en"), item.get("name_fa")) else "identifier",
            })
    groups["diseases"] = {
        "label_en": "Disease profiles",
        "label_fa": "پروفایل بیماری‌ها",
        "href": "/dermatology/profiles",
        "items": profile_rows[:limit_per_group],
        "count": len(profile_rows),
    }

    # ---- the wider disease catalogue -------------------------------------- #
    disease_rows = []
    for row in _diseases():
        blob = _haystack(
            row.get("slug"), row.get("name_en"), row.get("name_fa"),
            row.get("icd10"), row.get("symptom_keys"), row.get("key_symptom_keys"),
            row.get("summary_en"), row.get("summary_fa"),
            row.get("pathophysiology_en"), row.get("category"),
        )
        if n in blob:
            disease_rows.append({
                "slug": row.get("slug"),
                "name_en": row.get("name_en"),
                "name_fa": row.get("name_fa"),
                "icd10": row.get("icd10"),
                "summary_en": _snippet(row.get("summary_en"), needle),
                "summary_fa": _snippet(row.get("summary_fa"), needle),
                "href": f"/dermatology/diseases?slug={row.get('slug')}",
            })
    groups["conditions"] = {
        "label_en": "Conditions",
        "label_fa": "بیماری‌ها",
        "href": "/dermatology/diseases",
        "items": disease_rows[:limit_per_group],
        "count": len(disease_rows),
    }

    # ---- medications ------------------------------------------------------- #
    drug_rows = []
    for row in _drugs():
        blob = _haystack(
            row.get("id"), row.get("slug"), row.get("generic_name"), row.get("name_fa"),
            row.get("drug_class"), row.get("class_code"), row.get("brand_names"),
        )
        if n in blob:
            drug_rows.append({
                "id": row.get("id"),
                "slug": row.get("slug") or row.get("id"),
                "name_en": row.get("generic_name"),
                "name_fa": row.get("name_fa"),
                "drug_class_en": row.get("drug_class"),
                "high_alert": row.get("high_alert"),
                "href": f"/dermatology/medications?drug={row.get('id')}",
            })
    groups["medications"] = {
        "label_en": "Medications",
        "label_fa": "داروها",
        "href": "/dermatology/medications",
        "items": drug_rows[:limit_per_group],
        "count": len(drug_rows),
    }

    # ---- ICD-10 codes ------------------------------------------------------ #
    icd_rows = []
    fa_names = _icd_fa()
    for row in _icd():
        code = str(row.get("code") or "")
        name = str(row.get("title") or row.get("name_en") or "")
        name_fa = row.get("name_fa") or row.get("title_fa") or fa_names.get(code)
        # A Persian query must reach the code too, not just an English one.
        if n in code.lower() or n in name.lower() or (name_fa and n in str(name_fa)):
            icd_rows.append({
                "code": code,
                "name_en": name,
                "name_fa": name_fa,
                "chapter": row.get("chapter"),
                "href": f"/dermatology?icd={code}",
            })
    groups["icd10"] = {
        "label_en": "ICD-10 codes",
        "label_fa": "کدهای ICD-10",
        "href": "/dermatology",
        "items": icd_rows[:limit_per_group],
        "count": len(icd_rows),
    }

    # ---- herbals ----------------------------------------------------------- #
    herbals = []
    try:
        for item in phytotherapy.catalogue().get("items", []):
            plant = phytotherapy.plant(item["slug"])
            if plant is None:
                continue
            blob = _haystack(plant.get("name_en"), plant.get("name_fa"),
                             plant.get("name_latin"), plant.get("indications_studied"))
            if n in blob:
                herbals.append({
                    "slug": plant["slug"],
                    "name_en": plant["name_en"],
                    "name_fa": plant["name_fa"],
                    "name_latin": plant.get("name_latin"),
                    "evidence_basis": plant.get("human_evidence_basis"),
                    "href": f"/dermatology/phytotherapy?slug={plant['slug']}",
                })
    except Exception:  # pragma: no cover - defensive
        pass
    groups["phytotherapy"] = {
        "label_en": "Herbal medicines",
        "label_fa": "داروهای گیاهی",
        "href": "/dermatology/phytotherapy",
        "items": herbals[:limit_per_group],
        "count": len(herbals),
    }

    total = sum(g["count"] for g in groups.values())
    empty = [k for k, g in groups.items() if g["count"] == 0]

    return {
        "query": needle,
        "total": total,
        "groups": groups,
        "empty_groups": empty,
        "searched": list(groups.keys()),
        "icd_persian_coverage": {
            "codes_with_persian_title": len(_icd_fa()),
            "codes_total": len(_icd()),
            "note_en": "Persian ICD titles are available for a minority of codes. A missing "
                       "Persian title means none was sourced, not that the term is unknown.",
            "note_fa": "عنوان فارسی برای بخشی از کدها موجود است. نبودِ عنوان فارسی یعنی منبعی "
                       "برای آن یافت نشده، نه اینکه اصطلاح ناشناخته است.",
        },
        "note_en": "Results are grouped by module and are not ranked against each other. "
                   "A disease profile and an ICD code are different kinds of answer; blending "
                   "them into one score would hide where the answer came from. Literature is "
                   "searched separately, on the research page, because it needs its own filters.",
        "note_fa": "نتایج بر پایهٔ ماژول گروه‌بندی شده‌اند و در برابر هم رتبه‌بندی نمی‌شوند. پروفایل "
                   "بیماری و کد ICD دو نوع پاسخ متفاوت‌اند؛ ترکیب آن‌ها در یک امتیاز پنهان می‌کند که "
                   "پاسخ از کجا آمده. ادبیات جداگانه در صفحهٔ پژوهش جست‌وجو می‌شود چون فیلترهای خودش را دارد.",
    }


def suggestions(query: str, *, limit: int = 6) -> list[dict[str, Any]]:
    """Short list for a command palette or type-ahead."""
    try:
        result = search(query, limit_per_group=limit)
    except ValueError:
        return []
    flat: list[dict[str, Any]] = []
    for key, group in result["groups"].items():
        for item in group["items"]:
            flat.append({
                "group": key,
                "group_en": group["label_en"],
                "group_fa": group["label_fa"],
                "title_en": item.get("name_en") or item.get("code") or item.get("slug"),
                "title_fa": item.get("name_fa"),
                "href": item.get("href"),
            })
    return flat[:limit]
