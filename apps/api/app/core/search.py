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


def _norm(text: str) -> str:
    return re.sub(r"[\s_\-]+", " ", text.strip().lower())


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
    """Rank one field against the query. Returns (score, match kind)."""
    if not haystack:
        return None
    hay = _norm(haystack)
    if hay == needle:
        return FIELD_WEIGHTS["exact"], "exact"
    if hay.startswith(needle):
        return FIELD_WEIGHTS["prefix"], "prefix"
    if f" {needle}" in f" {hay}":
        return FIELD_WEIGHTS["word_start"], "word_start"
    if needle in hay:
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
            scored = _score_text(needle, drug.get("generic_name", ""))
            if scored:
                candidates.append(scored)
            for brand in drug.get("brand_names") or []:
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
                    title_fa=drug.get("generic_name_fa", drug["generic_name"]),
                    subtitle_en=f"{drug.get('drug_class', '')}"
                    + (f" · {' / '.join(drug['brand_names'][:2])}" if drug.get("brand_names") else ""),
                    subtitle_fa=f"{drug.get('drug_class', '')}",
                    score=best[0],
                    match=best[1],
                    href=COLLECTION_META["drug"]["href"],
                )
            )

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
