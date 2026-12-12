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

from fastapi import APIRouter, HTTPException, Query, Request, Response

from app.core.knowledge import get_kb
from app.integrations import connectors as cx
from app.integrations import compounding as compound
from app.integrations import decision_engine as decision
from app.integrations import derm_benchmark
from app.integrations import derm_interactions as dxi
from app.integrations import derm_intel
from app.integrations import histopathology as histo
from app.integrations import image_intel as img
from app.integrations import lab_engine as labs
from app.integrations import phytotherapy as phyto
from app.integrations import comparison, report_export, research_engine, safety_layer, universal_search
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


# --------------------------------------------------------------------------- #
# Disease intelligence (canonical profiles)
# --------------------------------------------------------------------------- #

@router.get("/profiles")
def profiles() -> dict[str, Any]:
    """Every condition with an honest completeness score against the schema."""
    return derm_intel.catalogue()


@router.get("/profiles/{slug}")
def profile_detail(slug: str) -> dict[str, Any]:
    """The sourced profile, or the template of what it would need.

    A condition with no deep dive returns a `proposal`, which contains no clinical
    claims — only the schema it would have to satisfy and the structural facts the
    repository already holds.
    """
    p = derm_intel.profile(slug)
    if p is not None and p["authored"]:
        return p
    try:
        return derm_intel.proposal(slug)
    except KeyError:
        raise HTTPException(404, f"'{slug}' is not in the knowledge base")


@router.get("/profiles/{slug}/tabs")
def profile_tabs(slug: str) -> dict[str, Any]:
    """The twelve tabs, each marked sourced / partial / gap."""
    if derm_intel.profile(slug) is None:
        raise HTTPException(404, f"'{slug}' is not in the vertical")
    return {"slug": slug, "tabs": derm_intel.tabs_for(slug)}


@router.get("/profiles/treatment/{slug}")
def treatment_detail(slug: str) -> dict[str, Any]:
    """Treatment rows classified by line and recommendation class."""
    try:
        return derm_intel.treatment(slug)
    except KeyError:
        raise HTTPException(404, f"no sourced treatment for '{slug}'")


# --------------------------------------------------------------------------- #
# Phytotherapy
# --------------------------------------------------------------------------- #

@router.get("/phytotherapy")
def phytotherapy_catalogue() -> dict[str, Any]:
    """The herbal database, with evidence levels kept separate."""
    return phyto.catalogue()


@router.get("/phytotherapy/{slug}")
def phytotherapy_plant(slug: str) -> dict[str, Any]:
    p = phyto.plant(slug)
    if p is None:
        raise HTTPException(404, f"'{slug}' is not in the herbal database")
    return p


@router.get("/phytotherapy/indication/{indication}")
def phytotherapy_for(indication: str) -> dict[str, Any]:
    """Which plants were studied in a condition. Not a recommendation."""
    return phyto.by_indication(indication)


@router.post("/phytotherapy/interactions")
def phytotherapy_interactions(payload: dict[str, Any]) -> dict[str, Any]:
    """Check herbs against the curated interaction dataset, and report its gaps."""
    slugs = payload.get("plants") or []
    if not isinstance(slugs, list):
        raise HTTPException(422, "send {'plants': [slug, ...]}")
    return phyto.interaction_flags(slugs)


# --------------------------------------------------------------------------- #
# Compounding
# --------------------------------------------------------------------------- #

@router.get("/compounding")
def compounding_catalogue() -> dict[str, Any]:
    """Formulas, vehicles and compatibility rules, with the dispensing gate."""
    return compound.catalogue()


@router.get("/compounding/{slug}")
def compounding_formula(slug: str) -> dict[str, Any]:
    f = compound.formula(slug)
    if f is None:
        raise HTTPException(404, f"'{slug}' is not a catalogued formula")
    return f


@router.post("/compounding/compatibility")
def compounding_compatibility(payload: dict[str, Any]) -> dict[str, Any]:
    """Check a proposed mixture. Unknown ingredients return `assessed: false`."""
    ingredients = payload.get("ingredients") or []
    if not isinstance(ingredients, list) or not ingredients:
        raise HTTPException(422, "send {'ingredients': [name, ...]}")
    return compound.check_compatibility(ingredients)


# --------------------------------------------------------------------------- #
# Laboratory decision engine
# --------------------------------------------------------------------------- #

@router.get("/labs")
def labs_catalogue() -> dict[str, Any]:
    return labs.catalogue()


@router.get("/labs/{slug}")
def lab_test(slug: str) -> dict[str, Any]:
    t = labs.test(slug)
    if t is None:
        raise HTTPException(404, f"'{slug}' is not in the test catalogue")
    return t


@router.get("/labs/{slug}/pathway")
def lab_pathway(slug: str, result: str = Query(..., pattern="^(positive|negative|equivocal|unsuccessful_sample|not_done)$")) -> dict[str, Any]:
    """Resolve the next step for one result branch."""
    try:
        return labs.pathway(slug, result)
    except KeyError:
        raise HTTPException(404, f"'{slug}' is not in the test catalogue")


@router.post("/labs/{slug}/interpret")
def lab_interpret(slug: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Interpret a result in context, including what a negative leaves open."""
    result = payload.get("result")
    if result not in ("positive", "negative", "equivocal", "unsuccessful_sample", "not_done"):
        raise HTTPException(422, "result must be positive|negative|equivocal|unsuccessful_sample|not_done")
    try:
        return labs.interpret(slug, result, payload.get("context") or {})
    except KeyError:
        raise HTTPException(404, f"'{slug}' is not in the test catalogue")


@router.get("/labs/condition/{slug}")
def labs_for_condition(slug: str) -> dict[str, Any]:
    try:
        return labs.for_condition(slug)
    except KeyError:
        raise HTTPException(404, f"no laboratory content for '{slug}'")


# --------------------------------------------------------------------------- #
# Biopsy & histopathology
# --------------------------------------------------------------------------- #

@router.get("/biopsy")
def biopsy_procedures() -> dict[str, Any]:
    return {
        "procedures": histo.procedures(),
        "stains": histo.stains(),
        "rule_en": "No report is final until a qualified pathologist has reviewed the slides and signed it.",
        "rule_fa": "هیچ گزارشی نهایی نیست تا زمانی که پاتولوژیست واجد شرایط لام‌ها را بررسی و امضا کند.",
    }


@router.get("/biopsy/{slug}")
def biopsy_procedure(slug: str) -> dict[str, Any]:
    p = histo.procedure(slug)
    if p is None:
        raise HTTPException(404, f"'{slug}' is not a catalogued procedure")
    return p


@router.get("/biopsy/expected/{slug}")
def biopsy_expected(slug: str) -> dict[str, Any]:
    """Reference histopathology for a condition — not a patient's result."""
    return histo.expected_findings(slug)


@router.post("/biopsy/draft-report")
def biopsy_draft(payload: dict[str, Any]) -> dict[str, Any]:
    """Build a draft report for pathologist review. Never a diagnosis."""
    return histo.draft_report(payload)


# --------------------------------------------------------------------------- #
# Image intelligence
# --------------------------------------------------------------------------- #

@router.get("/images")
def image_references(slug: str | None = Query(None)) -> dict[str, Any]:
    """Licence-labelled reference images from the repository."""
    return img.references_for(slug)


@router.post("/images/analyse")
async def image_analyse(request: Request, label: str | None = Query(None)) -> dict[str, Any]:
    """Measure the quality of an uploaded photograph.

    Accepts a raw image body. The image is analysed in memory and is not written
    to disk. No diagnosis is returned — see `diagnosis_unavailable_reason`.
    """
    body = await request.body()
    if not body:
        raise HTTPException(422, "send the image bytes as the request body")
    if len(body) > 20 * 1024 * 1024:
        raise HTTPException(413, "image is larger than 20 MB")
    result = img.analyse(body, label=label)
    _audit(request, "derm.image", {"ok": result.get("ok"), "usable": (result.get("quality") or {}).get("usable_for_review")})
    return result


@router.post("/images/compare")
async def image_compare(request: Request) -> dict[str, Any]:
    """Compare two photographs. Expects JSON with two base64 fields."""
    payload = await request.json()
    import base64
    try:
        left = base64.b64decode(payload.get("left") or "")
        right = base64.b64decode(payload.get("right") or "")
    except Exception:
        raise HTTPException(422, "left and right must be base64-encoded image data")
    return img.compare_serial(left, right)


# --------------------------------------------------------------------------- #
# Interactions (dermatology, six-level)
# --------------------------------------------------------------------------- #

@router.get("/interactions/levels")
def interaction_levels() -> dict[str, Any]:
    """The six classification levels the specification asks for."""
    return {
        "levels": dxi.levels(),
        "note_en": "Levels 5 and 6 are distinguished by what the check established, not by a guess.",
        "note_fa": "سطوح ۵ و ۶ بر اساس آنچه بررسی اثبات کرده از هم جدا می‌شوند، نه بر پایهٔ حدس.",
    }


@router.post("/interactions/check")
def interactions_check(payload: dict[str, Any]) -> dict[str, Any]:
    """Check a dermatology medication list across drug, food, herb and duplicate axes."""
    drugs = payload.get("drugs") or []
    if not isinstance(drugs, list):
        raise HTTPException(422, "send {'drugs': [slug, ...]}")
    return dxi.check(drugs)


# --------------------------------------------------------------------------- #
# Clinical decision engine
# --------------------------------------------------------------------------- #

@router.post("/decide")
def decide(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    """Run the auditable decision rules over a patient summary."""
    if not payload:
        raise HTTPException(422, "send a patient summary")
    result = decision.evaluate(payload)
    _audit(request, "derm.decide", {"rules_fired": result["audit"]["fired"]})
    return result


# --------------------------------------------------------------------------- #
# Benchmark harness
# --------------------------------------------------------------------------- #

@router.get("/benchmark")
def benchmark_run() -> dict[str, Any]:
    """Run the 153-case behavioural harness.

    This measures properties of the code, not diagnostic accuracy. Read
    `what_this_does_not_measure_en` before quoting any number from it.
    """
    return derm_benchmark.run()


# --------------------------------------------------------------------------- #
# Safety & validation layer
# --------------------------------------------------------------------------- #

@router.get("/safety/checks")
def safety_checks() -> dict[str, Any]:
    """The eight checks, declared even when none has been run."""
    return {
        "checks": safety_layer.checks(),
        "policy_en": "A check that cannot run is reported as blocked, never as passed. "
                     "`clear` is true only when every check ran and found nothing.",
        "policy_fa": "بررسی‌ای که اجرا نمی‌شود در وضعیت مسدود گزارش می‌شود، هرگز تأییدشده. "
                     "«پاک» تنها زمانی درست است که همهٔ بررسی‌ها اجرا شده و چیزی نیافته باشند.",
    }


@router.post("/safety/validate")
def safety_validate(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    """Run all eight checks over a patient summary and any proposed agents."""
    if not payload:
        raise HTTPException(422, "send a patient summary")
    summary = payload.get("summary") or payload
    drugs = payload.get("proposed_drugs")
    if drugs is not None and not isinstance(drugs, list):
        raise HTTPException(422, "proposed_drugs must be a list")
    result = safety_layer.validate(summary, proposed_drugs=drugs)
    _audit(request, "derm.safety", {"overall": result["overall"], "clear": result["clear"]})
    return result


@router.post("/safety/validate-decision")
def safety_validate_decision(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    """Decision rules and the safety layer together, which is how they are used.

    The two are returned side by side rather than merged: a recommendation can
    fire while a safety check that would qualify it is blocked, and the reader has
    to see both facts.
    """
    if not payload:
        raise HTTPException(422, "send a patient summary")
    # `decision_result`, not `decision`: naming the local after the module alias
    # shadows it and the module call fails on the next line.
    decision_result = decision.evaluate(payload)
    safety = safety_layer.validate(payload)
    _audit(request, "derm.safety.decision", {"overall": safety["overall"]})
    return {
        "decision": decision_result,
        "safety": safety,
        "combination_note_en": "A fired rule and a blocked safety check can coexist. "
                               "Neither suppresses the other, and a blocked check is never a reassurance.",
        "combination_note_fa": "یک قاعدهٔ فعال و یک بررسی ایمنی مسدود می‌توانند هم‌زمان وجود داشته باشند. "
                               "هیچ‌کدام دیگری را سرکوب نمی‌کند و بررسی مسدود هرگز اطمینان‌بخش نیست.",
    }


# --------------------------------------------------------------------------- #
# Universal search
# --------------------------------------------------------------------------- #

@router.get("/search")
def search_everything(q: str = Query(..., min_length=2), limit: int = Query(8, ge=1, le=25)) -> dict[str, Any]:
    """One search across profiles, conditions, medications, ICD-10 codes and herbals.

    Results are grouped by module and deliberately not ranked against each other.
    """
    try:
        return universal_search.search(q, limit_per_group=limit)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except universal_search.SeedUnavailable as exc:
        # A broken data mount must not look like "no matches".
        raise HTTPException(503, f"knowledge base unavailable: {exc}")


@router.get("/search/suggest")
def search_suggest(q: str = Query(..., min_length=2), limit: int = Query(6, ge=1, le=15)) -> dict[str, Any]:
    return {"query": q, "items": universal_search.suggestions(q, limit=limit)}


# --------------------------------------------------------------------------- #
# Research engine (eight domains)
# --------------------------------------------------------------------------- #

@router.get("/research/domains")
def research_domains() -> dict[str, Any]:
    """The eight evidence domains and the filter vocabulary."""
    return research_engine.filters()


@router.get("/research/search")
def research_search(
    subject: str = Query(..., min_length=2, description="disease, drug or Latin binomial"),
    domain: str = Query("efficacy"),
    since: str = Query("any"),
    design: str | None = Query(None, description="comma-separated design ids"),
    open_access_only: bool = Query(False),
    population: str | None = Query(None),
    page_size: int = Query(10, ge=1, le=50),
) -> dict[str, Any]:
    """Search one evidence domain.

    A source that cannot be reached is reported as `source_unreachable` — a
    statement about connectivity, never about whether evidence exists.
    """
    designs = [d.strip() for d in (design or "").split(",") if d.strip()] or None
    try:
        return research_engine.search(
            subject,
            domain=domain,
            since=since,
            designs=designs,
            open_access_only=open_access_only,
            population=population,
            page_size=page_size,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.get("/research/all-domains")
def research_all(subject: str = Query(..., min_length=2), since: str = Query("any"), page_size: int = Query(5, ge=1, le=20)) -> dict[str, Any]:
    return research_engine.search_all_domains(subject, since=since, page_size=page_size)


@router.get("/research/trials")
def research_trials(condition: str = Query(..., min_length=2), page_size: int = Query(10, ge=1, le=50)) -> dict[str, Any]:
    """Registered trials. Registration is not a result."""
    return research_engine.trials(condition, page_size=page_size)


# --------------------------------------------------------------------------- #
# Structured report export
# --------------------------------------------------------------------------- #

@router.get("/reports/kinds")
def report_kinds() -> dict[str, Any]:
    """The report kinds and what each one contains."""
    return {
        "kinds": report_export.kinds(),
        "status_note_en": "Every export is an unsigned draft. It is not a medical record "
                          "and carries no clinician signature.",
        "status_note_fa": "هر خروجی یک پیش‌نویس امضانشده است. سند پزشکی نیست و امضای پزشک ندارد.",
    }


@router.post("/reports/build")
def report_build(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    """Build a structured report. Markdown keeps each citation next to its claim."""
    kind = payload.get("kind")
    if not kind:
        raise HTTPException(422, "send {'kind': ...}")
    try:
        result = report_export.build_report(
            kind,
            slug=payload.get("slug"),
            summary=payload.get("summary") or {},
            proposed_drugs=payload.get("proposed_drugs"),
            lang=payload.get("lang") or "en",
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    _audit(request, "derm.report", {"kind": kind, "slug": payload.get("slug")})
    return result


# --------------------------------------------------------------------------- #
# Comparison
# --------------------------------------------------------------------------- #

@router.get("/compare/conditions")
def compare_conditions(slugs: str = Query(..., description="comma-separated slugs, 2-4")) -> dict[str, Any]:
    """Compare conditions. A row only reads as a difference when all answered."""
    requested = [s.strip() for s in slugs.split(",") if s.strip()]
    try:
        return comparison.compare_conditions(requested)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.get("/compare/medications")
def compare_medications(ids: str = Query(..., description="comma-separated drug ids, 2-4")) -> dict[str, Any]:
    """Compare medications on the fields the seed holds, with no extrapolation."""
    requested = [s.strip() for s in ids.split(",") if s.strip()]
    try:
        return comparison.compare_medications(requested)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


# --------------------------------------------------------------------------- #
# The seven-section disease dossier
#
# One disease in, the same seven sections out, always in the same order.
# `{identifier}` accepts a slug (`plaque-psoriasis`), an ICD-10 code (`L40.0`),
# a name in either language, or any code in the 12,246-code catalogue. A code
# with no authored profile still answers — its sections are live-only and are
# labelled `catalogue_only: true` so the caller can say so.
# --------------------------------------------------------------------------- #

@router.get("/dossier/sections")
def dossier_sections() -> dict[str, Any]:
    """The fixed seven-section contract, its order, and every 'why empty' reason.

    Served separately so a client can render the shell — headings, order, counts
    — before any disease is chosen, and so the contract is testable on its own.
    """
    from app.integrations import disease_dossier as dossier

    return dossier.section_index()


@router.get("/dossier/route/{identifier:path}")
def dossier_route(
    identifier: str,
    response: Response,
    live: bool = Query(False),
    specialty: str | None = Query(None),
) -> dict[str, Any]:
    """The seven sections *and the route that produced them*.

    `/dossier/{identifier}` answers "what are the sections". This answers "how did
    you get them, and which sources did you actually ask" — the difference
    matters when a section is empty, because the route says whether the source
    failed or was never applicable.

    Kept beside the dossier routes rather than in `/providers` because it is a
    disease question, not a registry question; the registry is *consulted* here,
    not served.
    """
    from app.integrations import disease_router

    result = disease_router.build_routed(identifier, live=live, specialty=specialty)
    if result is None:
        raise HTTPException(404, f"no disease resolves from {identifier!r}")
    # Same reasoning as the dossier route above: a cached live response carries a
    # `retrieved_at` that predates the deploy, which misrepresents freshness.
    response.headers["Cache-Control"] = "no-store" if live else "public, max-age=300"
    return result.as_dict()


@router.get("/dossier/{identifier:path}")
def dossier_for_disease(
    request: Request,
    identifier: str,
    live: bool = Query(True, description="fetch current sources; false returns curated content only"),
    section: str | None = Query(None, description="return only one section key"),
    response: Response = None,  # type: ignore[assignment]
) -> dict[str, Any]:
    """Build the classified, up-to-date dossier for one disease."""
    from app.integrations import disease_dossier as dossier

    result = dossier.build_dossier(identifier, live=live)
    if result is None:
        raise HTTPException(
            404,
            {
                "error": "no such disease",
                "identifier": identifier,
                "hint": ("Try a slug, an ICD-10 code such as L40.0, or a name. "
                         "Use /dermatology/dossier/search to find a code."),
                "error_fa": "چنین بیماری‌ای یافت نشد.",
                "hint_fa": "اسلاگ، کد ICD-10 مانند L40.0 یا نام بیماری را امتحان کنید.",
            },
        )

    _audit(request, "derm.dossier", {
        "slug": result["slug"], "live": live,
        "statuses": {s["key"]: s["status"] for s in result["sections"]},
    })

    # A live dossier must not be cached by the CDN. `retrieved_at` is the whole
    # point of the feature, and a cached response serves yesterday's timestamp as
    # if it were this request's — which is exactly what happened when this route
    # was first verified: two calls ten minutes apart returned byte-identical
    # bodies whose `retrieved_at` predated a redeploy. The curated-only variant is
    # deterministic, so it may be cached briefly.
    if response is not None:
        response.headers["Cache-Control"] = (
            "no-store" if live else "public, max-age=300"
        )

    if section:
        wanted = next((s for s in result["sections"] if s["key"] == section), None)
        if wanted is None:
            raise HTTPException(
                404,
                {"error": "unknown section", "section": section,
                 "valid": [s["key"] for s in result["sections"]]},
            )
        return {
            "slug": result["slug"],
            "name_en": result["name_en"],
            "name_fa": result["name_fa"],
            "icd10": result["icd10"],
            "section": wanted,
            "generated_at": result["generated_at"],
            "disclaimer_fa": result["disclaimer_fa"],
            "disclaimer_en": result["disclaimer_en"],
        }

    return result


@router.get("/dossier/search/{query:path}")
def dossier_search(query: str, limit: int = Query(12, ge=1, le=50)) -> dict[str, Any]:
    """Find a disease in the ICD-10 catalogue, in English or Persian.

    The Persian index covers 1,497 of 12,246 codes. A Persian query that matches
    nothing says so, with the coverage figure — it does not quietly return
    English results as if they were the Persian answer.
    """
    from app.integrations import disease_dossier as dossier

    hits = dossier.catalogue_search(query, limit=limit)
    return {
        "query": query,
        "count": len(hits),
        "items": hits,
        "persian_coverage": {
            "codes": 12246,
            "with_persian_title": len(dossier._icd_fa()),
            "fraction": round(len(dossier._icd_fa()) / 12246, 4),
        },
        "note_en": ("A Persian query only matches codes that have a Persian title in this "
                    "repository. A miss means the title is missing here, not that the "
                    "disease does not exist."),
        "note_fa": ("جست‌وجوی فارسی فقط کدهایی را می‌یابد که عنوان فارسی در این مخزن دارند. "
                    "نبودِ نتیجه یعنی عنوان فارسی اینجا موجود نیست، نه اینکه بیماری وجود ندارد."),
    }
