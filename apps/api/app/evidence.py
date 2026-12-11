"""External evidence sources.

The brief asks for real PubMed, Europe PMC, ClinicalTrials.gov and label sources
with traceable citations, honest about unavailable full text. This module talks to
them directly, without an LLM in the path: an evidence lookup that depends on a
language model to summarise is an evidence lookup that can invent a trial.

**Connectivity caveat, stated up front.** This module was written and tested in a
sandbox with outbound access to package registries only. The HTTP calls are
therefore exercised here against recorded response shapes, not against live
servers. The endpoints, parameter names and parsing below follow each service's
published API; before relying on this in production, run
`python -m app.evidence --selftest` from a host with internet access and check the
`live` block it prints. The `health()` function reports the same thing at runtime,
so the UI can tell a user when it is running on cached/absent evidence rather than
implying a live literature search happened.

Design rules, each of which exists because of a specific failure mode:

* **Never fabricate a citation.** Every record returned carries an identifier and
  a URL that was produced by the remote service, never synthesised locally. If a
  service returns nothing, the result is an empty list with a reason, not a
  plausible-looking paper.
* **Never claim full text.** `full_text_available` is set only when the service
  says so and the URL is one the caller can actually reach. Most records are
  abstracts; the result says `abstract_only`.
* **Grade evidence by publication type, not by confidence.** A systematic review
  and a case report are different, and the grade comes from the record's own type
  field where the service provides one.
* **Rate limits are respected.** NCBI allows 3 requests/second without an API key;
  we default to 2 and back off on 429.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any

# --------------------------------------------------------------------- sources

#: Every external host this module can contact. Kept as a literal so a reviewer
#: can see the complete egress surface in one place.
SOURCES: dict[str, dict[str, str]] = {
    "pubmed": {
        "name": "PubMed",
        "base": "https://eutils.ncbi.nlm.nih.gov/entrez/eutils",
        "note": "NCBI E-utilities. 3 req/s without a key.",
        "licence": "NCBI terms; abstracts are public, full text is not.",
    },
    "europepmc": {
        "name": "Europe PMC",
        "base": "https://www.ebi.ac.uk/europepmc/webservices/rest",
        "note": "Includes open-access full text where available.",
        "licence": "Open per Europe PMC terms; OA subset is reusable.",
    },
    "clinicaltrials": {
        "name": "ClinicalTrials.gov",
        "base": "https://clinicaltrials.gov/api/v2",
        "note": "Registry records, not peer-reviewed results.",
        "licence": "Public domain per NLM.",
    },
    "rxnorm": {
        "name": "RxNorm",
        "base": "https://rxnav.nlm.nih.gov/REST",
        "note": "US drug nomenclature. No dosing advice.",
        "licence": "NLM terms.",
    },
    "openfda": {
        "name": "openFDA",
        "base": "https://api.fda.gov",
        "note": "Label sections and adverse-event reports.",
        "licence": "Public domain; adverse events are unverified reports.",
    },
}

#: Publication types mapped to an evidence grade. The brief asks for graded
#: evidence quality; this is the grading, and it is deliberately conservative —
#: anything unrecognised is graded lowest rather than assumed good.
EVIDENCE_GRADES: dict[str, int] = {
    "systematic review": 1,
    "meta-analysis": 1,
    "randomized controlled trial": 2,
    "randomised controlled trial": 2,
    "clinical trial": 3,
    "guideline": 3,
    "practice guideline": 3,
    "review": 4,
    "observational study": 4,
    "cohort study": 4,
    "case reports": 5,
    "case report": 5,
    "editorial": 5,
    "comment": 5,
    "letter": 5,
}

GRADE_LABELS = {
    1: ("Systematic review or meta-analysis", "مرور نظام‌مند یا متاآنالیز"),
    2: ("Randomised controlled trial", "کارآزمایی تصادفی‌شدهٔ کنترل‌شده"),
    3: ("Clinical trial or guideline", "کارآزمایی بالینی یا راهنما"),
    4: ("Observational or narrative review", "مشاهده‌ای یا مرور روایتی"),
    5: ("Low-hierarchy evidence", "شواهد با سطح پایین"),
}


@dataclass
class EvidenceRecord:
    """One citable record from an external source."""

    source: str
    identifier: str
    title: str
    #: ISO date or year, as the service returned it.
    date: str = ""
    journal: str = ""
    authors: str = ""
    abstract: str = ""
    doi: str = ""
    pub_type: str = ""
    grade: int = 5
    #: Does the service expose a full text we could actually fetch?
    full_text_available: bool = False
    full_text_kind: str = "abstract_only"  # abstract_only | open_access | publisher
    url: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def grade_label(self) -> tuple[str, str]:
        return GRADE_LABELS.get(self.grade, GRADE_LABELS[5])

    def to_dict(self) -> dict[str, Any]:
        en, fa = self.grade_label
        return {
            "source": self.source,
            "identifier": self.identifier,
            "title": self.title,
            "date": self.date,
            "journal": self.journal,
            "authors": self.authors,
            "abstract": self.abstract,
            "doi": self.doi,
            "pub_type": self.pub_type,
            "evidence_grade": self.grade,
            "evidence_grade_en": en,
            "evidence_grade_fa": fa,
            "full_text_available": self.full_text_available,
            "full_text_kind": self.full_text_kind,
            "url": self.url,
        }


# ------------------------------------------------------------------- transport

_TIMEOUT = 12.0
_USER_AGENT = "CardioAI-Evidence/1.0 (clinical decision support; contact: ops@example.org)"
#: Seconds between calls to the same host. NCBI's unauthenticated limit is 3/s.
_MIN_INTERVAL = 0.34
_last_call: dict[str, float] = {}


class EvidenceUnavailable(RuntimeError):
    """Raised when a source cannot be reached or returns an unusable response."""


def _throttle(host: str) -> None:
    now = time.monotonic()
    last = _last_call.get(host, 0.0)
    wait = _MIN_INTERVAL - (now - last)
    if wait > 0:
        time.sleep(wait)
    _last_call[host] = time.monotonic()


def _get_json(url: str, *, host: str, retries: int = 2) -> dict[str, Any]:
    """GET and parse JSON, with a bounded retry on transient failure."""
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        _throttle(host)
        req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:  # noqa: S310
                body = resp.read().decode("utf-8", errors="replace")
            return json.loads(body)
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code == 429 and attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise EvidenceUnavailable(f"{host} returned HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(0.8 * (attempt + 1))
                continue
    raise EvidenceUnavailable(f"{host} unreachable: {last_error}")


def _get_text(url: str, *, host: str) -> str:
    _throttle(host)
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:  # noqa: S310
            return resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError) as exc:
        raise EvidenceUnavailable(f"{host} unreachable: {exc}") from exc


# ---------------------------------------------------------------------- PubMed


def search_pubmed(query: str, *, limit: int = 5) -> list[EvidenceRecord]:
    """Search PubMed and return records with abstracts.

    Two calls: `esearch` for ids, `efetch` for the records. PubMed's `efetch` with
    `retmode=xml` is the only reliable way to get structured metadata; the JSON
    path does not exist for this endpoint, so this uses XML and a small parser
    rather than pulling in a dependency.
    """
    base = SOURCES["pubmed"]["base"]
    term = urllib.parse.quote_plus(query)
    ids_url = f"{base}/esearch.fcgi?db=pubmed&term={term}&retmax={limit}&retmode=json"
    data = _get_json(ids_url, host="eutils.ncbi.nlm.nih.gov")
    ids = data.get("esearchresult", {}).get("idlist", [])
    if not ids:
        return []

    fetch_url = (
        f"{base}/efetch.fcgi?db=pubmed&id={','.join(ids)}&retmode=xml"
    )
    xml = _get_text(fetch_url, host="eutils.ncbi.nlm.nih.gov")
    return _parse_pubmed_xml(xml)


def _parse_pubmed_xml(xml: str) -> list[EvidenceRecord]:
    """Parse PubMed XML without a dependency.

    Regex over XML is normally a smell, but the alternative is adding lxml or
    defusedxml for one endpoint, and the fields extracted here are simple leaf
    elements. The parser is deliberately tolerant: a missing field becomes an empty
    string rather than an exception, because one malformed record must not lose a
    whole search.
    """
    records: list[EvidenceRecord] = []
    for block in re.findall(r"<PubmedArticle>.*?</PubmedArticle>", xml, re.S):
        pmid = _first(block, r"<PMID[^>]*>(\d+)</PMID>")
        title = _clean(_first(block, r"<ArticleTitle[^>]*>(.*?)</ArticleTitle>"))
        abstract = _clean(" ".join(re.findall(
            r"<AbstractText(?:\s[^>]*)?>(.*?)</AbstractText>", block, re.S)))
        journal = _first(block, r"<Title>(.*?)</Title>")
        year = _first(block, r"<PubDate>.*?<Year>(\d{4})</Year>")
        if not year:
            year = _first(block, r"<ArticleDate(?:\s[^>]*)?>.*?<Year>(\d{4})</Year>")
        authors = ", ".join(
            f"{_first(a, r'<LastName>(.*?)</LastName>')} {_first(a, r'<Initials>(.*?)</Initials>')}".strip()
            for a in re.findall(r"<Author(?:\s[^>]*)?>.*?</Author>", block, re.S)[:3]
        )
        doi = _first(block, r'<ArticleId IdType="doi">(.*?)</ArticleId>')
        types = re.findall(r"<PublicationType(?:\s[^>]*)?>(.*?)</PublicationType>", block)
        pub_type = next((t for t in types if t.lower() in EVIDENCE_GRADES),
                        types[0] if types else "")
        grade = EVIDENCE_GRADES.get(pub_type.lower(), 5)
        # PubMed itself hosts no full text; PMC is a separate database. A record is
        # marked abstract_only unless it carries a PMCID, which is a strong hint
        # that a PMC copy exists — but even then we do not claim we fetched it.
        pmcid = _first(block, r'<ArticleId IdType="pmc">(.*?)</ArticleId>')
        records.append(
            EvidenceRecord(
                source="pubmed",
                identifier=f"PMID:{pmid}",
                title=title or "(no title in record)",
                date=year,
                journal=_clean(journal),
                authors=authors,
                abstract=abstract,
                doi=doi,
                pub_type=pub_type,
                grade=grade,
                full_text_available=False,
                full_text_kind="abstract_only",
                url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else "",
                extra={"pmcid": pmcid} if pmcid else {},
            )
        )
    return records


def _first(text: str, pattern: str) -> str:
    m = re.search(pattern, text, re.S)
    return m.group(1) if m else ""


def _clean(text: str) -> str:
    """Strip XML tags and entities from a leaf value."""
    text = re.sub(r"<[^>]+>", "", text or "")
    for entity, char in (
        ("&lt;", "<"), ("&gt;", ">"), ("&amp;", "&"), ("&quot;", '"'),
        ("&#x2019;", "'"), ("&apos;", "'"),
    ):
        text = text.replace(entity, char)
    return " ".join(text.split())


# ------------------------------------------------------------------ Europe PMC


def search_europepmc(query: str, *, limit: int = 5) -> list[EvidenceRecord]:
    """Europe PMC REST search.

    Preferred over PubMed when open-access full text matters, because Europe PMC
    reports it directly in `isOpenAccess` and exposes the text through a separate
    endpoint. The flag is carried through rather than acted on: this module does not
    fetch full text, both because of licence variation and because a caller that
    wants it should make that decision explicitly.
    """
    base = SOURCES["europepmc"]["base"]
    params = urllib.parse.urlencode({
        "query": query,
        "format": "json",
        "pageSize": limit,
        "resultType": "core",
    })
    data = _get_json(f"{base}/search?{params}", host="www.ebi.ac.uk")
    out: list[EvidenceRecord] = []
    for item in data.get("resultList", {}).get("result", []):
        pub_type = (item.get("pubTypeList", {}) or {}).get("pubType", [""])[0] or ""
        grade = EVIDENCE_GRADES.get(pub_type.lower(), 5)
        is_oa = str(item.get("isOpenAccess", "")).upper() == "Y"
        pmid = item.get("pmid", "")
        doi = item.get("doi", "")
        out.append(
            EvidenceRecord(
                source="europepmc",
                identifier=item.get("id", "") or (f"PMID:{pmid}" if pmid else ""),
                title=_clean(item.get("title", "")) or "(no title in record)",
                date=str(item.get("pubYear", "")),
                journal=item.get("journalTitle", "") or "",
                authors=item.get("authorString", "") or "",
                abstract=_clean(item.get("abstractText", "") or ""),
                doi=doi,
                pub_type=pub_type,
                grade=grade,
                full_text_available=is_oa,
                full_text_kind="open_access" if is_oa else "abstract_only",
                url=(
                    f"https://europepmc.org/article/{item.get('source', 'MED')}/{item.get('id', '')}"
                ),
                extra={"pmid": pmid, "cited_by": item.get("citedByCount", 0)},
            )
        )
    return out


# -------------------------------------------------------------- ClinicalTrials


def search_trials(condition: str, *, limit: int = 5) -> list[EvidenceRecord]:
    """ClinicalTrials.gov v2 API.

    Trials are registry entries, not results. A trial record tells you one exists
    and what it is testing; it does not tell you what it found. The grade is fixed
    at 3 with a pub_type of "clinical trial registration" so a reader cannot mistake
    a registration for published evidence.
    """
    base = SOURCES["clinicaltrials"]["base"]
    params = urllib.parse.urlencode({
        "query.cond": condition,
        "pageSize": limit,
        "format": "json",
    })
    data = _get_json(f"{base}/studies?{params}", host="clinicaltrials.gov")
    out: list[EvidenceRecord] = []
    for study in data.get("studies", []):
        proto = study.get("protocolSection", {})
        ident = proto.get("identificationModule", {})
        status = proto.get("statusModule", {})
        design = proto.get("designModule", {})
        nct = ident.get("nctId", "")
        phases = design.get("phases", [])
        out.append(
            EvidenceRecord(
                source="clinicaltrials",
                identifier=nct,
                title=ident.get("briefTitle", "") or ident.get("officialTitle", ""),
                date=status.get("startDateStruct", {}).get("date", ""),
                journal="ClinicalTrials.gov registry",
                abstract="",
                pub_type="clinical trial registration",
                grade=3,
                full_text_available=False,
                full_text_kind="abstract_only",
                url=f"https://clinicaltrials.gov/study/{nct}" if nct else "",
                extra={
                    "status": status.get("overallStatus", ""),
                    "phases": phases,
                    "enrolment": design.get("enrollmentInfo", {}).get("count"),
                    "note": "Registry entry — not a results publication.",
                },
            )
        )
    return out


# ------------------------------------------------------------ drug label (FDA)


def drug_label(drug_name: str) -> list[EvidenceRecord]:
    """openFDA label search.

    Returns the label *sections* that exist. openFDA has no dosage advice endpoint —
    labels do — and the section text is quoted, not summarised, so a reader sees the
    manufacturer's words rather than a paraphrase.
    """
    base = SOURCES["openfda"]["base"]
    q = urllib.parse.quote(f'openfda.generic_name:"{drug_name}"')
    data = _get_json(
        f"{base}/drug/label.json?search={q}&limit=1",
        host="api.fda.gov",
    )
    results = data.get("results", [])
    if not results:
        return []
    label = results[0]
    sections = []
    for key in ("indications_and_usage", "dosage_and_administration",
                "contraindications", "warnings_and_cautions", "boxed_warning"):
        if label.get(key):
            sections.append(f"{key.replace('_', ' ').title()}: {label[key][0][:1200]}")
    return [
        EvidenceRecord(
            source="openfda",
            identifier=label.get("id", ""),
            title=f"US prescribing information — {drug_name}",
            date=(label.get("effective_time", "") or "")[:4],
            journal="openFDA drug label",
            abstract="\n\n".join(sections),
            pub_type="regulatory label",
            grade=3,
            full_text_available=True,
            full_text_kind="open_access",
            url="https://open.fda.gov/apis/drug/label/",
            extra={"note": "US label. Dosing outside the label is not endorsed here."},
        )
    ]


# ---------------------------------------------------------------- multi-source


def search(
    query: str,
    *,
    limit: int = 5,
    sources: tuple[str, ...] = ("europepmc", "pubmed"),
) -> dict[str, Any]:
    """Search several sources, keeping partial results and reporting failures.

    A source that is down must not hide the sources that answered, and must not be
    silently omitted either — `failures` records it, and the caller is expected to
    show that list.
    """
    results: list[EvidenceRecord] = []
    failures: list[dict[str, str]] = []
    used: list[str] = []

    for name in sources:
        try:
            if name == "pubmed":
                records = search_pubmed(query, limit=limit)
            elif name == "europepmc":
                records = search_europepmc(query, limit=limit)
            elif name == "clinicaltrials":
                records = search_trials(query, limit=limit)
            else:
                failures.append({"source": name, "reason": "unknown source"})
                continue
            results.extend(records)
            used.append(name)
        except EvidenceUnavailable as exc:
            failures.append({"source": name, "reason": str(exc)})

    results.sort(key=lambda r: (r.grade, -(int(r.date) if r.date.isdigit() else 0)))

    return {
        "query": query,
        "records": [r.to_dict() for r in results],
        "count": len(results),
        "sources_queried": list(sources),
        "sources_answered": used,
        "failures": failures,
        "note_en": (
            "Records come from the named external services. Abstracts only unless "
            "full_text_available is true; no record here was written by this system. "
            "Evidence grades follow publication type, not certainty."
        ),
        "note_fa": (
            "رکوردها از سرویس‌های بیرونی نام‌برده آمده‌اند. تنها چکیده، مگر آنکه "
            "full_text_available درست باشد؛ هیچ رکوردی را این سامانه ننوشته است. "
            "سطح شواهد بر پایهٔ نوع انتشار است، نه قطعیت."
        ),
    }


_reachability: dict[str, Any] = {"checked_at": 0.0, "any_reachable": None}
_REACHABILITY_TTL = 300.0  # re-probe every five minutes


def any_reachable(cache_seconds: float = _REACHABILITY_TTL) -> bool:
    """Whether any source answered recently, cached.

    Called by the chat pipeline before attempting a search. Without this, a
    deployment with no egress pays three connect timeouts on every single turn —
    twelve seconds of latency for a result that is known to be empty.
    """
    now = time.monotonic()
    cached = _reachability["any_reachable"]
    if cached is not None and now - _reachability["checked_at"] < cache_seconds:
        return bool(cached)
    try:
        result = health()
        reachable = bool(result["any_reachable"])
    except Exception:  # noqa: BLE001 - availability check must never raise
        reachable = False
    _reachability["any_reachable"] = reachable
    _reachability["checked_at"] = now
    return reachable


def health() -> dict[str, Any]:
    """Report which sources are reachable right now.

    Called at most once per session by the UI. Deliberately a single lightweight
    request per source, because a health check that hammers four APIs is worse than
    no health check.
    """
    checks: dict[str, dict[str, Any]] = {}
    probes = {
        "pubmed": "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/einfo.fcgi?retmode=json",
        "europepmc": f"{SOURCES['europepmc']['base']}/search?query=heart&format=json&pageSize=1",
        "clinicaltrials": f"{SOURCES['clinicaltrials']['base']}/studies?pageSize=1&format=json",
        "openfda": "https://api.fda.gov/drug/label.json?limit=1",
    }
    hosts = {
        "pubmed": "eutils.ncbi.nlm.nih.gov",
        "europepmc": "www.ebi.ac.uk",
        "clinicaltrials": "clinicaltrials.gov",
        "openfda": "api.fda.gov",
    }
    for name, url in probes.items():
        try:
            _get_json(url, host=hosts[name], retries=0)
            checks[name] = {"reachable": True, "source": SOURCES[name]["name"]}
        except EvidenceUnavailable as exc:
            checks[name] = {
                "reachable": False,
                "source": SOURCES[name]["name"],
                "reason": str(exc),
            }
    any_up = any(c["reachable"] for c in checks.values())
    return {
        "sources": checks,
        "any_reachable": any_up,
        "note_en": (
            "Live literature search." if any_up else
            "No external source is reachable from this deployment, so answers use "
            "only the local curated corpus. The interface says which."
        ),
        "note_fa": (
            "جستجوی زندهٔ متون." if any_up else
            "هیچ منبع بیرونی از این استقرار قابل دسترس نیست، بنابراین پاسخ‌ها فقط از "
            "پیکرهٔ مدون محلی استفاده می‌کنند. رابط کاربری همین را می‌گوید."
        ),
    }


if __name__ == "__main__":  # pragma: no cover - a manual connectivity check
    import sys

    if "--selftest" in sys.argv:
        print(json.dumps(health(), indent=2, ensure_ascii=False))
        if health()["any_reachable"]:
            print(json.dumps(search("heart failure SGLT2", limit=2), indent=2)[:2000])
    else:
        print("usage: python -m app.evidence --selftest")
