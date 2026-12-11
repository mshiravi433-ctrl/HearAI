"""The seven-section disease dossier.

A clinician asks about a disease and gets the same seven sections, in the same
order, every time:

    1. خلاصه بیماری            summary
    2. اپیدمیولوژی             epidemiology
    3. پروتکل درمانی           treatment protocol
    4. بافت‌شناسی              histopathology
    5. آزمایشات بیماری         laboratory investigations
    6. گسترش در جمعیت خاص      spread in special populations
    7. عکس                     images

Fixed keys are the point. A free-form answer that happens to mention treatment
cannot be compared between diseases, cannot be audited, and cannot show what is
missing. Here every section is a slot with a declared status, so the answer to
"what do we not know about this disease?" is a field, not a hunt.

Three rules make this honest
----------------------------
1. **A section is never empty and never invented.** Every section resolves to
   exactly one status: `sourced`, `partial`, `not_available` or
   `not_attempted`. `not_available` carries a machine-readable reason and a
   human sentence, so a blank panel can never be mistaken for a clean result.

2. **Two kinds of content, labelled.** *Curated* rows come from the authored
   seed files and carry a citation that was verified when the seed was written.
   *Live* rows come from a source fetched during this request and carry the
   retrieval timestamp. They are never blended into one undifferentiated blob:
   a reader can always tell which is which, because the seed was verified on a
   date and the live fetch happened seconds ago.

3. **A live failure is reported as a failure.** If Europe PMC is down, the
   epidemiology section says "the literature index did not answer" — it does not
   silently fall back to the 2016 figure and let it look current. That
   distinction is the difference between a stale reference and a lie.

The module is deliberately request-scoped and side-effect free: it opens no
connection at import time, and every network call is wrapped so an outage costs
a section its freshness, never the whole dossier.
"""

from __future__ import annotations

import html
import json
import re
import time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx

_HERE = Path(__file__).resolve()
#: app/integrations/disease_dossier.py → repo root is parents[4]
#: (app/integrations/ → app/ → api/ → apps/ → repo), same as connectors.py.
_REPO = _HERE.parents[4]
_SEED = _REPO / "data" / "seed"

_TIMEOUT = httpx.Timeout(9.0, connect=5.0)

#: A browser-ish UA. Several government endpoints reject the default httpx agent.
_HEADERS = {
    "User-Agent": "FBT-Dermatology/1.0 (clinical decision support; +https://HearAI.example)",
    "Accept": "application/json, text/html;q=0.8",
}

# --------------------------------------------------------------------------- #
# The seven sections — the contract
# --------------------------------------------------------------------------- #

#: Fixed, ordered. The index is the display order and is part of the API
#: contract; nothing may reorder or rename these without versioning the route.
SECTIONS: tuple[dict[str, str], ...] = (
    {
        "key": "summary",
        "order": "1",
        "title_fa": "خلاصه بیماری",
        "title_en": "Disease summary",
        "icon": "○",
    },
    {
        "key": "epidemiology",
        "order": "2",
        "title_fa": "اپیدمیولوژی",
        "title_en": "Epidemiology",
        "icon": "◐",
    },
    {
        "key": "treatment",
        "order": "3",
        "title_fa": "پروتکل درمانی",
        "title_en": "Treatment protocol",
        "icon": "◆",
    },
    {
        "key": "histopathology",
        "order": "4",
        "title_fa": "بافت‌شناسی",
        "title_en": "Histopathology",
        "icon": "▤",
    },
    {
        "key": "laboratory",
        "order": "5",
        "title_fa": "آزمایشات بیماری",
        "title_en": "Laboratory investigations",
        "icon": "◉",
    },
    {
        "key": "special_populations",
        "order": "6",
        "title_fa": "گسترش در جمعیت خاص",
        "title_en": "Spread in special populations",
        "icon": "◈",
    },
    {
        "key": "images",
        "order": "7",
        "title_fa": "عکس",
        "title_en": "Images",
        "icon": "▣",
    },
)

SECTION_KEYS: tuple[str, ...] = tuple(s["key"] for s in SECTIONS)

#: Reasons a section can be empty. Kept as codes so the UI can group and count
#: them, with a sentence for the human. Never a bare null.
REASONS: dict[str, tuple[str, str]] = {
    "no_curated_content": (
        "No authored, sourced content exists for this disease section yet.",
        "برای این بخش از این بیماری هنوز محتوای تألیف‌شده و منبعدار وجود ندارد.",
    ),
    "source_unreachable": (
        "The source that answers this section did not respond; the section is "
        "empty rather than filled with older material that would look current.",
        "منبعی که این بخش را پاسخ می‌دهد پاسخ نداد؛ بخش خالی مانده تا با مطالب "
        "قدیمی‌تری که به‌روز به نظر می‌رسد پر نشود.",
    ),
    "not_indexed": (
        "The disease name did not resolve to a chapter in the reference index.",
        "نام بیماری به فصلی در نمایهٔ مرجع نرسید.",
    ),
    "no_images_licensed": (
        "No image with a verified licence and caption is held for this disease.",
        "هیچ تصویری با مجوز و شرح تأییدشده برای این بیماری موجود نیست.",
    ),
    "no_matching_literature": (
        "The literature index answered but returned nothing for this query.",
        "نمایهٔ متون پاسخ داد اما برای این پرس‌وجو چیزی برنگرداند.",
    ),
    "live_only": (
        "This section is built from live sources only and returns nothing when "
        "they are not consulted. Switch to live mode to populate it.",
        "این بخش فقط از منابع زنده ساخته می‌شود و وقتی آن‌ها فراخوانی نشوند خالی "
        "می‌ماند. برای پر شدن، حالت زنده را فعال کنید.",
    ),
    "outside_scope": (
        "This section is not sourced for this source by design.",
        "این بخش برای این منبع، عامدانه تأمین نمی‌شود.",
    ),
}


def _reason(code: str, *, detail_fa: str = "", detail_en: str = "") -> dict[str, Any]:
    en, fa = REASONS.get(code, ("Not available.", "در دسترس نیست."))
    out = {"code": code, "en": detail_en or en, "fa": detail_fa or fa}
    return out


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# --------------------------------------------------------------------------- #
# Seed loading
# --------------------------------------------------------------------------- #

@lru_cache(maxsize=1)
def _registry() -> dict[str, Any]:
    try:
        return json.loads((_SEED / "source-registry.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"sources": [], "dossier_sections": []}


@lru_cache(maxsize=1)
def _registry_sources() -> dict[str, dict[str, Any]]:
    return {s["id"]: s for s in _registry().get("sources", []) if s.get("id")}


def _load(name: str) -> Any:
    try:
        return json.loads((_SEED / name).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


@lru_cache(maxsize=1)
def _profiles() -> list[dict[str, Any]]:
    return _load("dermatology.json") or []


@lru_cache(maxsize=1)
def _deep() -> dict[str, dict[str, Any]]:
    raw = _load("dermatology-deep.json") or {}
    return {c["slug"]: c for c in raw.get("conditions", []) if c.get("slug")}


@lru_cache(maxsize=1)
def _images() -> list[dict[str, Any]]:
    return _load("dermatology-images.json") or []


def profile(slug_or_icd: str) -> dict[str, Any] | None:
    """Resolve a slug, an ICD-10 code, or a disease name to a profile.

    Accepts `plaque-psoriasis`, `L40.0`, `l40`, `psoriasis` — case-insensitive.
    Returns None when nothing matches, and the caller turns that into a 404
    rather than a guessed profile.
    """
    if not slug_or_icd:
        return None
    key = slug_or_icd.strip().lower()
    # Whitespace-only input strips to the empty string, and `"" in cand` is True
    # for every candidate — so without this guard, a blank query scores every
    # alias equally and returns whichever profile happened to be first.
    if not key:
        return None

    for p in _profiles():
        if p.get("slug", "").lower() == key:
            return p

    # ICD-10, with or without the dot and any casing: L40.0 == l400 == L400
    flat = key.replace(".", "").replace(" ", "")
    for p in _profiles():
        icd = str(p.get("icd10", "")).lower().replace(".", "")
        if icd and (icd == flat or icd.split(".")[0] == flat):
            return p

    # Exact name, either language.
    for p in _profiles():
        if key in {str(p.get("name_en", "")).lower(), str(p.get("name_fa", ""))}:
            return p

    # Alias matching is *scored, not first-match*. An unscored `any(... in ...)`
    # scan is how "psoriasis" once resolved to atopic dermatitis: every profile
    # was tested against the same query, and the first profile whose alias list
    # was consulted won. Here the query is compared against each profile's own
    # names and aliases, the longest match wins, and a match must be at least
    # three characters so a short query cannot match half the catalogue.
    best: tuple[int, dict[str, Any]] | None = None
    for p in _profiles():
        candidates = [
            str(p.get("name_en", "")).lower(),
            str(p.get("name_fa", "")),
            str(p.get("slug", "")).replace("-", " "),
            *[a.lower() for a in _ALIASES.get(p.get("slug", ""), [])],
        ]
        for cand in candidates:
            if len(cand) < 3:
                continue
            # Whole-name match scores highest; substring match scores by length.
            score = len(cand) if cand == key else (len(cand) if key in cand else 0)
            if score and (best is None or score > best[0]):
                best = (score, p)
    return best[1] if best else None


#: Colloquial and Persian search terms that do not appear verbatim in the name.
_ALIASES: dict[str, list[str]] = {
    "atopic-dermatitis": ["eczema", "اگزما", "درماتیت آتوپیک"],
    "allergic-contact-dermatitis": ["contact allergy", "حساسیت تماسی"],
    "irritant-contact-dermatitis": ["irritant", "تحریکی"],
    "seborrheic-dermatitis": ["seborrheic", "سبورئیک", "شوره"],
    "nummular-eczema": ["discoid", "نومولار", "سکه‌ای"],
    "dyshidrotic-eczema": ["pompholyx", "دیشیدروتیک", "پومفولیکس"],
    "drug-induced-dermatitis": ["morbilliform", "دارویی", "موربیلی‌فرم"],
    "plaque-psoriasis": ["psoriasis", "پسوریازیس", "صدف"],
}


def all_profiles() -> list[dict[str, Any]]:
    """Every disease with an authored profile, for the index route."""
    out = []
    for p in _profiles():
        deep = _deep().get(p["slug"]) or {}
        out.append(
            {
                "slug": p["slug"],
                "name_en": p.get("name_en"),
                "name_fa": p.get("name_fa"),
                "icd10": p.get("icd10"),
                "sections_available": sum(
                    1 for k in ("summary", "epidemiology", "treatment", "histopathology")
                    if (deep.get(k) or p.get(f"{k if k != 'summary' else 'summary'}_en"))
                ),
                "has_deep_dive": bool(deep),
            }
        )
    return out


# --------------------------------------------------------------------------- #
# The wide catalogue — any ICD-10 code, not only the eight authored profiles
# --------------------------------------------------------------------------- #

@lru_cache(maxsize=1)
def _icd_catalog() -> dict[str, dict[str, Any]]:
    raw = _load("icd10-catalog.json") or {}
    #: Code without its dot, upper-cased, is the lookup key: L40.0 → L400.
    return {str(c["code"]).upper().replace(".", ""): c for c in raw.get("codes", []) if c.get("code")}


@lru_cache(maxsize=1)
def _icd_fa() -> dict[str, str]:
    """Persian code→title map.

    The seed nests the map under `names` alongside a `coverage` block; unwrap it
    here so callers get a flat `{code: title}` dict and a missing file degrades to
    an empty map rather than to a dict of metadata keys.
    """
    raw = _load("icd10-names-fa.json") or {}
    names = raw.get("names") if isinstance(raw, dict) else None
    return names if isinstance(names, dict) else (raw if isinstance(raw, dict) else {})


def profile_from_icd(code: str) -> dict[str, Any] | None:
    """Build a minimal profile from an ICD-10 catalogue code.

    This is how the dossier answers for a disease we have not authored. It is
    still a real profile — it carries the official code and title — but it has no
    curated rows, so its sections are sourced live or declared unavailable. The
    Persian title is only attached when the translation file actually holds one;
    it is never generated.
    """
    if not code:
        return None
    flat = str(code).upper().replace(".", "").strip()
    entry = _icd_catalog().get(flat)
    if entry is None:
        return None
    # Exact key first; the translation file may use either the dotted or flat form.
    fa = _icd_fa().get(entry["code"]) or _icd_fa().get(flat)
    return {
        "slug": f"icd-{flat.lower()}",
        "name_en": entry["title"],
        "name_fa": fa,
        "icd10": entry["code"],
        "category": "icd10_catalogue",
        "_catalogue": True,
    }


def resolve(identifier: str) -> dict[str, Any] | None:
    """Resolve any identifier to a profile: authored first, catalogue second.

    Authored profiles win because they carry curated rows. A code that only
    exists in the catalogue still resolves, with live-only sections.
    """
    p = profile(identifier)
    if p is not None:
        return p
    return profile_from_icd(identifier)


def catalogue_search(q: str, *, limit: int = 12) -> list[dict[str, Any]]:
    """Search the ICD-10 catalogue by title, English or Persian.

    Used by the "ask about any disease" box. Persian matches run through the
    translation file, which covers a minority of codes; a Persian query that
    matches nothing says so rather than silently returning English results as if
    they were the answer.
    """
    if not q or len(q.strip()) < 2:
        return []
    needle = q.strip().lower()
    fa_map = _icd_fa()
    hits: list[dict[str, Any]] = []
    for flat, entry in _icd_catalog().items():
        title = str(entry.get("title", ""))
        fa = fa_map.get(entry["code"]) or fa_map.get(flat) or ""
        if needle in title.lower() or (fa and needle in fa):
            hits.append(
                {
                    "code": entry["code"],
                    "title": title,
                    "title_fa": fa or None,
                    "chapter": entry.get("chapter"),
                    "has_authored_profile": bool(_authored_by_icd().get(flat)),
                }
            )
            if len(hits) >= limit:
                break
    return hits


@lru_cache(maxsize=1)
def _authored_by_icd() -> dict[str, dict[str, Any]]:
    return {
        str(p.get("icd10", "")).upper().replace(".", ""): p
        for p in _profiles()
        if p.get("icd10")
    }


# --------------------------------------------------------------------------- #
# HTTP — one GET, one attempt, never raises
# --------------------------------------------------------------------------- #

def _fetch_json(
    url: str,
    params: dict[str, Any] | None = None,
    *,
    timeout: float = 9.0,
) -> tuple[bool, Any, str, int]:
    """Return (ok, payload, error, latency_ms). Never raises."""
    started = time.monotonic()
    try:
        with httpx.Client(timeout=httpx.Timeout(timeout, connect=5.0), headers=_HEADERS,
                          follow_redirects=True) as client:
            resp = client.get(url, params=params)
        ms = int((time.monotonic() - started) * 1000)
        if resp.status_code != 200:
            return False, None, f"HTTP {resp.status_code}", ms
        try:
            return True, resp.json(), "", ms
        except (json.JSONDecodeError, ValueError):
            return False, None, "response was not JSON", ms
    except httpx.HTTPError as exc:
        return False, None, f"{type(exc).__name__}: {exc}"[:180], int(
            (time.monotonic() - started) * 1000
        )


def _fetch_text(url: str, *, timeout: float = 12.0) -> tuple[bool, str, str, int]:
    """Same contract as `_fetch_json`, for HTML sources."""
    started = time.monotonic()
    try:
        with httpx.Client(timeout=httpx.Timeout(timeout, connect=5.0),
                          headers={**_HEADERS, "Accept": "text/html"}, follow_redirects=True) as client:
            resp = client.get(url)
        ms = int((time.monotonic() - started) * 1000)
        if resp.status_code != 200:
            return False, "", f"HTTP {resp.status_code}", ms
        return True, resp.text, "", ms
    except httpx.HTTPError as exc:
        return False, "", f"{type(exc).__name__}: {exc}"[:180], int(
            (time.monotonic() - started) * 1000
        )


# --------------------------------------------------------------------------- #
# Live source: NCBI E-utilities → StatPearls chapter
# --------------------------------------------------------------------------- #

_EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


def resolve_statpearls(name_en: str) -> dict[str, Any]:
    """Resolve a disease name to its StatPearls chapter on NCBI Bookshelf.

    Two calls: `esearch` (name → UID) then `esummary` (UID → NBK accession +
    publication date + authors). Both are needed because the Bookshelf URL and
    the citation date come from the summary, not the search.

    Returns a dict with `ok`, and on success `chapter_url`, `accession`, `title`,
    `pubdate`, `authors`, `fetched_at`. On failure, `ok=False` and a reason — the
    caller turns that into an unavailable section.
    """
    out: dict[str, Any] = {"source": "ncbi_eutils", "ok": False, "fetched_at": _now()}

    # StatPearls chapters are titled with the condition; requiring both the title
    # term and the book keeps the match from landing on an unrelated chapter.
    term = f'{name_en}[Title] AND statpearls[Book]'
    ok, payload, err, _ms = _fetch_json(
        f"{_EUTILS}/esearch.fcgi",
        {"db": "books", "term": term, "retmode": "json", "retmax": 5},
    )
    if not ok:
        out.update(error=err, stage="esearch")
        return out

    try:
        ids = payload["esearchresult"]["idlist"]
    except (KeyError, TypeError):
        out.update(error="unexpected esearch payload", stage="esearch")
        return out

    if not ids:
        out.update(error="no StatPearls chapter matched this name", stage="esearch",
                   reason="not_indexed")
        return out

    uid = ids[0]
    ok, summary, err, _ms = _fetch_json(
        f"{_EUTILS}/esummary.fcgi",
        {"db": "books", "id": uid, "retmode": "json"},
    )
    if not ok:
        out.update(error=err, stage="esummary")
        return out

    try:
        doc = summary["result"][uid]
    except (KeyError, TypeError):
        out.update(error="unexpected esummary payload", stage="esummary")
        return out

    accession = str(doc.get("accessionid") or "")
    if not accession.startswith("NBK"):
        out.update(error="chapter has no Bookshelf accession", stage="esummary")
        return out

    authors = doc.get("authors") or []
    if isinstance(authors, list):
        names = [a.get("name", "") if isinstance(a, dict) else str(a) for a in authors]
        author_str = ", ".join(n for n in names if n)
    else:
        author_str = str(authors)

    out.update(
        ok=True,
        accession=accession,
        chapter_url=f"https://www.ncbi.nlm.nih.gov/books/{accession}/",
        title=doc.get("title"),
        pubdate=doc.get("pubdate"),
        authors=author_str,
        uid=uid,
    )
    return out


def fetch_statpearls_sections(accession: str) -> dict[str, Any]:
    """Fetch a StatPearls chapter and split it into its `## Heading` sections.

    Returns `{"ok": True, "sections": {heading_lower: text}, "figures": [...],
    "last_update": str}`. The chapter is HTML; we reduce it to text per heading
    so callers can ask for `epidemiology` or `histopathology` by name.

    The parser is intentionally tolerant: if the heading layout changes it
    returns fewer sections rather than raising, and the caller reports the
    missing ones as unavailable.
    """
    out: dict[str, Any] = {"source": "ncbi_statpearls", "ok": False, "fetched_at": _now()}
    if not accession:
        out["error"] = "no accession"
        return out

    ok, text, err, _ms = _fetch_text(f"https://www.ncbi.nlm.nih.gov/books/{accession}/")
    if not ok:
        out.update(error=err, stage="fetch")
        return out

    # "Last Update: March 4, 2026" is the chapter's own currency marker.
    last_update = ""
    m = re.search(r"Last Update:\s*([A-Z][a-z]+ \d{1,2}, \d{4})", text)
    if m:
        last_update = m.group(1)

    # Reduce HTML to text, keeping heading boundaries.
    body = re.sub(r"(?is)<(script|style|nav|footer|header)[^>]*>.*?</\1>", " ", text)
    body = re.sub(r"(?i)<h2[^>]*>", "\n\n## ", body)
    body = re.sub(r"(?i)<h3[^>]*>", "\n\n### ", body)
    body = re.sub(r"(?i)<(p|div|li|tr|br)[^>]*>", "\n", body)
    body = re.sub(r"<[^>]+>", " ", body)
    body = html.unescape(body)
    body = re.sub(r"[ \t\u00a0]+", " ", body)
    body = re.sub(r"\n{3,}", "\n\n", body)

    sections: dict[str, str] = {}
    for block in re.split(r"\n##\s+", body):
        if not block.strip():
            continue
        lines = block.split("\n", 1)
        heading = lines[0].strip().lower()
        content = lines[1].strip() if len(lines) > 1 else ""
        # Drop the sub-headings marker from the stored text; keep the prose.
        content = re.sub(r"^###\s*", "", content, flags=re.M)
        if heading and len(content) > 40:
            sections[heading] = _trim(content, 2600)

    # Figures carry "Contributed by ..." attribution; keep the alt text + credit.
    figures = []
    for fm in re.finditer(r'<img[^>]+src="([^"]+)"[^>]*alt="([^"]*)"', text):
        src, alt = fm.group(1), fm.group(2)
        if not alt or len(alt) < 8:
            continue
        if src.startswith("//"):
            src = "https:" + src
        elif src.startswith("/"):
            src = "https://www.ncbi.nlm.nih.gov" + src
        if not src.startswith("http"):
            continue
        figures.append({"url": src, "caption_en": html.unescape(alt)[:300]})
        if len(figures) >= 8:
            break

    out.update(ok=bool(sections), sections=sections, figures=figures,
               last_update=last_update, source_url=f"https://www.ncbi.nlm.nih.gov/books/{accession}/")
    if not sections:
        out["error"] = "chapter returned no parsable sections"
    return out


#: Qualifiers that make an ICD title a bad literature search term. "Chronic
#: kidney disease, stage 3" searches badly; "chronic kidney disease" searches well.
_TITLE_QUALIFIER = re.compile(
    r"\s*(?:,|;|:)?\s*\b(?:stage\s+[\dIVX]+|unspecified|other specified|type\s+\d+|"
    r"due to [^,;.]+|in (?:diseases|conditions) classified elsewhere|"
    r"without (?:acute|specified)[^,;.]*|with (?:acute|specified)[^,;.]*)\b.*$",
    re.I,
)


def _query_name(p: dict[str, Any]) -> str:
    """The shortest faithful search term for a disease.

    Authored profiles already hold a clean name. Catalogue titles are long
    clinical strings, so they are cut at the first structural qualifier — the
    remaining phrase is what a literature index actually matches on.
    """
    name = str(p.get("name_en") or "").strip()
    if not p.get("_catalogue"):
        return name
    short = _TITLE_QUALIFIER.sub("", name)
    short = re.sub(r"\s*\([^)]*\)\s*$", "", short).strip(" ,;:")
    return short if len(short) >= 4 else name


def _trim(text: str, limit: int) -> str:
    """Cut at a sentence boundary near `limit`, never mid-word."""
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    stop = max(cut.rfind(". "), cut.rfind(".\n"))
    return (cut[: stop + 1] if stop > limit * 0.6 else cut.rsplit(" ", 1)[0]).strip()


# --------------------------------------------------------------------------- #
# Live source: Europe PMC
# --------------------------------------------------------------------------- #

_EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"


def search_literature(
    query: str,
    *,
    page_size: int = 5,
    sort: str = "P_PDATE_D desc",
) -> dict[str, Any]:
    """Run one Europe PMC query and normalise the hits.

    Returns `{"ok": True, "hit_count": n, "papers": [...]}` or `ok=False` with a
    reason. `hit_count` is the index's own total, not the page length, so a
    caller can distinguish "nothing exists" from "we showed the top five".
    """
    out: dict[str, Any] = {"source": "europepmc", "ok": False, "fetched_at": _now(),
                           "query": query, "papers": []}
    ok, payload, err, _ms = _fetch_json(
        _EPMC,
        {"query": query, "format": "json", "pageSize": page_size, "resultType": "lite",
         "sort": sort},
    )
    if not ok:
        out["error"] = err
        return out

    try:
        hits = payload.get("hitCount", 0)
        raw = payload.get("resultList", {}).get("result", [])
    except (AttributeError, TypeError):
        out["error"] = "unexpected payload"
        return out

    papers = []
    for r in raw:
        pmid = r.get("pmid")
        doi = r.get("doi")
        url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else (
            f"https://doi.org/{doi}" if doi else None
        )
        papers.append(
            {
                "title": r.get("title"),
                "authors": r.get("authorString"),
                "journal": r.get("journalTitle"),
                "year": r.get("pubYear"),
                "pub_type": r.get("pubType"),
                "doi": doi,
                "pmid": pmid,
                "open_access": r.get("isOpenAccess") == "Y",
                "url": url,
                # Stated on every row: an indexed paper is not a guideline.
                "evidence_note_en": "indexed publication — not appraised here",
                "evidence_note_fa": "مقالهٔ نمایه‌شده — اعتبارسنجی نشده در اینجا",
            }
        )

    out.update(ok=True, hit_count=hits, papers=papers)
    return out


#: Query templates per section. Kept in one place so the wording is auditable
#: and so a bad query is fixed once, not per call site.
_LIT_TEMPLATES: dict[str, str] = {
    "epidemiology": '(TITLE:"{name}") AND (TITLE:epidemiology OR TITLE:prevalence OR TITLE:incidence)',
    "iranian": '(TITLE:"{name}") AND (TITLE:Iran OR TITLE:Iranian OR ABSTRACT:"in Iran")',
    "treatment": '(TITLE:"{name}") AND (TITLE:guideline OR TITLE:guidelines)',
    "histopathology": '(TITLE:"{name}") AND (TITLE:histopathology OR TITLE:histology OR TITLE:"pathological")',
    "laboratory": '(TITLE:"{name}") AND (TITLE:diagnosis OR TITLE:"diagnostic" OR TITLE:testing)',
    "special_neonatal": '(TITLE:"{name}") AND (TITLE:children OR TITLE:pediatric OR TITLE:paediatric OR TITLE:infant)',
    "special_pregnancy": '(TITLE:"{name}") AND (TITLE:pregnancy OR TITLE:lactation)',
    "special_elderly": '(TITLE:"{name}") AND (TITLE:elderly OR TITLE:geriatric OR TITLE:"older adults")',
}

#: Journals to exclude: the index carries veterinary literature that matches
#: dermatology titles exactly, and a canine guideline is not a human guideline.
_VET_EXCLUDE = "NOT (JOURNAL:\"Vet Dermatol\" OR TITLE:veterinary OR TITLE:canine OR TITLE:feline)"


def _lit(query: str, *, page_size: int = 5) -> dict[str, Any]:
    return search_literature(f"{query} {_VET_EXCLUDE}", page_size=page_size)


# --------------------------------------------------------------------------- #
# Section builders
# --------------------------------------------------------------------------- #

@dataclass
class Section:
    """One of the seven slots, filled or declared empty."""

    key: str
    status: str  # sourced | partial | not_available
    rows: list[dict[str, Any]] = field(default_factory=list)
    curated: list[dict[str, Any]] = field(default_factory=list)
    live: list[dict[str, Any]] = field(default_factory=list)
    images: list[dict[str, Any]] = field(default_factory=list)
    reason: dict[str, Any] | None = None
    sources: list[str] = field(default_factory=list)
    retrieved_at: str = ""
    note_en: str = ""
    note_fa: str = ""

    def as_dict(self) -> dict[str, Any]:
        meta = next(s for s in SECTIONS if s["key"] == self.key)
        payload: dict[str, Any] = {
            "key": self.key,
            "order": int(meta["order"]),
            "title_fa": meta["title_fa"],
            "title_en": meta["title_en"],
            "icon": meta["icon"],
            "status": self.status,
            "sources": self.sources,
            "retrieved_at": self.retrieved_at or _now(),
            "curated": self.curated,
            "live": self.live,
            "rows": self.rows,
        }
        if self.images:
            payload["images"] = self.images
        if self.reason:
            payload["reason"] = self.reason
        if self.note_en or self.note_fa:
            payload["note_en"] = self.note_en
            payload["note_fa"] = self.note_fa
        # One count a UI can render without re-deriving the rule.
        payload["item_count"] = len(self.curated) + len(self.live) + len(self.images)
        return payload


def _curated_rows(deep: dict[str, Any], group: str) -> list[dict[str, Any]]:
    """Authored rows for a group, marked with their verification state.

    A row whose `verified` is False is *kept* and flagged, not dropped: the
    clinician should see that the claim exists and has not been checked, which
    is different from the claim not existing.
    """
    rows = deep.get(group) or []
    out = []
    for r in rows:
        row = dict(r)
        row["_provenance"] = "curated"
        row["_verified"] = bool(r.get("verified"))
        out.append(row)
    return out


def build_summary(p: dict[str, Any], deep: dict[str, Any], *, live: bool) -> Section:
    """خلاصه بیماری — the profile's authored summary, plus MedlinePlus by ICD code."""
    curated: list[dict[str, Any]] = []
    if p.get("summary_en"):
        curated.append(
            {
                "text_en": p["summary_en"],
                "text_fa": p.get("summary_fa"),
                "source": "curated profile",
                "provenance": "curated",
            }
        )
    live_items: list[dict[str, Any]] = []
    sources: list[str] = ["curated_dossier"] if curated else []
    if deep.get("duration"):
        d = deep["duration"]
        curated.append(
            {
                "label_en": "Typical course",
                "label_fa": "سیر معمول",
                "text_en": d.get("text_en"),
                "text_fa": d.get("text_fa"),
                "source": d.get("source"),
                "url": d.get("url"),
                "provenance": "curated",
            }
        )

    if live and p.get("icd10"):
        mplus = medlineplus_connect(p["icd10"])
        if mplus.get("ok"):
            live_items.extend(mplus["entries"])
            sources.append("medlineplus_connect")

    if not curated and not live_items:
        return Section(key="summary", status="not_available",
                       reason=_reason("no_curated_content"), sources=sources)

    # Persian is authored for curated text only; MedlinePlus is English-only, and
    # the note says so rather than leaving a Persian reader to wonder.
    note_fa = note_en = ""
    if live_items and p.get("summary_fa"):
        note_fa = ("خلاصهٔ فارسی از پروفایل تألیف‌شدهٔ داخلی است. مدخل‌های MedlinePlus "
                   "فقط انگلیسی منتشر می‌شوند و ترجمهٔ ماشینی نشده‌اند.")
        note_en = ("The Persian summary is our authored profile text. MedlinePlus entries "
                   "are published in English only and are not machine-translated here.")
    return Section(
        key="summary",
        status="sourced" if curated else "partial",
        curated=curated,
        live=live_items,
        sources=sources,
        retrieved_at=_now(),
        note_en=note_en,
        note_fa=note_fa,
    )


def build_epidemiology(p: dict[str, Any], deep: dict[str, Any], *, live: bool) -> Section:
    """اپیدمیولوژی — authored claims, plus current literature and Iranian data."""
    curated = _curated_rows(deep, "epidemiology")
    live_items: list[dict[str, Any]] = []
    sources = ["curated_dossier"] if curated else []

    if live:
        name = _query_name(p)
        general = _lit(_LIT_TEMPLATES["epidemiology"].format(name=name), page_size=4)
        if general.get("ok"):
            sources.append("europepmc")
            live_items.extend(
                {**paper, "kind": "epidemiology"} for paper in general["papers"]
            )
        iran = _lit(_LIT_TEMPLATES["iranian"].format(name=name), page_size=4)
        if iran.get("ok") and iran["papers"]:
            live_items.extend({**paper, "kind": "iran"} for paper in iran["papers"])
            sources.append("europepmc_iran")

    if not curated and not live_items:
        code = "source_unreachable" if live else "no_curated_content"
        return Section(key="epidemiology", status="not_available",
                       reason=_reason(code), sources=sources)

    status = "sourced" if (curated and live_items) else "partial"
    note_fa = note_en = ""
    if live:
        note_fa = ("مطالعات ایران با جست‌وجوی محدودشده به ایران در Europe PMC آمده‌اند. "
                   "نبودِ نتیجه به معنای نبودِ بیماری در ایران نیست — فقط یعنی در این نمایه "
                   "مقالهٔ نمایه‌شده با این عنوان پیدا نشد.")
        note_en = ("Iranian studies come from an Iran-restricted Europe PMC query. An empty "
                   "result means no indexed paper with this title was found — not that the "
                   "disease is absent in Iran.")
    return Section(key="epidemiology", status=status, curated=curated, live=live_items,
                   sources=sources, retrieved_at=_now(), note_en=note_en, note_fa=note_fa)


def build_treatment(p: dict[str, Any], deep: dict[str, Any], *, live: bool) -> Section:
    """پروتکل درمانی — lines of therapy from the seed, guidelines from the index."""
    curated = _curated_rows(deep, "treatment")
    live_items: list[dict[str, Any]] = []
    sources = ["curated_dossier"] if curated else []

    if live:
        lit = _lit(_LIT_TEMPLATES["treatment"].format(name=_query_name(p)), page_size=4)
        if lit.get("ok"):
            sources.append("europepmc")
            live_items.extend({**x, "kind": "guideline"} for x in lit["papers"])

    if not curated and not live_items:
        return Section(key="treatment", status="not_available",
                       reason=_reason("source_unreachable" if live else "no_curated_content"),
                       sources=sources)

    # The authored lines are the protocol; the live rows are evidence, not a
    # protocol, and the note keeps that boundary visible.
    note_fa = ("خطوط درمانی از پروفایل تألیف‌شده و منبعدار است. مقالات زیر شواهد تازه‌اند، "
               "نه توصیهٔ درمانی؛ هر توصیه باید با پروتکل همین صفحه و با شرایط بیمار تطبیق داده شود.")
    note_en = ("The lines of therapy are the authored, sourced protocol. The papers below are "
               "evidence, not a recommendation; any change must be reconciled with this "
               "protocol and with the individual patient.")
    return Section(
        key="treatment",
        status="sourced" if curated else "partial",
        curated=curated, live=live_items, sources=sources,
        retrieved_at=_now(), note_en=note_en, note_fa=note_fa,
    )


def build_histopathology(p: dict[str, Any], deep: dict[str, Any], *, live: bool) -> Section:
    """بافت‌شناسی — staged microscopic findings, plus pathology literature."""
    curated = _curated_rows(deep, "histopathology")
    live_items: list[dict[str, Any]] = []
    sources = ["curated_dossier"] if curated else []

    if live:
        lit = _lit(_LIT_TEMPLATES["histopathology"].format(name=_query_name(p)),
                   page_size=3)
        if lit.get("ok"):
            sources.append("europepmc")
            live_items.extend({**x, "kind": "pathology"} for x in lit["papers"])

    if not curated and not live_items:
        return Section(key="histopathology", status="not_available",
                       reason=_reason("source_unreachable" if live else "no_curated_content"),
                       sources=sources)

    note_fa = ("یافته‌های زیر یافته‌های موردانتظار در بیماری است، نه یافتهٔ نمونهٔ یک بیمار "
               "خاص. تشخیص نهایی بافت‌شناسی فقط با امضای آسیب‌شناس معتبر است.")
    note_en = ("These are expected findings in the disease, not the findings of one patient's "
               "specimen. A definitive histopathological diagnosis requires a pathologist's "
               "signature.")
    return Section(key="histopathology", status="sourced" if curated else "partial",
                   curated=curated, live=live_items, sources=sources,
                   retrieved_at=_now(), note_en=note_en, note_fa=note_fa)


def build_laboratory(p: dict[str, Any], deep: dict[str, Any], *, live: bool) -> Section:
    """آزمایشات بیماری — indicated tests and the tests that are not needed."""
    curated = _curated_rows(deep, "tests")
    live_items: list[dict[str, Any]] = []
    sources = ["curated_dossier"] if curated else []

    if live:
        lit = _lit(_LIT_TEMPLATES["laboratory"].format(name=_query_name(p)), page_size=3)
        if lit.get("ok"):
            sources.append("europepmc")
            live_items.extend({**x, "kind": "diagnostic"} for x in lit["papers"])
        # Fall back to the StatPearls Evaluation section only when the seed has
        # no authored test rows for this disease.
        if not curated:
            sp = resolve_statpearls(p.get("name_en", ""))
            if sp.get("ok"):
                ch = fetch_statpearls_sections(sp["accession"])
                if ch.get("ok"):
                    for heading in ("evaluation", "diagnosis", "workup"):
                        text = ch["sections"].get(heading)
                        if text:
                            live_items.append(
                                {
                                    "kind": "reference",
                                    "heading": heading.title(),
                                    "text_en": text,
                                    "source": f"StatPearls, {sp.get('title')}",
                                    "url": sp["chapter_url"],
                                    "pubdate": sp.get("pubdate"),
                                }
                            )
                            sources.append("ncbi_statpearls")
                            break

    if not curated and not live_items:
        return Section(key="laboratory", status="not_available",
                       reason=_reason("source_unreachable" if live else "no_curated_content"),
                       sources=sources)

    note_fa = ("آزمایشی که «لازم نیست» هم بخشی از پاسخ است: فهرست زیر هم آزمایش‌های "
               "اندیکاسیون‌دار و هم آزمایش‌های بی‌فایده را نام می‌برد تا درخواست اضافی کاهش یابد.")
    note_en = ("What is *not* indicated is part of the answer: this section names unnecessary "
               "tests as well as indicated ones, so that over-testing is reduced rather than "
               "invited.")
    return Section(key="laboratory", status="sourced" if curated else "partial",
                   curated=curated, live=live_items, sources=sources,
                   retrieved_at=_now(), note_en=note_en, note_fa=note_fa)


def build_special_populations(p: dict[str, Any], deep: dict[str, Any], *, live: bool) -> Section:
    """گسترش در جمعیت خاص — pregnancy, lactation, children, older adults.

    Four parallel queries, each tagged with the population it answers, so the UI
    can group by population instead of showing a soup of papers. An empty group
    is a finding: it says the evidence base is thin there, which is itself
    clinically relevant.
    """
    if not live:
        return Section(
            key="special_populations",
            status="not_available",
            reason=_reason("live_only"),
            sources=["europepmc"],
            note_fa="این بخش فقط از منابع زنده پر می‌شود و در حالت آفلاین خالی می‌ماند.",
            note_en="This section is populated from live sources only and is empty offline.",
        )

    name = _query_name(p)
    groups = [
        ("pregnancy", "Pregnancy", "بارداری", _LIT_TEMPLATES["special_pregnancy"]),
        ("paediatric", "Children", "کودکان", _LIT_TEMPLATES["special_neonatal"]),
        ("older_adults", "Older adults", "سالمندان", _LIT_TEMPLATES["special_elderly"]),
    ]

    live_items: list[dict[str, Any]] = []
    sources: list[str] = []
    failures = 0
    for key, label_en, label_fa, tmpl in groups:
        lit = _lit(tmpl.format(name=name), page_size=3)
        if not lit.get("ok"):
            failures += 1
            continue
        sources.append("europepmc")
        for paper in lit["papers"]:
            live_items.append(
                {**paper, "population": key, "population_en": label_en,
                 "population_fa": label_fa, "hit_count": lit.get("hit_count")}
            )

    # Lactation gets its own source: LactMed is a Bookshelf database, and the
    # coarser "pregnancy OR lactation" query above would bury it.
    lactation = _lit(f'(TITLE:"{name}") AND (TITLE:lactation OR TITLE:breastfeeding '
                     f'OR ABSTRACT:"breast-feeding")', page_size=2)
    if lactation.get("ok") and lactation["papers"]:
        for paper in lactation["papers"]:
            live_items.append({**paper, "population": "lactation",
                               "population_en": "Lactation", "population_fa": "شیردهی"})
        sources.append("europepmc")

    if not live_items:
        code = "source_unreachable" if failures == len(groups) else "no_matching_literature"
        return Section(key="special_populations", status="not_available",
                       reason=_reason(code), sources=sources)

    covered = {i["population"] for i in live_items}
    missing = [(k, fa) for k, _en, fa, _t in groups if k not in covered]
    note_fa = "این بخش از ادبیات نمایه‌شده ساخته شده و یافته‌های آن اعتبارسنجی نشده‌اند."
    if missing:
        names = "، ".join(fa for _k, fa in missing)
        note_fa += f" برای این گروه‌ها مقالهٔ نمایه‌شده‌ای با این عنوان پیدا نشد: {names}."
    note_en = ("Built from indexed literature; the findings are not appraised here.")
    if missing:
        note_en += (" No indexed paper with this title was found for: "
                    + ", ".join(k for k, _fa in missing) + ".")

    return Section(key="special_populations", status="partial" if missing else "sourced",
                   live=live_items, sources=sorted(set(sources)), retrieved_at=_now(),
                   note_en=note_en, note_fa=note_fa)


def build_images(p: dict[str, Any], deep: dict[str, Any], *, live: bool) -> Section:
    """عکس — licensed images with caption and attribution, or an explicit none.

    Only images we hold with a verified licence are shown against a diagnosis.
    StatPearls figures from the matching chapter are added when the chapter
    resolves, because those carry the chapter's own "Contributed by" credit.
    ISIC is deliberately not used here: its filters do not work, so an ISIC
    image would be an arbitrary picture presented next to a named disease.
    """
    slug = p["slug"]
    curated: list[dict[str, Any]] = []
    for img in _images():
        if img.get("slug") != slug:
            continue
        curated.append({**img, "provenance": "curated", "_licence": img.get("licence")})

    live_items: list[dict[str, Any]] = []
    sources = ["curated_images"] if curated else []

    if live:
        sp = resolve_statpearls(p.get("name_en", ""))
        if sp.get("ok"):
            ch = fetch_statpearls_sections(sp["accession"])
            if ch.get("ok") and ch.get("figures"):
                for fig in ch["figures"][:4]:
                    live_items.append(
                        {
                            "url": fig["url"],
                            "caption_en": fig["caption_en"],
                            # Bookshelf figure credit; kept verbatim.
                            "attribution": f"StatPearls, {sp.get('title')} ({sp.get('pubdate')})",
                            "licence": "StatPearls — CC BY 4.0 unless stated on the figure",
                            "source_url": sp["chapter_url"],
                            "provenance": "live",
                        }
                    )
                sources.append("ncbi_statpearls")

    if not curated and not live_items:
        return Section(key="images", status="not_available",
                       reason=_reason("no_images_licensed"), sources=sources,
                       note_fa="تصویری بدون مجوز تأییدشده نمایش داده نمی‌شود.",
                       note_en="No image is displayed without a verified licence.")

    note_fa = ("هر تصویر شرح، مجوز و انتساب خود را دارد. تصویر بالینی شاهد است، نه تشخیص؛ "
               "تشخیص از شرح حال و معاینه می‌آید.")
    note_en = ("Every image carries its own caption, licence and attribution. A clinical image "
               "is supporting evidence, not a diagnosis; the diagnosis comes from history and "
               "examination.")
    return Section(key="images", status="sourced" if curated else "partial",
                   curated=curated, live=live_items, sources=sorted(set(sources)),
                   retrieved_at=_now(), note_en=note_en, note_fa=note_fa)


# --------------------------------------------------------------------------- #
# Live source: MedlinePlus Connect (ICD-10 keyed)
# --------------------------------------------------------------------------- #

_MPLUS = "https://connect.medlineplus.gov/service"


def medlineplus_connect(icd10: str) -> dict[str, Any]:
    """Fetch patient-education entries for an ICD-10-CM code.

    MedlinePlus Connect is keyed by code, not by name, which is why this uses the
    profile's `icd10` instead of its title: a title search would match the wrong
    disease, a code cannot.

    The service is English-only. `languageCode.c=fa` returns `lang=en` with the
    same English text, so this never claims Persian from here.
    """
    out: dict[str, Any] = {"source": "medlineplus_connect", "ok": False,
                           "fetched_at": _now(), "entries": []}
    ok, payload, err, _ms = _fetch_json(
        _MPLUS,
        {
            "mainSearchCriteria.v.cs": "2.16.840.1.113883.6.90",  # ICD-10-CM
            "mainSearchCriteria.v.c": icd10,
            "informationRecipient.languageCode.c": "en",
            "knowledgeResponseType": "application/json",
        },
    )
    if not ok:
        out["error"] = err
        return out

    entries = []
    try:
        raw = payload.get("feed", {}).get("entry", [])
    except AttributeError:
        raw = []
    if isinstance(raw, dict):
        raw = [raw]
    for e in raw[:6]:
        title = (e.get("title") or {}).get("_value")
        link = ""
        links = e.get("link") or []
        if links and isinstance(links, list):
            link = links[0].get("href", "")
        summary = (e.get("summary") or {}).get("_value", "")
        summary = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", summary)).strip()
        if not title:
            continue
        entries.append(
            {
                "title": title,
                "text_en": _trim(summary, 1200) if summary else "",
                "url": link,
                "source": "MedlinePlus (NLM)",
                "language": "en",
                "provenance": "live",
            }
        )

    out.update(ok=bool(entries), entries=entries)
    if not entries:
        out["error"] = "no entries for this code"
    return out


# --------------------------------------------------------------------------- #
# The dossier
# --------------------------------------------------------------------------- #

_BUILDERS = {
    "summary": build_summary,
    "epidemiology": build_epidemiology,
    "treatment": build_treatment,
    "histopathology": build_histopathology,
    "laboratory": build_laboratory,
    "special_populations": build_special_populations,
    "images": build_images,
}


def build_dossier(slug_or_icd: str, *, live: bool = True) -> dict[str, Any] | None:
    """Build the seven-section dossier for one disease.

    Returns None when the identifier matches no servable disease, so the caller
    can 404 instead of returning a hollow dossier.

    Shape::

        {
          "slug", "name_en", "name_fa", "icd10",
          "sections": [ {key, order, title_fa, title_en, status, curated, live,
                         images, reason, sources, retrieved_at}, ... ],
          "completeness": {"sourced": n, "partial": n, "not_available": n,
                           "sections_total": 7, "percent": n},
          "gaps": [ {section, reason} ... ],
          "generated_at": iso8601,
          "policy_en", "policy_fa",
          "disclaimer_fa", "disclaimer_en"
        }
    """
    p = resolve(slug_or_icd)
    if p is None:
        return None

    deep = _deep().get(p["slug"]) or {}
    built: list[Section] = []
    for key in SECTION_KEYS:
        builder = _BUILDERS[key]
        try:
            built.append(builder(p, deep, live=live))
        except Exception as exc:  # noqa: BLE001 — one broken section must not sink six
            # A builder failing is a defect, and it is reported as one. The
            # remaining six sections still return.
            built.append(
                Section(
                    key=key,
                    status="not_available",
                    reason=_reason(
                        "source_unreachable",
                        detail_en=f"section builder error: {type(exc).__name__}",
                        detail_fa=f"خطای سازندهٔ بخش: {type(exc).__name__}",
                    ),
                )
            )

    counts = {"sourced": 0, "partial": 0, "not_available": 0}
    for s in built:
        counts[s.status] = counts.get(s.status, 0) + 1

    gaps = [
        {"section": s.key, "title_fa": next(x["title_fa"] for x in SECTIONS if x["key"] == s.key),
         "reason": s.reason}
        for s in built
        if s.status == "not_available" and s.reason
    ]

    return {
        "slug": p["slug"],
        "name_en": p.get("name_en"),
        "name_fa": p.get("name_fa"),
        "icd10": p.get("icd10"),
        # True when this disease has no authored profile and its sections come
        # from live sources only. A client must label it; it is not the same
        # product as an authored dossier.
        "catalogue_only": bool(p.get("_catalogue")),
        "live": live,
        "sections": [s.as_dict() for s in built],
        "completeness": {
            **counts,
            "sections_total": len(SECTIONS),
            # Percent of sections that carry any content at all — the number a
            # dashboard tracks, and which must never be read as a quality score.
            "percent": round(100 * (counts["sourced"] + counts["partial"]) / len(SECTIONS)),
        },
        "gaps": gaps,
        "generated_at": _now(),
        "policy_en": ("Every section is either sourced with a citation and a retrieval time, or "
                      "declared not available with a reason. No section is filled to look complete."),
        "policy_fa": ("هر بخش یا با منبع و زمان بازیابی آمده، یا با ذکر دلیل «ناموجود» اعلام شده "
                      "است. هیچ بخشی برای کامل به‌نظررسیدن پر نمی‌شود."),
        "disclaimer_en": ("Clinical decision support for a qualified clinician. Not a diagnosis, "
                          "not a prescription, and not a substitute for examination."),
        "disclaimer_fa": ("پشتیبان تصمیم بالینی برای پزشک واجد شرایط. تشخیص، نسخه یا جایگزین "
                          "معاینه نیست."),
    }


def section_index() -> dict[str, Any]:
    """The seven-section contract, for a client that renders the shell before data."""
    return {
        "count": len(SECTIONS),
        "sections": [
            {**s, "order": int(s["order"])} for s in SECTIONS
        ],
        "reasons": [
            {"code": code, "en": en, "fa": fa} for code, (en, fa) in REASONS.items()
        ],
        "note_en": ("These seven keys and their order are fixed. Every disease returns all seven; "
                    "a section without content says why."),
        "note_fa": ("این هفت کلید و ترتیبشان ثابت است. هر بیماری هر هفت بخش را برمی‌گرداند؛ "
                    "بخشی که محتوا ندارد دلیلش را می‌گوید."),
    }
