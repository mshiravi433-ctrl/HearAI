"""External source connectors for FBT Dermatology Intelligence.

Every connector here does one of two things and says which:

* it reaches a live endpoint and returns real data, or
* it records that it could not, and the caller degrades to a declared absence.

There is no third behaviour — a connector never returns invented data to look
productive. That matters more here than in most systems, because the largest data
gap in this file is Iranian drug availability, and a fabricated Iranian brand
name is the single most damaging thing this module could emit: a clinician reads
it off the screen and repeats it at a pharmacy.

Design notes
------------
* **httpx, short timeouts, one attempt.** A slow third party must not hold a
  request thread. Callers get a structured failure immediately.
* **No credentials in the repository.** Sources that need a licence are not
  attempted at all; `source_registry` reports them as `requires_licence`.
* **The registry is the source of truth for what is claimed.** If a source is
  not in `source-registry.json` with status `api_reachable` or `integrated`,
  no code path may present it as live.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx

_HERE = Path(__file__).resolve()
#: parents[4] is the repository root for this file's depth
#: (app/integrations/ → app/ → api/ → apps/ → repo). The same off-by-one is
#: documented in core/knowledge.py, which sits one level shallower.
_REPO_ROOT = _HERE.parents[4]
_REGISTRY_PATH = _REPO_ROOT / "data" / "seed" / "source-registry.json"

#: Timeout for a third-party call. Deliberately short: the caller has a fallback.
_TIMEOUT = httpx.Timeout(8.0, connect=5.0)

#: A browser-ish UA. Several government endpoints reject the default httpx agent.
_HEADERS = {
    "User-Agent": "FBT-Dermatology/1.0 (clinical decision support; +https://HearAI.example)",
    "Accept": "application/json",
}


@dataclass
class SourceResult:
    """Outcome of one connector call, successful or not.

    `ok=False` always carries a reason. The reason is surfaced to the client so
    a clinician can tell "the drug is not in the label database" apart from
    "we could not reach the label database", which are very different facts.
    """

    source_id: str
    ok: bool
    data: Any = None
    error: str = ""
    latency_ms: int = 0
    endpoint: str = ""
    fetched_at: str = ""
    #: Set when the payload was truncated or reduced before returning.
    note: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "ok": self.ok,
            "error": self.error,
            "latency_ms": self.latency_ms,
            "endpoint": self.endpoint,
            "fetched_at": self.fetched_at,
            "note": self.note,
            **({"extra": self.extra} if self.extra else {}),
        }


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


@lru_cache(maxsize=1)
def source_registry() -> dict[str, Any]:
    """The declared integration state of every source.

    Loaded once. If the file is missing the registry is empty and every lookup
    reports `unknown`, which callers must treat as 'not integrated'.
    """
    try:
        return json.loads(_REGISTRY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"version": "missing", "sources": []}


def registry_status(source_id: str) -> str:
    for src in source_registry().get("sources", []):
        if src.get("id") == source_id:
            return str(src.get("status", "unknown"))
    return "unknown"


def is_live(source_id: str) -> bool:
    """True only for sources this build has actually called successfully."""
    return registry_status(source_id) in {"api_reachable", "integrated"}


def _get(source_id: str, url: str, params: dict[str, Any] | None = None) -> SourceResult:
    """One GET, one attempt, structured outcome."""
    if not is_live(source_id):
        # Refuse before touching the network. This is what stops a
        # `requires_licence` source from being quietly attempted with no key.
        return SourceResult(
            source_id=source_id,
            ok=False,
            endpoint=url,
            error=(
                f"source '{source_id}' is registered as "
                f"'{registry_status(source_id)}'; not called"
            ),
            fetched_at=_now(),
        )

    started = time.monotonic()
    try:
        with httpx.Client(timeout=_TIMEOUT, headers=_HEADERS, follow_redirects=True) as client:
            resp = client.get(url, params=params)
        ms = int((time.monotonic() - started) * 1000)
        if resp.status_code != 200:
            return SourceResult(
                source_id=source_id,
                ok=False,
                endpoint=str(resp.url),
                error=f"HTTP {resp.status_code}",
                latency_ms=ms,
                fetched_at=_now(),
            )
        return SourceResult(
            source_id=source_id,
            ok=True,
            data=resp.json(),
            endpoint=str(resp.url),
            latency_ms=ms,
            fetched_at=_now(),
        )
    except (httpx.HTTPError, json.JSONDecodeError, ValueError) as exc:
        ms = int((time.monotonic() - started) * 1000)
        return SourceResult(
            source_id=source_id,
            ok=False,
            endpoint=url,
            error=f"{type(exc).__name__}: {exc}"[:200],
            latency_ms=ms,
            fetched_at=_now(),
        )


# --------------------------------------------------------------------------- #
# openFDA — the primary pharmacology source
# --------------------------------------------------------------------------- #

#: Label sections we surface, with the bilingual reasoning a clinician sees.
_LABEL_SECTIONS: dict[str, tuple[str, str]] = {
    "indications_and_usage": ("approved indications", "اندیکاسیون‌های تأییدشده"),
    "dosage_and_administration": ("approved dosage", "دوز تأییدشده"),
    "contraindications": ("contraindications", "موارد منع مصرف"),
    "warnings_and_cautions": ("warnings and cautions", "هشدارها و احتیاط‌ها"),
    "boxed_warning": ("boxed warning", "هشدار جعبه‌ای"),
    "adverse_reactions": ("adverse reactions", "عوارض ناخواسته"),
    "drug_interactions": ("drug interactions", "تداخلات دارویی"),
    "use_in_specific_populations": (
        "use in specific populations",
        "مصرف در جمعیت‌های خاص",
    ),
    "pregnancy": ("pregnancy", "بارداری"),
    "nursing_mothers": ("nursing mothers", "مادران شیرده"),
    "pediatric_use": ("paediatric use", "مصرف کودکان"),
    "geriatric_use": ("geriatric use", "مصرف سالمندان"),
}


def openfda_label(generic_name: str) -> SourceResult:
    """Fetch the current US SPL label for a generic name.

    Returns the label sections verbatim. They are *not* paraphrased: a
    paraphrased dose is a new dose, and only the label's own words are
    defensible in a chart note.
    """
    result = _get(
        "openfda_label",
        "https://api.fda.gov/drug/label.json",
        {"search": f'openfda.generic_name:"{generic_name}"', "limit": 1},
    )
    if not result.ok:
        return result

    try:
        hit = result.data["results"][0]
    except (KeyError, IndexError, TypeError):
        return SourceResult(
            source_id="openfda_label",
            ok=False,
            endpoint=result.endpoint,
            error=f"no label matching generic name '{generic_name}'",
            latency_ms=result.latency_ms,
            fetched_at=result.fetched_at,
        )

    openfda = hit.get("openfda", {}) or {}
    sections: dict[str, str] = {}
    for key, (label_en, _label_fa) in _LABEL_SECTIONS.items():
        value = hit.get(key)
        if isinstance(value, list) and value:
            sections[key] = str(value[0])
        elif isinstance(value, str) and value:
            sections[key] = value

    return SourceResult(
        source_id="openfda_label",
        ok=True,
        data={
            "generic_name": generic_name,
            "brand_names": openfda.get("brand_name", []),
            "manufacturer": openfda.get("manufacturer_name", []),
            "route": openfda.get("route", []),
            "product_type": openfda.get("product_type", []),
            "sections": sections,
            "sections_meta": {
                k: {"label_en": v[0], "label_fa": v[1]} for k, v in _LABEL_SECTIONS.items()
            },
            # The label's own revision date — this is what makes a dose citable.
            "effective_time": hit.get("effective_time"),
            "spl_set_id": hit.get("set_id"),
            "id": hit.get("id"),
        },
        endpoint=result.endpoint,
        latency_ms=result.latency_ms,
        fetched_at=result.fetched_at,
        note=(
            "US labelling. A product licensed in Iran may carry different "
            "indications and doses; do not transfer this text across jurisdictions."
        ),
    )


# --------------------------------------------------------------------------- #
# RxNorm — naming and strengths
# --------------------------------------------------------------------------- #

def rxnorm_strengths(generic_name: str, limit: int = 40) -> SourceResult:
    """Ingredient-normalised dose forms and strengths for a name."""
    result = _get(
        "rxnorm",
        "https://rxnav.nlm.nih.gov/REST/drugs.json",
        {"name": generic_name},
    )
    if not result.ok:
        return result

    groups = (result.data or {}).get("drugGroup", {}).get("conceptGroup", []) or []
    products: list[dict[str, str]] = []
    for group in groups:
        tty = group.get("tty")
        if tty not in {"SCD", "SBD", "GPCK", "BPCK"}:
            # Ingredient (IN), branded ingredient (BN), dose form (DF), etc.
            continue
        for prop in group.get("conceptProperties", []) or []:
            products.append(
                {
                    "rxcui": str(prop.get("rxcui", "")),
                    "name": str(prop.get("name", "")),
                    "tty": str(tty),
                }
            )
            if len(products) >= limit:
                break
        if len(products) >= limit:
            break

    return SourceResult(
        source_id="rxnorm",
        ok=True,
        data={"name": generic_name, "products": products, "count": len(products)},
        endpoint=result.endpoint,
        latency_ms=result.latency_ms,
        fetched_at=result.fetched_at,
        note=(
            "RxNorm is a naming system, not a dosing authority: a strength "
            "existing here says nothing about appropriateness for a patient."
        ),
    )


# --------------------------------------------------------------------------- #
# PubChem — chemistry, used for both drugs and phytotherapy
# --------------------------------------------------------------------------- #

def pubchem_compound(name: str) -> SourceResult:
    props = "MolecularFormula,MolecularWeight,IUPACName,CanonicalSMILES"
    result = _get(
        "pubchem",
        f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{name}/property/{props}/JSON",
    )
    if not result.ok:
        return result
    try:
        row = result.data["PropertyTable"]["Properties"][0]
    except (KeyError, IndexError, TypeError):
        return SourceResult(
            source_id="pubchem",
            ok=False,
            endpoint=result.endpoint,
            error=f"no compound named '{name}'",
            fetched_at=result.fetched_at,
        )
    return SourceResult(
        source_id="pubchem",
        ok=True,
        data=row,
        endpoint=result.endpoint,
        latency_ms=result.latency_ms,
        fetched_at=result.fetched_at,
        note="Chemistry only — a molecular formula carries no therapeutic claim.",
    )


# --------------------------------------------------------------------------- #
# Research — literature and trials
# --------------------------------------------------------------------------- #

def europepmc_search(
    query: str,
    *,
    page_size: int = 10,
    since_year: int | None = None,
    open_access_only: bool = False,
) -> SourceResult:
    """Literature search returning PMID, DOI, journal, year and abstract."""
    q = query
    if since_year:
        q += f" AND (FIRST_PDATE:[{since_year}-01-01 TO 2030-12-31])"
    if open_access_only:
        q += " AND OPEN_ACCESS:Y"

    result = _get(
        "europepmc",
        "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
        {
            "query": q,
            "format": "json",
            "pageSize": min(max(page_size, 1), 50),
            "resultType": "core",
            "sort": "CITED desc",
        },
    )
    if not result.ok:
        return result

    rows = (result.data or {}).get("resultList", {}).get("result", []) or []
    papers: list[dict[str, Any]] = []
    for row in rows:
        papers.append(
            {
                "pmid": row.get("pmid"),
                "pmcid": row.get("pmcid"),
                "doi": row.get("doi"),
                "title": row.get("title"),
                "authors": row.get("authorString"),
                "journal": (row.get("journalInfo") or {}).get("journal", {}).get("title")
                or row.get("journalTitle"),
                "year": row.get("pubYear"),
                "pub_type": (row.get("pubTypeList") or {}).get("pubType", []),
                "is_open_access": row.get("isOpenAccess") == "Y",
                "cited_by": row.get("citedByCount"),
                # Kept so the UI can say "abstract only" honestly rather than
                # implying the full paper was read.
                "abstract": (row.get("abstractText") or "")[:2000] or None,
                "url": (
                    f"https://doi.org/{row['doi']}"
                    if row.get("doi")
                    else (f"https://pubmed.ncbi.nlm.nih.gov/{row.get('pmid')}/" if row.get("pmid") else None)
                ),
            }
        )

    return SourceResult(
        source_id="europepmc",
        ok=True,
        data={"query": query, "hit_count": (result.data or {}).get("hitCount"), "papers": papers},
        endpoint=result.endpoint,
        latency_ms=result.latency_ms,
        fetched_at=result.fetched_at,
        note=(
            "Abstracts only unless the article is open access. A conclusion "
            "stated in an abstract is not a substitute for reading the paper."
        ),
    )


def clinicaltrials_search(
    condition: str,
    *,
    page_size: int = 10,
    phase: str | None = None,
) -> SourceResult:
    """Registered trials for a condition. Never a treatment recommendation."""
    params: dict[str, Any] = {
        "query.cond": condition,
        "pageSize": min(max(page_size, 1), 50),
        "fields": (
            "NCTId,BriefTitle,Phase,OverallStatus,StartDate,CompletionDate,"
            "LeadSponsorName,Condition,InterventionName,EnrollmentCount"
        ),
    }
    if phase:
        params["filter.advanced"] = f"AREA[Phase]{phase}"

    result = _get("clinicaltrials", "https://clinicaltrials.gov/api/v2/studies", params)
    if not result.ok:
        return result

    studies = (result.data or {}).get("studies", []) or []
    trials: list[dict[str, Any]] = []
    for study in studies:
        proto = study.get("protocolSection", {}) or {}
        ident = proto.get("identificationModule", {}) or {}
        status = proto.get("statusModule", {}) or {}
        design = proto.get("designModule", {}) or {}
        sponsor = proto.get("sponsorCollaboratorsModule", {}) or {}
        arms = proto.get("armsInterventionsModule", {}) or {}
        nct = ident.get("nctId")
        trials.append(
            {
                "nct_id": nct,
                "title": ident.get("briefTitle"),
                "phase": (design.get("phases") or [None])[0],
                "status": status.get("overallStatus"),
                "start_date": (status.get("startDateStruct") or {}).get("date"),
                "completion_date": (status.get("completionDateStruct") or {}).get("date"),
                "sponsor": (sponsor.get("leadSponsor") or {}).get("name"),
                "conditions": proto.get("conditionsModule", {}).get("conditions", []),
                "interventions": [
                    i.get("name") for i in (arms.get("interventions") or []) if i.get("name")
                ],
                "enrollment": (design.get("enrollmentInfo") or {}).get("count"),
                "url": f"https://clinicaltrials.gov/study/{nct}" if nct else None,
                # Rendered with every row: a registered trial is not evidence.
                "evidence_status": "registered, not published — not a recommendation",
                "evidence_status_fa": "ثبت‌شده، منتشرنشده — توصیه نیست",
            }
        )

    return SourceResult(
        source_id="clinicaltrials",
        ok=True,
        data={"condition": condition, "trials": trials},
        endpoint=result.endpoint,
        latency_ms=result.latency_ms,
        fetched_at=result.fetched_at,
    )


# --------------------------------------------------------------------------- #
# Aggregate health — what is actually live right now
# --------------------------------------------------------------------------- #

def probe_sources(*, only: list[str] | None = None) -> list[dict[str, Any]]:
    """Ping each registered live source once and report reachability.

    Used by the source-status page and by automated source testing. Results are
    reported as observed, including failures.
    """
    probes: dict[str, tuple[str, dict[str, Any] | None]] = {
        "openfda_label": (
            "https://api.fda.gov/drug/label.json",
            {"search": 'openfda.generic_name:"hydrocortisone"', "limit": 1},
        ),
        "rxnorm": ("https://rxnav.nlm.nih.gov/REST/drugs.json", {"name": "hydrocortisone"}),
        "pubchem": (
            "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/urea/property/MolecularFormula/JSON",
            None,
        ),
        "europepmc": (
            "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
            {"query": "dermatology", "format": "json", "pageSize": 1, "resultType": "lite"},
        ),
        "clinicaltrials": (
            "https://clinicaltrials.gov/api/v2/studies",
            {"query.cond": "psoriasis", "pageSize": 1},
        ),
        "dailymed": (
            "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json",
            {"drug_name": "hydrocortisone", "pagesize": 1},
        ),
    }
    out: list[dict[str, Any]] = []
    for source_id, (url, params) in probes.items():
        if only and source_id not in only:
            continue
        started = time.monotonic()
        try:
            with httpx.Client(timeout=_TIMEOUT, headers=_HEADERS, follow_redirects=True) as client:
                resp = client.get(url, params=params)
            ms = int((time.monotonic() - started) * 1000)
            out.append(
                {
                    "source_id": source_id,
                    "reachable": resp.status_code == 200,
                    "http_status": resp.status_code,
                    "latency_ms": ms,
                    "registered_status": registry_status(source_id),
                    "checked_at": _now(),
                }
            )
        except httpx.HTTPError as exc:
            out.append(
                {
                    "source_id": source_id,
                    "reachable": False,
                    "http_status": None,
                    "latency_ms": int((time.monotonic() - started) * 1000),
                    "registered_status": registry_status(source_id),
                    "error": f"{type(exc).__name__}: {exc}"[:160],
                    "checked_at": _now(),
                }
            )
    return out
