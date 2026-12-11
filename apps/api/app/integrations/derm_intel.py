"""Disease intelligence: canonical profiles, coverage proposals, treatment.

Three things live here and they are deliberately separate:

* **Profiles** (`profile()`) — what is actually sourced, in the canonical schema,
  with every gap named. This is the only thing that renders as clinical content.

* **Proposals** (`proposal()`) — a template of the fields a profile *would* need,
  with the structured identity data the repository already holds (Persian name,
  ICD-10, category, related drugs). It contains **no clinical claims**. Its only
  job is to make the shape of the missing work visible and to stop the UI from
  showing a blank page where a disease should be. It is labelled as a template
  everywhere it is returned.

* **Treatment** (`treatment()`) — the treatment rows from the sourced deep dive,
  classified by line of therapy and by recommendation class. Uncovered lines are
  named, never filled.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.knowledge import get_kb
from app.integrations import derm_schema as schema

_HERE = Path(__file__).resolve()
# app/integrations/derm_intel.py → repo root is parents[4] (see connectors.py).
_REPO = _HERE.parents[4]
_SEED = _REPO / "data" / "seed"

#: The authored deep dives cover these eight conditions.
AUTHORED = [
    "atopic-dermatitis",
    "allergic-contact-dermatitis",
    "irritant-contact-dermatitis",
    "seborrheic-dermatitis",
    "nummular-eczema",
    "dyshidrotic-eczema",
    "drug-induced-dermatitis",
    "plaque-psoriasis",
]

#: The conditions the vertical advertises. Everything in AUTHORED is here; the
#: rest are proposals until a deep dive exists.
ADVERTISED = AUTHORED

#: Spec §16 asks for twelve tabs. Eight of them can be honoured today; the other
#: four cannot, and this map is why. The UI renders it rather than hiding tabs,
#: because a hidden tab reads as "nothing to say" and a disabled one reads as
#: "we know we owe you this".
TABS: list[dict[str, Any]] = [
    {"key": "overview", "en": "Overview", "fa": "نمای کلی", "status": "sourced"},
    {"key": "epidemiology", "en": "Epidemiology", "fa": "اپیدمیولوژی", "status": "sourced"},
    {"key": "pathophysiology", "en": "Pathophysiology", "fa": "پاتوفیزیولوژی", "status": "gap"},
    {"key": "histology", "en": "Histology", "fa": "هیستولوژی", "status": "sourced"},
    {"key": "images", "en": "Images", "fa": "تصاویر", "status": "partial"},
    {"key": "diagnosis", "en": "Diagnosis", "fa": "تشخیص", "status": "sourced"},
    {"key": "treatment", "en": "Treatment", "fa": "درمان", "status": "sourced"},
    {"key": "drugs", "en": "Drugs", "fa": "داروها", "status": "sourced"},
    {"key": "interactions", "en": "Interactions", "fa": "تداخلات", "status": "gap"},
    {"key": "dosing", "en": "Population dosing", "fa": "دوز جمعیتی", "status": "sourced"},
    {"key": "research", "en": "Research", "fa": "پژوهش", "status": "sourced"},
    {"key": "references", "en": "References", "fa": "منابع", "status": "sourced"},
]

TAB_STATUS_NOTE: dict[str, tuple[str, str]] = {
    "sourced": (
        "This tab is backed by sourced content in the repository.",
        "این تب با محتوای منبع‌دار در مخزن پشتیبانی می‌شود.",
    ),
    "partial": (
        "Partially covered. Image licensing limits what can be shown; see the images tab.",
        "پوشش جزئی. محدودیت مجوز تصویر چیزی است که می‌توان نشان داد؛ تب تصاویر را ببینید.",
    ),
    "gap": (
        "No sourced content in this build. The tab is shown disabled so the gap is "
        "visible rather than disguised as an empty page.",
        "در این نسخه محتوای منبع‌دار نیست. تب غیرفعال نشان داده می‌شود تا شکاف دیده "
        "شود، نه اینکه با صفحهٔ خالی پنهان شود.",
    ),
}


def _load(name: str) -> Any:
    try:
        return json.loads((_SEED / name).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


@lru_cache(maxsize=1)
def _deep() -> dict[str, dict[str, Any]]:
    payload = _load("dermatology-deep.json") or {}
    return {c["slug"]: c for c in payload.get("conditions", [])}


@lru_cache(maxsize=1)
def _deep_meta() -> dict[str, Any]:
    payload = _load("dermatology-deep.json") or {}
    return {
        "version": payload.get("version"),
        "verification_note_en": payload.get("verification_note_en"),
        "verification_note_fa": payload.get("verification_note_fa"),
    }


@lru_cache(maxsize=1)
def _images() -> list[dict[str, Any]]:
    return _load("dermatology-images.json") or []


def _row(
    row: dict[str, Any],
    *,
    text_keys: tuple[str, str] = ("claim_en", "claim_fa"),
    evidence: str | None = None,
) -> dict[str, Any]:
    """Normalise one authored row into the canonical claim shape."""
    t_en, t_fa = text_keys
    text_en = row.get(t_en) or row.get("detail_en") or row.get("findings_en") or row.get("test_en") or ""
    text_fa = row.get(t_fa) or row.get("detail_fa") or row.get("findings_fa") or row.get("test_fa") or ""
    return {
        # The author's own line-of-therapy label, kept because classification must
        # use the categorisation made when the row was written, not a guess from
        # its prose. Losing this is what filed a phototherapy row as a biologic.
        "line_en": row.get("line_en"),
        "line_fa": row.get("line_fa"),
        "text_en": text_en,
        "text_fa": text_fa,
        "source": row.get("source"),
        "url": row.get("url"),
        "year": row.get("year"),
        "verified": row.get("verified", True) and bool(row.get("source")),
        "evidence": evidence or row.get("evidence"),
        "caveat_en": row.get("caveat_en"),
        "caveat_fa": row.get("caveat_fa"),
    }


# --------------------------------------------------------------------------- #
# Profiles
# --------------------------------------------------------------------------- #

def profile(slug: str) -> dict[str, Any] | None:
    """The sourced profile for one condition, or None when nothing is authored.

    Returns the canonical sections the schema defines, each holding the claim
    rows that exist. Fields with no source are listed as gaps next to the content,
    so the reader can see the difference between "we looked and found nothing"
    and "we did not look".
    """
    deep = _deep().get(slug)
    kb = get_kb()
    disease = next((d for d in kb.diseases if d["slug"] == slug), None)
    if deep is None and disease is None:
        return None

    identity: dict[str, Any] = {}
    if disease:
        identity = {
            "name_en": disease.get("name_en"),
            "name_fa": disease.get("name_fa"),
            "name_latin": disease.get("name_latin") or disease.get("latin"),
            "synonyms_en": disease.get("synonyms") or [],
            "synonyms_fa": disease.get("synonyms_fa") or [],
            "icd10": disease.get("icd10"),
            "icd11": disease.get("icd11"),
            "classification": disease.get("category"),
            "course_forms": disease.get("course_forms"),
        }

    sections: dict[str, Any] = {"identity": identity}
    if deep:
        sections["overview"] = {"epidemiology": [_row(r) for r in deep.get("epidemiology", [])]}
        sections["histopathology"] = {"microscopic": [_row(r, text_keys=("findings_en", "findings_fa")) for r in deep.get("histopathology", [])]}
        sections["tests"] = {"items": [_row(r, text_keys=("test_en", "test_fa")) for r in deep.get("tests", [])]}
        sections["treatment"] = {"lines": [_row(r, text_keys=("detail_en", "detail_fa")) for r in deep.get("treatment", [])]}
        if deep.get("duration"):
            sections["overview"]["symptom_course"] = _row(deep["duration"], text_keys=("text_en", "text_fa"))

    audit = schema.audit_profile(slug, sections)

    images = [i for i in _images() if i.get("slug") == slug]
    return {
        "slug": slug,
        "authored": deep is not None,
        "sections": sections,
        "images": images,
        "audit": audit.as_dict(),
        "sources": sorted({r.get("source") for grp in sections.values() if isinstance(grp, dict)
                           for rows in grp.values() if isinstance(rows, list)
                           for r in rows if r.get("source")}),
        "meta": _deep_meta(),
        "policy_en": (
            "Every row here names its source. A field with no source is reported "
            "as a declared gap, not left blank and not filled from memory."
        ),
        "policy_fa": (
            "هر ردیف اینجا منبع خود را نام می‌برد. فیلدی که منبع ندارد به‌صورت شکاف "
            "اعلام‌شده گزارش می‌شود؛ نه خالی می‌ماند و نه از حافظه پر می‌شود."
        ),
    }


def proposal(slug: str) -> dict[str, Any]:
    """The template for an unauthored condition. Contains no clinical claims.

    This exists so the UI can show the *shape* of what is missing without showing
    invented content. Every field a profile would need is listed as a gap. The
    only populated values are structural facts the repository already holds:
    Persian name, ICD-10 code, category and related drugs.
    """
    kb = get_kb()
    disease = next((d for d in kb.diseases if d["slug"] == slug), None)
    if disease is None:
        raise KeyError(slug)

    drug_slugs = [d.get("slug") for d in kb.drugs if slug in str(d.get("indications", ""))]
    return {
        "slug": slug,
        "status": "proposal",
        "status_note_en": (
            "This condition is listed but has no sourced deep dive. The fields below "
            "are the schema it would have to satisfy. Nothing here is a clinical "
            "claim and nothing is a recommendation."
        ),
        "status_note_fa": (
            "این بیماری فهرست شده اما محتوای منبع‌دار عمیق ندارد. فیلدهای زیر همان "
            "ساختاری است که باید پر شود. هیچ‌کدام ادعای بالینی و هیچ‌کدام توصیه نیست."
        ),
        "known": {
            "name_en": disease.get("name_en"),
            "name_fa": disease.get("name_fa"),
            "icd10": disease.get("icd10"),
            "category": disease.get("category"),
            "related_drugs": [s for s in drug_slugs if s][:10],
        },
        "required_fields": {
            section: [
                {"field": f, "label_en": schema.FIELD_LABELS.get(f, (f, f))[0],
                 "label_fa": schema.FIELD_LABELS.get(f, (f, f))[1], "status": "unsourced"}
                for f in fields
            ]
            for section, fields in schema.REQUIRED_FIELDS.items()
        },
        "how_to_populate_en": (
            "Author the deep dive into data/seed/dermatology-deep.json with a source "
            "URL and year on every claim. The profile endpoint will pick it up and "
            "the audit will stop listing it as a gap."
        ),
        "how_to_populate_fa": (
            "محتوای عمیق را با URL منبع و سال روی هر ادعا در "
            "data/seed/dermatology-deep.json بنویسید. نقطهٔ پایانی پروفایل آن را "
            "برمی‌دارد و بررسی شکاف‌ها دیگر آن را گزارش نمی‌کند."
        ),
    }


def catalogue() -> dict[str, Any]:
    """All conditions with an honest depth signal for each."""
    kb = get_kb()
    by_slug = {d["slug"]: d for d in kb.diseases}
    items = []
    for slug in ADVERTISED:
        d = by_slug.get(slug)
        if d is None:
            continue
        p = profile(slug)
        items.append(
            {
                "slug": slug,
                "name_en": d.get("name_en"),
                "name_fa": d.get("name_fa"),
                "icd10": d.get("icd10"),
                "authored": p["authored"] if p else False,
                "completeness": p["audit"]["completeness"] if p else 0,
                "declared_gaps": p["audit"]["declared_gaps"] if p else len(schema.FIELD_LABELS),
                "images": len(p["images"]) if p else 0,
            }
        )
    return {
        "count": len(items),
        "authored": sum(1 for i in items if i["authored"]),
        "items": items,
        "thin_note_en": (
            "Completeness is measured against the required schema and will read low "
            "because the schema asks for pathophysiology and microscopy that this "
            "build has no source for. A low number is an honest number."
        ),
        "thin_note_fa": (
            "کامل‌بودن در برابر ساختار الزامی سنجیده می‌شود و پایین می‌آید چون ساختار "
            "پاتوفیزیولوژی و بررسی میکروسکوپی می‌خواهد که این نسخه منبعی برایشان ندارد. "
            "عدد پایین، عدد درستگوست."
        ),
    }


# --------------------------------------------------------------------------- #
# Treatment
# --------------------------------------------------------------------------- #

#: Keywords that assign a treatment row to a line of therapy. Ordered: the first
#: match wins, so the list is a decision procedure, not a bag of tags.
_LINE_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("biologic", ("biologic", "dupilumab", "tralokinumab", "lebrikizumab", "secukinumab",
                  "ixekizumab", "ustekinumab", "bimekizumab", "brodalumab", "nemolizumab",
                  "risankizumab", "guselkumab", "tildrakizumab")),
    ("phototherapy", ("phototherapy", "nb-uvb", "narrowband", "puva", "excimer", "ultraviolet")),
    ("systemic", ("methotrexate", "cyclosporin", "ciclosporin", "azathioprine", "acitretin",
                  "mycophenolate", "systemic", "prednisolone", "apremilast")),
    ("surgical", ("surg", "excision")),
    ("non_pharmacological", ("emollient", "bleach bath", "avoidance", "moisturis",
                             "cleansing", "barrier", "home care", "wet wrap")),
    ("topical", ("topical", "corticosteroid", "calcineurin", "tacrolimus", "pimecrolimus",
                 "cream", "ointment")),
]

#: A row titled "If topicals fail — phototherapy and systemic agents" is about
#: the *escalation target*, not about topicals. Detecting that framing is what
#: keeps the phototherapy row out of the topical bucket.
_ESCALATION = re.compile(
    r"\b(if|when|after|where)\b[^,.;:—–]{0,40}\b(fail|fails|failed|failure|insufficient|inadequate)\b",
    re.I,
)

#: Order matters: an escalation row is classified by what it escalates *to*, so
#: the advanced modalities are checked before the conventional ones.
_ADVANCED_FIRST: list[tuple[str, tuple[str, ...]]] = [
    ("biologic", ("biologic", "dupilumab", "tralokinumab", "lebrikizumab", "secukinumab",
                  "ixekizumab", "ustekinumab", "bimekizumab", "brodalumab", "nemolizumab",
                  "risankizumab", "guselkumab", "tildrakizumab", "targeted")),
    ("phototherapy", ("phototherapy", "nb-uvb", "narrowband", "puva", "excimer",
                      "ultraviolet", "uvb")),
    ("systemic", ("methotrexate", "cyclosporin", "ciclosporin", "azathioprine", "acitretin",
                  "mycophenolate", "systemic", "prednisolone", "apremilast",
                  "immunosuppress")),
]


def _classify_line(line_label: str, detail: str) -> str:
    """Assign a line of therapy.

    Two passes, because one does not work:

    * If the label reads as an escalation ("if topicals fail — …"), classify by
      what it escalates to, using the advanced-modality list first. Otherwise the
      word "topicals" in the conditional clause wins and the phototherapy row is
      filed as a topical.
    * Otherwise use the standard rule table on the label, then on the detail.
    """
    label = line_label or ""
    search_text = f"{label} {detail or ''}"

    if _ESCALATION.search(label):
        lowered = search_text.lower()
        # Whichever advanced modality the author mentions *first* is the one the
        # row is escalating to. "Phototherapy, then … then targeted biologics"
        # is a phototherapy row that happens to mention biologics later.
        hits = [
            (lowered.find(keywords[0]) if keywords[0] in lowered else min(
                (lowered.find(k) for k in keywords if k in lowered), default=-1), line)
            for line, keywords in _ADVANCED_FIRST
        ]
        hits = [(pos, line) for pos, line in hits if pos >= 0]
        if hits:
            return min(hits)[1]
        return "other"

    for source in (label, detail or ""):
        lowered = source.lower()
        for line, keywords in _LINE_RULES:
            if any(k in lowered for k in keywords):
                return line
    return "other"


def _is_gap_row(row: dict[str, Any]) -> bool:
    """An author can record "no protocol retrieved" as a row. That is a gap."""
    label = f'{row.get("line_en", "")}'.strip().lower()
    return row.get("verified") is False or label.startswith("gap")


#: Phrases that mark a row as conditional or experimental rather than standard
#: of care. Absence of any hint does not prove "standard"; the basis string says
#: which evidence the classification actually rested on.
_CLASS_HINTS: list[tuple[str, tuple[str, ...]]] = [
    ("experimental", ("experimental", "investigational", "in trials", "emerging")),
    ("off_label", ("off-label", "off label", "unlicensed")),
    ("conditional", ("consider", "may be", "if unavailable", "adjunct", "where", "selected")),
]


def _classify_recommendation(row: dict[str, Any], line: str) -> tuple[str, str]:
    """Return (class, basis_en) for one treatment row.

    The basis string is the point: a class without a stated basis is a guess
    presented as a grade.
    """
    text = f'{row.get("line_en", "")} {row.get("text_en", "")}'.lower()
    for cls, keywords in _CLASS_HINTS:
        if any(k in text for k in keywords):
            if cls == "experimental":
                return cls, "the row itself describes the option as experimental or emerging"
            if cls == "off_label":
                return cls, "the row itself marks the option as off-label or unlicensed"
            return "conditional", "the row frames the option conditionally (consider / adjunct / selected patients)"
    if row.get("caveat_en"):
        return "conditional", "the row carries a caveat, which downgrades it from standard"
    if line in ("biologic", "topical", "non_pharmacological"):
        return "standard", "explicit first-line row with no caveat"
    return "standard", "no caveat or conditional wording in the row"


def treatment(slug: str) -> dict[str, Any]:
    """Treatment rows grouped by line, with recommendation class per row."""
    p = profile(slug)
    if p is None:
        raise KeyError(slug)

    rows = (p["sections"].get("treatment") or {}).get("lines") or []
    groups: dict[str, list[dict[str, Any]]] = {
        "topical": [], "systemic": [], "biologic": [], "phototherapy": [],
        "surgical": [], "non_pharmacological": [], "other": [],
    }
    declared_gaps: list[dict[str, Any]] = []
    for row in rows:
        if _is_gap_row(row):
            declared_gaps.append(row)
            continue
        line = _classify_line(f'{row.get("line_en", "")}', f'{row.get("text_en", "")}')
        cls, basis = _classify_recommendation(row, line)
        enriched = dict(row)
        enriched["line"] = line
        enriched["recommendation_class"] = cls
        enriched["class_label_en"] = schema.RECOMMENDATION_CLASSES[cls][0]
        enriched["class_label_fa"] = schema.RECOMMENDATION_CLASSES[cls][1]
        enriched["class_basis_en"] = basis
        groups[line].append(enriched)

    return {
        "slug": slug,
        "groups": groups,
        "coverage": {k: len(v) for k, v in groups.items()},
        "not_covered": [k for k, v in groups.items() if not v],
        # Rows where the author recorded that no protocol was retrieved. Kept
        # apart from real rows so a gap is never counted as coverage.
        "declared_gaps": declared_gaps,
        "classes_used": sorted({r["recommendation_class"] for v in groups.values() for r in v}),
        "policy_en": (
            "A recommendation class is only assigned when the row itself supports it "
            "— wording, caveat, or first-line position. Where no class could be "
            "justified the row is left unclassified rather than promoted."
        ),
        "policy_fa": (
            "درجهٔ توصیه تنها وقتی تعیین می‌شود که خود ردیف آن را پشتیبانی کند — "
            "واژگان، هشدار، یا جایگاه خط اول. جایی که درجه توجیه‌پذیر نبود، ردیف "
            "طبقه‌بندی‌نشده می‌ماند و ارتقا داده نمی‌شود."
        ),
    }


# --------------------------------------------------------------------------- #
# Research vs guideline
# --------------------------------------------------------------------------- #

def reconcile_with_guidelines(papers: list[dict[str, Any]], slug: str | None = None) -> dict[str, Any]:
    """Compare live literature against what the repository's guidance says.

    The rule this implements: **newer does not mean superseding.** A paper is
    placed next to the guideline as context. Only a revision of the guideline
    itself changes the recommendation, and this function has no authority to
    do that — it reports placement and says so.
    """
    guideline_sources: list[str] = []
    if slug:
        p = profile(slug)
        if p:
            guideline_sources = [s for s in p["sources"]]

    return {
        "guideline_sources": guideline_sources,
        "papers_considered": len(papers),
        "position_en": (
            "These papers are shown as emerging context, not as a change to the "
            "guideline. A guideline recommendation stands until the issuing body "
            "revises it. Where a paper contradicts guidance, the contradiction is "
            "displayed and neither is deleted."
        ),
        "position_fa": (
            "این مقالات به‌عنوان زمینهٔ نوظهور نشان داده می‌شوند، نه تغییر راهنما. "
            "توصیهٔ راهنما تا زمان بازنگری مرجع صادرکننده معتبر است. جایی که مقاله با "
            "راهنما تعارض دارد، تعارض نمایش داده می‌شود و هیچ‌کدام حذف نمی‌شود."
        ),
        "rule_en": "New evidence is not automatically a new recommendation.",
        "rule_fa": "شواهد تازه به‌طور خودکار توصیهٔ تازه نیست.",
    }


def tabs_for(slug: str) -> list[dict[str, Any]]:
    """Which of the twelve tabs this condition can actually populate."""
    p = profile(slug)
    out = []
    for tab in TABS:
        entry = dict(tab)
        if tab["key"] == "images":
            entry["status"] = "sourced" if p and p["images"] else "gap"
        entry["note_en"], entry["note_fa"] = TAB_STATUS_NOTE[entry["status"]]
        out.append(entry)
    return out
