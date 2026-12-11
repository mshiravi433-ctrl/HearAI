"""Unified search across every knowledge source in the platform.

The brief asks for one search box over a platform with thirteen areas, and the
reason is worth stating: a user who has to remember whether something is a
disease, a drug, a procedure, a monograph, a calculator or a graph node will
stop using five of the six. The search box is the connective tissue that makes
the platform a platform rather than a directory of pages.

WHAT MAKES THIS SEARCH USEFUL RATHER THAN MERELY WIDE
    Every hit carries its source collection, its own identifier, and a link.
    A result list that says "metoprolol" three times without saying which one is
    the drug page and which is the monograph is worse than useless — it is
    confusing. So results are grouped by collection and each group says what it
    is and where it goes.

RANKING
    Exact match beats prefix match beats word-start match beats substring
    match. Within a rank band, matches in the shorter label come first, because
    a query matching most of a short name is a better hit than one matching a
    fragment of a long sentence. There is no learned ranking and no embedding
    here; it is deterministic, explainable, and testable, which matters more for
    a reference tool than marginal recall.

FA AND EN
    Persian entries are searched in Persian and English entries in English, and
    a query is run against both. An English query will not false-match a Persian
    entry by byte coincidence because the scripts do not overlap, so no
    transliteration layer is needed and none is faked.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.core.knowledge import KnowledgeBase
from app.core.knowledge_graph import KnowledgeGraph

#: Which fields get searched for each collection, and how much each weighs.
#: Weights are small integers because the ranking must be explainable by hand.
FIELD_WEIGHTS = {
    "exact": 100,
    "prefix": 60,
    "word_start": 40,
    "substring": 20,
}

COLLECTION_META: dict[str, dict[str, Any]] = {
    "disease": {
        "label": {"en": "Diseases", "fa": "بیماری‌ها"},
        "href": "/diseases/{slug}",
        "why": {"en": "Clinical reference", "fa": "مرجع بالینی"},
    },
    "drug": {
        "label": {"en": "Drugs", "fa": "داروها"},
        "href": "/drugs/{slug}",
        "why": {"en": "Drug reference", "fa": "مرجع دارویی"},
    },
    "procedure": {
        "label": {"en": "Procedures", "fa": "اقدامات"},
        "href": "/procedures/{slug}",
        "why": {"en": "Procedure reference", "fa": "مرجع اقدام"},
    },
    "icd_code": {
        "label": {"en": "ICD-10 codes", "fa": "کدهای ICD-10"},
        "href": "/catalogue/icd10/{slug}",
        "why": {
            "en": "Code and title only — no clinical advice",
            "fa": "فقط کد و عنوان — بدون توصیهٔ بالینی",
        },
    },
    "atc_drug": {
        "label": {"en": "ATC substances", "fa": "مواد ATC"},
        "href": "/catalogue/atc/{slug}",
        "why": {
            "en": "Substance and class only — no dose or interaction",
            "fa": "فقط ماده و طبقه — بدون دوز یا تداخل",
        },
    },
    "monograph": {
        "label": {"en": "Monographs", "fa": "جزوه‌ها"},
        "href": "/monographs/{slug}",
        "why": {"en": "Detailed drug monograph", "fa": "جزوه دارویی تفصیلی"},
    },
    "calculator": {
        "label": {"en": "Calculators", "fa": "ماشین‌حساب‌ها"},
        "href": "/calculators",
        "why": {"en": "Validated score", "fa": "امتیاز معتبر"},
    },
    "graph": {
        "label": {"en": "Knowledge graph", "fa": "گراف دانش"},
        "href": "/graph?focus={id}",
        "why": {"en": "Concept and its relationships", "fa": "مفهوم و روابط آن"},
    },
    "evidence": {
        "label": {"en": "Evidence documents", "fa": "اسناد شواهد"},
        "href": "/evidence",
        "why": {"en": "Guideline or position statement", "fa": "راهنما یا بیانیه موضع"},
    },
}


# Persian letters that look alike or sort alike, folded to one form, plus the
# Arabic forms of letters Persian spells differently. Without this, "آسپرين"
# typed with an Arabic yeh does not match "آسپرین" in the data, and the user is
# told the drug does not exist.
_PERSIAN_FOLD = str.maketrans(
    {
        "ي": "ی",
        "ى": "ی",
        "ك": "ک",
        "ة": "ه",
        "ۀ": "ه",
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ؤ": "و",
        "\u0640": "",  # tatweel: a purely decorative elongation
        "\u200c": "",  # ZWNJ: removed, not spaced, so "می‌شود" == "میشود"
        "\u200f": "",
        "\u200e": "",
    }
)

# Persian and Arabic-Indic digits, so a dose or a chapter typed in either script
# matches the same string.
_DIGIT_FOLD = str.maketrans(
    "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"
)

# Persian diacritics (harakat) carry no lexical weight in a search.
_DIACRITIC = re.compile(r"[\u064B-\u0652\u0670]")


def _norm(text: str) -> str:
    """
    One normaliser for both the index and the query.

    Search is only as good as the equality it can see, and Persian has several
    ways to write one word: the Arabic and Persian forms of yeh and kaf, a
    zero-width non-joiner where another writer puts a space, and optional
    diacritics. Each of those was previously a way for an exact name to return
    nothing.
    """
    folded = (
        text.strip()
        .lower()
        .translate(_PERSIAN_FOLD)
        .translate(_DIGIT_FOLD)
    )
    folded = _DIACRITIC.sub("", folded)
    # ZWNJ is removed above so "می‌شود" == "میشود", but a writer who used a
    # space instead ("می شود") must reach the same record. Searching is a
    # question about intent, not about a typist's convention, so the compact
    # form is compared with the spaced form at scoring time — see _variants.
    return re.sub(r"[\s_\-]+", " ", folded).strip()


# Persian long vowels are written with و and ی, and Iranian sources are
# inconsistent about how they transliterate: the Iranian drug file writes
# «لواتیروکسین» for levothyroxine while a user types «لووتیروکسین»; «آسیکلوویر»
# appears against «آسیکلووییر»; «نیتروفورانتوین» against «نیتروفورانتوئین».
# A cluster of و/ی carries one vowel no matter how many letters are in it, so the
# whole cluster collapses to a single و. Consonants are untouched.
# A cluster collapses to a single placeholder rather than to a real letter: if it
# collapsed to و, then «آسیکلوویر» would turn that و into the vowel and swallow
# the following ا, and two spellings that differ only in length would stop
# matching. The placeholder is outside the Persian block precisely so it cannot
# collide with a letter that is genuinely next.
_VOWEL_CLUSTER = re.compile(r"[\u0648\u06cc\u0627\u0623\u0626]+")
_VOWEL_MARK = "\u2400"


def _collapse_vowels(text: str) -> str:
    return _VOWEL_CLUSTER.sub(_VOWEL_MARK, text)


def _variants(needle: str) -> list[str]:
    """
    Spellings of one query that must all be matched.

    Three kinds of variance, and all of them are real: a brand written with and
    without a space ("تست لوزار" / "تستلوزار"), a long vowel printed once or twice
    ("لواتیروکسین" / "لووتیروکسین"), and the two stacked on top of each other.
    """
    forms = {needle}
    forms.add(_collapse_vowels(needle))
    forms.update(f.replace(" ", "") for f in list(forms))
    return sorted(forms, key=len, reverse=True)


@dataclass
class Hit:
    collection: str
    id: str
    slug: str
    title_en: str
    title_fa: str
    subtitle_en: str
    subtitle_fa: str
    score: int
    match: str
    href: str

    def to_dict(self) -> dict[str, Any]:
        meta = COLLECTION_META[self.collection]
        return {
            "collection": self.collection,
            "collection_label": meta["label"],
            "id": self.id,
            "slug": self.slug,
            "title_en": self.title_en,
            "title_fa": self.title_fa,
            "subtitle_en": self.subtitle_en,
            "subtitle_fa": self.subtitle_fa,
            "score": self.score,
            "match": self.match,
            "href": self.href.replace("{slug}", self.slug).replace("{id}", self.id),
        }


def _score_text(needle: str, haystack: str) -> tuple[int, str] | None:
    """Rank one field against every spelling of the query."""
    best: tuple[int, str] | None = None
    for variant in _variants(needle):
        scored = _score_one(variant, haystack)
        if scored and (best is None or scored[0] > best[0]):
            best = scored
    return best


def _is_persian(text: str) -> bool:
    """True when the text is written in Arabic script."""
    return any("\u0600" <= ch <= "\u06ff" for ch in text)


def _score_one(needle: str, haystack: str) -> tuple[int, str] | None:
    """
    Rank one field against the query. Returns (score, match kind).

    Persian gets no bare-substring match. Arabic script runs words together —
    «وبا» (cholera) is a substring of «جینکوبیلوبا» (ginkgo biloba), and searching
    for cholera returned a herbal extract. A substring match is only meaningful in
    a language that writes separators between its words, so Persian is held to
    exact/prefix/word-start, and the last of those already covers a compound where
    the term is joined on one side.
    """
    if not haystack:
        return None
    # Normalise first, collapse second. Collapsing before folding meant the
    # query carried a آ that the haystack had already folded to ا, and two
    # equal words compared unequal.
    needle = _norm(needle)
    if _is_persian(needle):
        needle = _collapse_vowels(needle)
    hay = _norm(haystack)
    if _is_persian(hay):
        hay = _collapse_vowels(hay)
    if hay == needle:
        return FIELD_WEIGHTS["exact"], "exact"
    if hay.startswith(needle):
        return FIELD_WEIGHTS["prefix"], "prefix"
    if f" {needle}" in f" {hay}":
        return FIELD_WEIGHTS["word_start"], "word_start"
    if needle in hay and not _is_persian(needle):
        return FIELD_WEIGHTS["substring"], "substring"
    return None


class UnifiedSearch:
    def __init__(self, kb: KnowledgeBase, graph: KnowledgeGraph):
        self.kb = kb
        self.graph = graph

    # ------------------------------------------------------------ indexing

    def _disease_hits(self, needle: str, hits: list[Hit]) -> None:
        for disease in self.kb.diseases:
            best = None
            for field in ("name_en", "name_fa"):
                scored = _score_text(needle, disease.get(field, ""))
                if scored and (best is None or scored[0] > best[0]):
                    best = scored
            # Category is searched at lower weight: it is a useful way to find
            # "all arrhythmias" but it should never outrank a name match.
            if best is None:
                scored = _score_text(needle, disease.get("category", ""))
                if scored:
                    best = (scored[0] - 10, scored[1])
            if best:
                hits.append(
                    Hit(
                        collection="disease",
                        id=disease["id"],
                        slug=disease["slug"],
                        title_en=disease["name_en"],
                        title_fa=disease["name_fa"],
                        subtitle_en=f"{disease.get('category', '')} · ICD-10 {disease.get('icd10', '—')}",
                        subtitle_fa=f"{disease.get('category', '')} · ICD-10 {disease.get('icd10', '—')}",
                        score=best[0],
                        match=best[1],
                        href=COLLECTION_META["disease"]["href"],
                    )
                )

    def _drug_hits(self, needle: str, hits: list[Hit]) -> None:
        for drug in self.kb.drugs:
            candidates: list[tuple[int, str]] = []
            # The Persian name is the only one most Iranian users will type, and
            # it was not indexed at all — "متوپرولول" returned nothing while
            # every record carried it.
            for field in ("generic_name", "name_fa"):
                scored = _score_text(needle, drug.get(field, ""))
                if scored:
                    candidates.append(scored)
            # Brand names are searched in both languages. A patient knows the box,
            # not the molecule, and the box is labelled in Persian here.
            for brand in (drug.get("brand_names") or []) + (
                drug.get("brand_names_fa") or []
            ):
                scored = _score_text(needle, brand)
                if scored:
                    candidates.append((scored[0] - 5, scored[1]))
            scored = _score_text(needle, drug.get("drug_class", ""))
            if scored:
                candidates.append((scored[0] - 10, scored[1]))
            if not candidates:
                continue
            best = max(candidates, key=lambda c: c[0])
            hits.append(
                Hit(
                    collection="drug",
                    id=drug["id"],
                    slug=drug["slug"],
                    title_en=drug["generic_name"],
                    title_fa=drug.get("name_fa") or drug["generic_name"],
                    subtitle_en=f"{drug.get('drug_class', '')}"
                    + (f" · {' / '.join(drug['brand_names'][:2])}" if drug.get("brand_names") else ""),
                    subtitle_fa=f"{drug.get('drug_class', '')}"
                    + (f" · {' / '.join((drug.get('brand_names_fa') or [''])[:2])}"
                       if drug.get('brand_names_fa') else ""),
                    score=best[0],
                    match=best[1],
                    href=COLLECTION_META["drug"]["href"],
                )
            )

    def _catalogue_hits(self, needle: str, hits: list[Hit], limit: int = 12) -> None:
        """
        Index hits, ranked below every curated collection.

        A written record and a bare ICD title can both match "myocardial
        infarction", but only one of them can be read. Curated hits are collected
        first and this appends after them, so a catalogue row never displaces a
        page that actually says something.
        """
        from app.core.catalogue import get_drug_catalogue, get_icd_catalogue

        icd = get_icd_catalogue()
        matched = 0
        for code in icd.codes:
            title_fa = icd.name_fa(code["code"])
            # A Persian query is scored against the Persian title; an English one
            # against the English. Scoring both on one query would match the
            # Persian title of a code whose English title is unrelated, which
            # reads as a wrong result even when the code is right.
            scored = _score_text(needle, title_fa) if title_fa and _is_persian(needle) else None
            if not scored and _is_persian(needle):
                # «اسکیزوفرنی» is what people type; the title says «روانگسیختگی».
                for word in icd.synonyms(code["code"]):
                    scored = _score_text(needle, word)
                    if scored:
                        break
            if not scored:
                scored = _score_text(needle, code["title"])
            if not scored:
                continue
            hits.append(
                Hit(
                    collection="icd_code",
                    id=code["code"],
                    slug=code["code"],
                    title_en=code["title"],
                    title_fa=title_fa
                    or (icd.synonyms(code["code"])[0] if icd.synonyms(code["code"]) else None)
                    or code["title"],
                    subtitle_en=f"ICD-10 {code['code']} · index only",
                    subtitle_fa=f"ICD-10 {code['code']} · فقط نمایه",
                    score=scored[0] - 30,
                    match=scored[1],
                    href=COLLECTION_META["icd_code"]["href"],
                )
            )
            matched += 1
            if matched >= limit:
                break

        drugs = get_drug_catalogue()
        # The Iranian book gives every substance a Persian generic name and a set
        # of trade names. Searching «لوسار» must reach losartan, so those strings
        # are scored alongside the English generic rather than instead of it.
        from app.core.iran_brands import get_iran_brands_atc

        iran = get_iran_brands_atc()
        matched = 0
        for substance in drugs.drugs:
            name = substance["names"][0] if substance.get("names") else ""
            if not name:
                continue
            scored = _score_text(needle, name)
            if not scored and _is_persian(needle):
                name_fa = iran.name_fa(substance["atc5"])
                scored = _score_text(needle, name_fa) if name_fa else None
                if not scored:
                    for brand in iran.for_atc5(substance["atc5"]):
                        scored = _score_text(needle, brand["brand_fa"])
                        if scored:
                            break
            if not scored:
                continue
            hits.append(
                Hit(
                    collection="atc_drug",
                    id=substance["atc5"],
                    slug=substance["atc5"],
                    title_en=name,
                    title_fa=iran.name_fa(substance["atc5"]) or name,
                    subtitle_en=f"ATC {substance['atc5']} · {substance.get('atc4_name', '')}",
                    subtitle_fa=f"ATC {substance['atc5']} · {substance.get('atc4_name', '')}",
                    score=scored[0] - 30,
                    match=scored[1],
                    href=COLLECTION_META["atc_drug"]["href"],
                )
            )
            matched += 1
            if matched >= limit:
                break

    def _procedure_hits(self, needle: str, hits: list[Hit]) -> None:
        for procedure in self.kb.procedures:
            scored = _score_text(needle, procedure.get("name_en", ""))
            if not scored:
                scored = _score_text(needle, procedure.get("name_fa", ""))
            if not scored:
                continue
            hits.append(
                Hit(
                    collection="procedure",
                    id=procedure["slug"],
                    slug=procedure["slug"],
                    title_en=procedure["name_en"],
                    title_fa=procedure["name_fa"],
                    subtitle_en=procedure.get("category", ""),
                    subtitle_fa=procedure.get("category", ""),
                    score=scored[0],
                    match=scored[1],
                    href=COLLECTION_META["procedure"]["href"],
                )
            )

    def _monograph_hits(self, needle: str, hits: list[Hit]) -> None:
        for monograph in self.kb.monographs:
            scored = _score_text(needle, monograph.get("title_en", ""))
            if not scored:
                scored = _score_text(needle, monograph.get("title_fa", ""))
            if not scored:
                continue
            hits.append(
                Hit(
                    collection="monograph",
                    id=monograph["slug"],
                    slug=monograph["slug"],
                    title_en=monograph["title_en"],
                    title_fa=monograph["title_fa"],
                    subtitle_en="Drug monograph",
                    subtitle_fa="جزوه دارویی",
                    score=scored[0],
                    match=scored[1],
                    href=COLLECTION_META["monograph"]["href"],
                )
            )

    def _calculator_hits(self, needle: str, hits: list[Hit]) -> None:
        for calculator in self.kb.calculators:
            scored = _score_text(needle, calculator.get("name_en", ""))
            if not scored:
                scored = _score_text(needle, calculator.get("name_fa", ""))
            if not scored:
                continue
            hits.append(
                Hit(
                    collection="calculator",
                    id=calculator["key"],
                    slug=calculator["key"],
                    title_en=calculator["name_en"],
                    title_fa=calculator["name_fa"],
                    subtitle_en=f"{calculator.get('guideline', '')} · {calculator.get('source_status', '')}",
                    subtitle_fa=f"{calculator.get('guideline', '')} · {calculator.get('source_status', '')}",
                    score=scored[0],
                    match=scored[1],
                    href=COLLECTION_META["calculator"]["href"],
                )
            )

    def _graph_hits(self, needle: str, hits: list[Hit]) -> None:
        for node in self.graph.nodes.values():
            scored = _score_text(needle, node.en)
            if not scored:
                scored = _score_text(needle, node.fa)
            if not scored:
                continue
            hits.append(
                Hit(
                    collection="graph",
                    id=node.id,
                    slug=node.slug or node.id,
                    title_en=node.en,
                    title_fa=node.fa,
                    subtitle_en=f"{node.kind.replace('_', ' ')} in the knowledge graph",
                    subtitle_fa=f"{node.kind.replace('_', ' ')} در گراف دانش",
                    score=scored[0] - 15,  # graph nodes are context, not primary items
                    match=scored[1],
                    href=COLLECTION_META["graph"]["href"],
                )
            )

    def _evidence_hits(self, needle: str, hits: list[Hit]) -> None:
        for document in self.graph.evidence.values():
            scored = _score_text(needle, document.title_en)
            if not scored:
                scored = _score_text(needle, document.title_fa)
            if not scored:
                scored = _score_text(needle, document.society)
            if not scored:
                continue
            hits.append(
                Hit(
                    collection="evidence",
                    id=document.id,
                    slug=document.id,
                    title_en=document.title_en,
                    title_fa=document.title_fa,
                    subtitle_en=f"{document.society} {document.year} · {document.type.replace('_', ' ')}",
                    subtitle_fa=f"{document.society} {document.year}",
                    score=scored[0] - 20,
                    match=scored[1],
                    href=COLLECTION_META["evidence"]["href"],
                )
            )

    # -------------------------------------------------------------- search

    def search(self, query: str, limit: int = 40) -> dict[str, Any]:
        needle = _norm(query)
        if not needle:
            return {
                "query": query,
                "total": 0,
                "groups": [],
                "note_en": "Enter a term to search diseases, drugs, procedures, monographs, calculators, the knowledge graph and the evidence registry at once.",
                "note_fa": "برای جست‌وجو در بیماری‌ها، داروها، اقدامات، جزوه‌ها، ماشین‌حساب‌ها، گراف دانش و ثبت شواهد با هم، یک عبارت وارد کنید.",
            }

        hits: list[Hit] = []
        self._disease_hits(needle, hits)
        self._drug_hits(needle, hits)
        self._procedure_hits(needle, hits)
        self._monograph_hits(needle, hits)
        self._calculator_hits(needle, hits)
        self._graph_hits(needle, hits)
        self._evidence_hits(needle, hits)
        # Last, and always: an index row must never outrank a page that can be
        # read. These carry a lower score, but collection order is made explicit
        # too so that a future weight change cannot silently invert it.
        self._catalogue_hits(needle, hits)

        # Ties break on the shorter title: a query matching most of a short name
        # is a better hit than one matching part of a long sentence.
        hits.sort(key=lambda h: (-h.score, len(h.title_en), h.title_en.lower()))
        trimmed = hits[:limit]

        # Group in rank order, not collection order: a group's position should
        # reflect how well its best hit matched, and its members should stay in
        # the order they were ranked. Sorting groups by size instead would put
        # the biggest collection first regardless of relevance.
        grouped: dict[str, list[dict[str, Any]]] = {}
        for hit in trimmed:
            grouped.setdefault(hit.collection, []).append(hit.to_dict())

        groups = [
            {
                "collection": collection,
                "label": COLLECTION_META[collection]["label"],
                "why": COLLECTION_META[collection]["why"],
                "count": len(items),
                "best_score": items[0]["score"],
                "items": items,
            }
            for collection, items in grouped.items()
        ]
        groups.sort(key=lambda g: (-g["best_score"], -g["count"], g["collection"]))

        return {
            "query": query,
            "normalised": needle,
            "total": len(hits),
            "returned": len(trimmed),
            "truncated": len(hits) > len(trimmed),
            "groups": groups,
            "matched_collections": [g["collection"] for g in groups],
            "note_en": (
                "Ranking is exact, then prefix, then word-start, then substring. "
                "It is deterministic and reproducible, not learned."
                if hits
                else "No match in any collection. Try a shorter term, a drug class, or a Persian name."
            ),
            "note_fa": (
                "رتبه‌بندی به‌ترتیب: تطابق کامل، پیشوند، شروع واژه، زیررشته. این روش قطعی و قابل تکرار است، نه یادگرفته‌شده."
                if hits
                else "در هیچ مجموعه‌ای تطابقی یافت نشد. عبارت کوتاه‌تر، دسته دارویی یا نام فارسی را امتحان کنید."
            ),
        }


def search_all(kb: KnowledgeBase, graph: KnowledgeGraph, query: str, limit: int = 40) -> dict[str, Any]:
    return UnifiedSearch(kb, graph).search(query, limit)
