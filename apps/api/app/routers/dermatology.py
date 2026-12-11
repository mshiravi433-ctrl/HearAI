"""Dermatology intelligence over HTTP.

Six modules, all served from data that exists:

* `/dermatology/diseases`        — disease records with the sourced deep dive
* `/dermatology/treatment`       — protocol by disease, with evidence levels
* `/dermatology/drugs`           — dossier incl. population dosing matrix
* `/dermatology/sources`         — the integration state of every source
* `/dermatology/research`        — live literature and trial retrieval
* `/dermatology/case`            — rule-based case solver

Every response that mixes live and curated data says which is which. Nothing
here renders an image-based suspicion as a diagnosis, and nothing calls a
registered trial a treatment.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

from app.core.knowledge import get_kb
from app.integrations import connectors as cx
from app.integrations.case_solver import solve as solve_case
from app.integrations.drug_intel import drug_dossier

router = APIRouter(prefix="/dermatology", tags=["dermatology"])

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[4]
_SEED = _REPO / "data" / "seed"

#: The eight conditions this vertical covers.
DERM_SLUGS = [
    "atopic-dermatitis",
    "allergic-contact-dermatitis",
    "irritant-contact-dermatitis",
    "seborrheic-dermatitis",
    "nummular-eczema",
    "dyshidrotic-eczema",
    "drug-induced-dermatitis",
    "plaque-psoriasis",
]


def _load(name: str) -> Any:
    try:
        return json.loads((_SEED / name).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


@lru_cache(maxsize=1)
def _deep() -> dict[str, Any]:
    return (_load("dermatology-deep.json") or {}).get("conditions", [])


@lru_cache(maxsize=1)
def _deep_by_slug() -> dict[str, Any]:
    return {c["slug"]: c for c in _deep()}


@lru_cache(maxsize=1)
def _images() -> list[dict[str, Any]]:
    return _load("dermatology-images.json") or []


def _with_source(row: dict[str, Any]) -> dict[str, Any]:
    """Give every row one stable `source_url` key.

    The seed files name the same idea `url` (deep dives) and `page` (images).
    Normalising here keeps the wire contract single, without editing data that
    other modules already read under the original names.
    """
    out = dict(row)
    out["source_url"] = row.get("source_url") or row.get("url") or row.get("page")
    return out


def _audit(request: Request, action: str, detail: dict[str, Any]) -> None:
    log = getattr(request.app.state, "audit", None)
    if log is not None:
        log.record(action, detail)


# --------------------------------------------------------------------------- #
# Disease intelligence
# --------------------------------------------------------------------------- #

@router.get("/diseases")
def dermatology_diseases(request: Request, lang: str = Query("en", pattern="^(en|fa)$")) -> dict[str, Any]:
    """The eight dermatology conditions, with what each module can offer."""
    kb = get_kb()
    by_slug = {d["slug"]: d for d in kb.diseases}
    items: list[dict[str, Any]] = []

    for slug in DERM_SLUGS:
        disease = by_slug.get(slug)
        deep = _deep_by_slug().get(slug)
        own_images = [i for i in _images() if i["slug"] == slug]
        epid = (deep or {}).get("epidemiology") or []
        histo = (deep or {}).get("histopathology") or []
        gaps = sum(1 for group in ("histopathology", "tests", "treatment")
                   for row in (deep or {}).get(group, []) if row.get("verified") is False)
        items.append(
            {
                "slug": slug,
                "name_en": (disease or {}).get("name_en", slug.replace("-", " ").title()),
                "name_fa": (disease or {}).get("name_fa"),
                "icd10": (disease or {}).get("icd10"),
                "category": (disease or {}).get("category", "dermatology"),
                "has_deep_dive": deep is not None,
                "epidemiology_claims": len(epid),
                "histopathology_rows": len(histo),
                "declared_gaps": gaps,
                "own_images": len(own_images),
                # A condition with no photo is stated here, once, so the UI does
                # not have to infer it.
                "image_status": "own" if own_images else "borrowed_or_none",
            }
        )

    _audit(request, "derm.diseases", {"count": len(items)})
    return {
        "count": len(items),
        "lang": lang,
        "items": items,
        "coverage_note_en": (
            "Doses are not carried in this list. They live on the drug dossier, "
            "where each one states whether it came from the curated knowledge "
            "base or a regulator label."
        ),
        "coverage_note_fa": (
            "دوز در این فهرست نیامده است. دوزها در پروندهٔ دارو هستند و هر کدام "
            "می‌گویند از پایگاه دانش آمده‌اند یا از برچسب مرجع."
        ),
    }


@router.get("/diseases/{slug}")
def dermatology_disease(slug: str, lang: str = Query("en", pattern="^(en|fa)$")) -> dict[str, Any]:
    """One condition: the curated record plus the sourced deep dive."""
    if slug not in DERM_SLUGS:
        raise HTTPException(404, f"'{slug}' is not in the dermatology vertical")
    kb = get_kb()
    disease = next((d for d in kb.diseases if d["slug"] == slug), None)
    if disease is None:
        raise HTTPException(404, f"'{slug}' is not in the knowledge base")
    deep = _deep_by_slug().get(slug)

    return {
        "slug": slug,
        "record": disease,
        "deep": deep,
        "images": [_with_source(i) for i in _images() if i["slug"] == slug],
        "provenance": {
            "deep_version": (_load("dermatology-deep.json") or {}).get("version"),
            "note_en": ((_load("dermatology-deep.json") or {}).get("verification_note_en")),
            "note_fa": ((_load("dermatology-deep.json") or {}).get("verification_note_fa")),
        },
        "ordering_en": (
            "Unverified entries are declared gaps, not omissions. They are shown "
            "as gaps so a missing section is never mistaken for a finding."
        ),
        "ordering_fa": (
            "مدخل‌های تأییدنشده شکاف اعلام‌شده‌اند، نه حذف. به‌صورت شکاف نمایش داده "
            "می‌شوند تا بخش غایب با یک یافته اشتباه نشود."
        ),
    }


# --------------------------------------------------------------------------- #
# Treatment intelligence
# --------------------------------------------------------------------------- #

@router.get("/treatment/{slug}")
def treatment_protocol(slug: str) -> dict[str, Any]:
    """Treatment rows for one condition, grouped by line of therapy.

    Every row keeps its own source and URL. Where the curated content has no
    row for a line (surgery, phototherapy, relapse prevention) the response says
    `not_covered` rather than inventing a protocol.
    """
    deep = _deep_by_slug().get(slug)
    if deep is None:
        raise HTTPException(404, f"no sourced treatment content for '{slug}'")

    rows = deep.get("treatment") or []
    groups: dict[str, list[dict[str, Any]]] = {
        "topical": [], "systemic": [], "phototherapy": [],
        "biologic": [], "surgical": [], "non_pharmacological": [],
        "other": [],
    }
    for row in rows:
        text = f'{row.get("line_en", "")} {row.get("detail_en", "")}'.lower()
        if any(k in text for k in ("biologic", "dupilumab", "tralokinumab", "lebrikizumab",
                                   "secukinumab", "ixekizumab", "ustekinumab", "bimekizumab",
                                   "brodalumab", "nemolizumab")):
            groups["biologic"].append(row)
        elif any(k in text for k in ("phototherapy", "uvb", "puva", "excimer", "ultraviolet")):
            groups["phototherapy"].append(row)
        elif any(k in text for k in ("methotrexate", "cyclosporin", "ciclosporin", "azathioprine",
                                     "acitretin", "mycophenolate", "systemic")):
            groups["systemic"].append(row)
        elif any(k in text for k in ("surg", "excision")) or (
            "biopsy" in text and "before" not in text
        ):
            groups["surgical"].append(row)
        elif any(k in text for k in ("emollient", "bleach bath", "avoidance", "moisturis",
                                     "cleansing", "barrier", "home care")):
            groups["non_pharmacological"].append(row)
        elif any(k in text for k in ("topical", "corticosteroid", "calcineurin", "creams", "ointment")):
            groups["topical"].append(row)
        else:
            groups["other"].append(row)

    covered = {k: len(v) for k, v in groups.items()}
    return {
        "slug": slug,
        "groups": {k: [_with_source(r) for r in v] for k, v in groups.items()},
        "coverage": covered,
        "not_covered": [k for k, v in covered.items() if v == 0],
        "duration": deep.get("duration"),
        "evidence_policy_en": (
            "Each row carries the source it came from and the year of that source. "
            "There is no composite evidence grade stamped across a row that "
            "aggregates several sources, because a single grade would hide which "
            "part of the protocol it refers to."
        ),
        "evidence_policy_fa": (
            "هر ردیف منبع و سال منبع خود را دارد. هیچ درجهٔ شواهد تجمیعی روی ردیفی "
            "که چند منبع را جمع کرده نمی‌خورد، چون یک درجهٔ واحد پنهان می‌کند که به "
            "کدام بخش پروتکل اشاره دارد."
        ),
    }


# --------------------------------------------------------------------------- #
# Drug intelligence
# --------------------------------------------------------------------------- #

@router.get("/drugs")
def dermatology_drugs() -> dict[str, Any]:
    """The dermatology formulary held in the knowledge base."""
    kb = get_kb()
    derm = [d for d in kb.drugs if "derm" in str(d.get("category", "")).lower()
            or str(d.get("id", "")).startswith("dr0") and int(str(d["id"])[2:] or 0) >= 82]
    return {
        "count": len(derm),
        "items": [
            {
                "slug": d["slug"],
                "generic_name": d.get("generic_name"),
                "name_fa": d.get("name_fa"),
                "class": d.get("drug_class"),
                "atc": d.get("class_code"),
                "high_alert": d.get("high_alert", False),
                "iran_brands": len(d.get("iran_brands") or []),
            }
            for d in derm
        ],
    }


@router.get("/drugs/{slug}")
def dermatology_drug(
    slug: str,
    live: bool = Query(True, description="Set false to use only repository data"),
) -> dict[str, Any]:
    """Full dossier: curated KB + regulator label + dosing matrix.

    `live=false` is the offline path and is what the UI falls back to when the
    sources do not answer. It never returns a partially-filled dossier without
    saying so — the `label.source` block carries the failure reason.
    """
    return drug_dossier(slug, live=live)


@router.get("/drugs/{slug}/administration")
def dermatology_drug_administration(slug: str, live: bool = Query(True)) -> dict[str, Any]:
    """Administration guidance, including the explicit silences."""
    dossier = drug_dossier(slug, live=live)
    return {"slug": slug, "administration": dossier["administration"]}


@router.get("/drugs/{slug}/dosing-matrix")
def dermatology_dosing_matrix(slug: str, live: bool = Query(True)) -> dict[str, Any]:
    """The population matrix on its own, for the dosing tab."""
    dossier = drug_dossier(slug, live=live)
    return {
        "slug": slug,
        "rows": dossier["population_dosing"],
        "policy_en": (
            "Adult doses are never extrapolated to children. A population the "
            "label does not name is reported as not addressed, which is not an "
            "assurance of safety."
        ),
        "policy_fa": (
            "دوز بزرگسال هرگز به کودک تعمیم داده نمی‌شود. جمعیتی که برچسب نامش "
            "نمی‌برد «بررسی‌نشده» گزارش می‌شود، که به معنی ایمن‌بودن نیست."
        ),
    }


# --------------------------------------------------------------------------- #
# Sources
# --------------------------------------------------------------------------- #

@router.get("/sources")
def source_status(request: Request) -> dict[str, Any]:
    """Every registered source and its integration state.

    This is the endpoint the specification asks for: an honest map of what is
    connected, what needs a licence, and what could not be reached.
    """
    registry = cx.source_registry()
    sources = registry.get("sources", [])
    by_status: dict[str, list[str]] = {}
    for src in sources:
        by_status.setdefault(str(src.get("status")), []).append(src["id"])

    _audit(request, "derm.sources", {"count": len(sources)})
    return {
        "version": registry.get("version"),
        "verified_on": registry.get("verified_on"),
        "status_legend": registry.get("status_legend", {}),
        "counts": {k: len(v) for k, v in sorted(by_status.items())},
        "by_status": by_status,
        "sources": sources,
        "summary_en": (
            "Counts are computed from the registry, not asserted. A source is "
            "'api_reachable' only if a live call succeeded when this build was made."
        ),
        "summary_fa": (
            "شمارش‌ها از خودِ رجیستری محاسبه می‌شوند، نه ادعا. یک منبع تنها وقتی "
            "فراخوان زنده هنگام ساخت موفق شده باشد «api_reachable» است."
        ),
    }


@router.get("/sources/probe")
def probe_sources(
    only: str | None = Query(None, description="Comma-separated source ids"),
) -> dict[str, Any]:
    """Ping the live sources now and report what answers.

    Reported as observed. A probe failure is data, not an error: it tells the
    clinician the page they are about to read is running on cached repository
    content.
    """
    ids = [s.strip() for s in only.split(",") if s.strip()] if only else None
    rows = cx.probe_sources(only=ids)
    return {
        "checked": len(rows),
        "reachable": sum(1 for r in rows if r["reachable"]),
        "results": rows,
        "note_en": (
            "A source that is unreachable now may have been reachable when the "
            "content was built. Reachability and content freshness are different "
            "questions and are reported separately."
        ),
        "note_fa": (
            "منبعی که اکنون در دسترس نیست ممکن است هنگام ساخت محتوا در دسترس بوده "
            "باشد. دسترس‌پذیری و تازگی محتوا دو پرسش متفاوت‌اند و جداگانه گزارش می‌شوند."
        ),
    }


# --------------------------------------------------------------------------- #
# Research
# --------------------------------------------------------------------------- #

@router.get("/research")
def research(
    q: str = Query(..., min_length=2, max_length=200),
    since_year: int | None = Query(None, ge=1990, le=2030),
    open_access_only: bool = Query(False),
    page_size: int = Query(10, ge=1, le=25),
) -> dict[str, Any]:
    """Literature retrieval. Returns abstracts and their limitations."""
    result = cx.europepmc_search(
        q, page_size=page_size, since_year=since_year, open_access_only=open_access_only
    )
    payload = {
        "query": q,
        "ok": result.ok,
        "source": result.as_dict(),
        "papers": (result.data or {}).get("papers", []) if result.ok else [],
        "limitations_en": (
            "Abstract-level retrieval. Conclusions in an abstract may not hold in "
            "the full paper, especially for subgroup and safety outcomes. A newer "
            "publication does not automatically supersede a guideline: the "
            "guideline remains the recommendation until it is revised."
        ),
        "limitations_fa": (
            "بازیابی در سطح چکیده. نتیجه‌گیری‌های چکیده ممکن است در متن کامل برقرار "
            "نمانند، خصوصاً برای نتایج زیرگروه‌ها و ایمنی. انتشار تازه به‌طور خودکار "
            "جای راهنما را نمی‌گیرد: تا زمانی که راهنما بازنگری نشود، همان توصیهٔ معتبر است."
        ),
    }
    if not result.ok:
        payload["error_en"] = (
            "The literature service did not answer. No papers are shown, because "
            "an empty list would read as 'nothing published'."
        )
        payload["error_fa"] = (
            "سرویس متون پاسخ نداد. هیچ مقاله‌ای نمایش داده نمی‌شود، چون فهرست خالی "
            "به‌معنی «چیزی منتشر نشده» خوانده می‌شود."
        )
    return payload


@router.get("/trials")
def trials(
    condition: str = Query(..., min_length=2, max_length=120),
    phase: str | None = Query(None, pattern="^PHASE[1-4]$"),
    page_size: int = Query(10, ge=1, le=25),
) -> dict[str, Any]:
    """Registered trials. Every row is labelled unproven."""
    result = cx.clinicaltrials_search(condition, page_size=page_size, phase=phase)
    return {
        "condition": condition,
        "ok": result.ok,
        "source": result.as_dict(),
        "trials": (result.data or {}).get("trials", []) if result.ok else [],
        "warning_en": (
            "A registered trial is not evidence of efficacy. Nothing on this page "
            "is a treatment recommendation."
        ),
        "warning_fa": (
            "کارآزمایی ثبت‌شده شاهد اثربخشی نیست. هیچ‌چیز در این صفحه توصیهٔ درمانی نیست."
        ),
    }


# --------------------------------------------------------------------------- #
# Case solver
# --------------------------------------------------------------------------- #

@router.get("/case/schema")
def case_schema() -> dict[str, Any]:
    """What the case solver accepts and what it will not do."""
    return {
        "accepts": {
            "history_en": "free text",
            "morphology": ["erythematous", "scaly", "vesicular", "lichenified",
                           "pustular", "annular", "nummular", "papular", "plaque"],
            "distribution": ["flexural", "extensor", "seborrhoeic", "acral",
                             "palmoplantar", "generalised", "localised", "face"],
            "duration_weeks": "integer",
            "severity": ["mild", "moderate", "severe"],
            "age_years": "integer",
            "pregnancy": "boolean",
            "current_medications": ["drug slug"],
        },
        "will_not_do_en": [
            "convert an image impression into a diagnosis",
            "name a probability it has not measured",
            "recommend a drug the interaction engine flags as contraindicated",
            "return a dose for a population the label does not cover",
        ],
        "will_not_do_fa": [
            "تبدیل برداشت تصویری به تشخیص",
            "اعلام احتمالی که اندازه‌گیری نکرده",
            "توصیهٔ دارویی که موتور تداخلات منع مطلق می‌داند",
            "بازگرداندن دوز برای جمعیتی که برچسب پوشش نمی‌دهد",
        ],
    }


@router.post("/case")
def case_solver(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    """Ranked differential from structured case features.

    A heuristic scorer, not a model, and not a diagnosis. The response marks
    itself `calibration: "none"` and explains the weights it used.
    """
    if not payload:
        raise HTTPException(422, "send at least one case feature (morphology, distribution or history_en)")
    result = solve_case(payload)
    _audit(request, "derm.case", {"top": result["differential"][0]["slug"] if result["differential"] else None,
                                  "flags": len(result["red_flags"])})
    return result
