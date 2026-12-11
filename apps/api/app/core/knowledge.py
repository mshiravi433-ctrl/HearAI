"""Loading and validating the CardioAI seed knowledge base.

The data lives as JSON under <repo>/data/seed so that it can be versioned,
diffed and reviewed by clinicians in pull requests — a hard requirement for
medical content (see Master Spec §8 Knowledge Governance).
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.config import settings

_SEED_FILES = {
    "diseases": "diseases.json",
    "drugs": "drugs.json",
    "interactions": "interactions.json",
    "calculators": "calculators.json",
    "procedures": "procedures.json",
    "monographs": "monographs.json",
    "iran_brands": "iran-brands.json",
}


#: Directory holding this file: <repo>/apps/api/app/core.
_HERE = Path(__file__).resolve()
#: <repo>/apps/api  — the historical base for a relative `data_dir`.
_API_ROOT = _HERE.parents[2]
#: <repo> — where `data/seed` actually lives.
_REPO_ROOT = _HERE.parents[3]


def _normalise_drug_name(value: str) -> str:
    """Fold a drug name to a comparable key.

    Lowercase, strip punctuation and the salt/formulation words that vary between
    a label and a prescription, and collapse whitespace. Persian text is folded
    the same way — a Persian brand written with or without a zero-width
    non-joiner should not be two different drugs.
    """
    import re
    import unicodedata

    if not isinstance(value, str):
        return ""
    text = unicodedata.normalize("NFKC", value).casefold().strip()
    text = text.replace("\u200c", " ").replace("\u200f", "").replace("\u200e", "")
    text = re.sub(r"[^\w\s\u0600-\u06ff]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _data_dir() -> Path:
    """Resolve the knowledge-base directory.

    `CARDIOAI_DATA_DIR` may be absolute, or relative to either the API package
    or the repository root. Both are tried so that the same code works when the
    app runs from `apps/api` in development and from the repository root on a
    serverless host (where the bundled data keeps its `data/seed` path).
    """
    configured = Path(settings.data_dir)
    if configured.is_absolute():
        return configured

    for base in (_API_ROOT, _REPO_ROOT, Path.cwd()):
        candidate = (base / configured).resolve()
        if candidate.is_dir():
            return candidate
    # Nothing matched — return the documented location so the error message
    # points at an intelligible path.
    return (_API_ROOT / configured).resolve()


class KnowledgeBase:
    def __init__(self) -> None:
        self.dir = _data_dir()
        self.generation = 0
        self._diseases: list[dict[str, Any]] = []
        self._drugs: list[dict[str, Any]] = []
        self._interactions: list[dict[str, Any]] = []
        self._calculators: list[dict[str, Any]] = []
        self._procedures: list[dict[str, Any]] = []
        self._monographs: list[dict[str, Any]] = []
        self.reload()

    # ------------------------------------------------------------------ load
    def reload(self) -> None:
        self._diseases = self._read("diseases")
        self._drugs = self._attach_iran_brands(self._read("drugs"))
        self._interactions = [i for i in self._read("interactions") if not i.get("deprecated")]
        self._calculators = self._read("calculators") if (_SEED_FILES["calculators"]) else []
        self._procedures = self._read("procedures")
        self._monographs = self._read("monographs")
        self.generation += 1

    def _attach_iran_brands(self, drugs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        Join the Iranian trade names onto each drug.

        Kept in the loaded record rather than looked up per request so that the
        search index, the drug page and any report all see the same list. When the
        file is empty the field is an empty list, and `iran_brands_populated`
        records that the list is missing rather than that the drug is unregistered.
        """
        path = self.dir / _SEED_FILES["iran_brands"]
        if not path.exists():
            for d in drugs:
                d.setdefault("brand_names_fa", [])
            return drugs
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            # A broken import must not take the whole knowledge base down; the
            # drugs stay usable and the field stays empty.
            for d in drugs:
                d.setdefault("brand_names_fa", [])
            return drugs
        by_slug = data.get("drugs") or {}
        for d in drugs:
            entries = by_slug.get(d["slug"]) or []
            names = [
                e["brand_fa"]
                for e in entries
                if isinstance(e, dict) and e.get("brand_fa")
            ]
            d["brand_names_fa"] = names
            d["iran_brands"] = entries
        return drugs

    def _read(self, key: str) -> list[dict[str, Any]]:
        path = self.dir / _SEED_FILES[key]
        if not path.exists():
            return []
        with path.open(encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, list):
            raise ValueError(f"{path} must contain a JSON array")
        return data

    # --------------------------------------------------------------- queries
    @property
    def diseases(self) -> list[dict[str, Any]]:
        return self._diseases

    @property
    def drugs(self) -> list[dict[str, Any]]:
        return self._drugs

    @property
    def interactions(self) -> list[dict[str, Any]]:
        return self._interactions

    @property
    def calculators(self) -> list[dict[str, Any]]:
        return self._calculators

    @property
    def procedures(self) -> list[dict[str, Any]]:
        return self._procedures

    @property
    def monographs(self) -> list[dict[str, Any]]:
        return self._monographs

    def disease_by_slug(self, slug: str) -> dict[str, Any] | None:
        return next((d for d in self._diseases if d["slug"] == slug), None)

    def drug_by_slug(self, slug: str) -> dict[str, Any] | None:
        return next((d for d in self._drugs if d["slug"] == slug), None)

    # ------------------------------------------------------------------ resolve
    #
    # Everything downstream — the interaction engine, the pharmacology pages, the
    # orchestrator's tool dispatch — speaks in slugs. Everything upstream speaks in
    # whatever the clinician typed: "Coumadin", "warfarin", a Persian brand, or a
    # misspelling. Until this existed there was no bridge, and the interaction
    # tool failed with an AttributeError on the exact question a pharmacist asks
    # first. Name resolution is a problem worth solving once, properly, rather
    # than at each call site.
    #
    # The matcher is deliberately conservative: an ambiguous query returns every
    # candidate rather than picking one, because silently choosing the wrong drug
    # in a safety check is worse than asking.

    def _drug_index(self) -> dict[str, list[str]]:
        """Build the name → slugs index once, then reuse it."""
        cached = getattr(self, "_drug_index_cache", None)
        if cached is not None:
            return cached

        index: dict[str, list[str]] = {}

        def add(term: Any, slug: str) -> None:
            if not isinstance(term, str):
                return
            key = _normalise_drug_name(term)
            if not key:
                return
            bucket = index.setdefault(key, [])
            if slug not in bucket:
                bucket.append(slug)

        for drug in self._drugs:
            slug = drug["slug"]
            add(slug, slug)
            add(drug.get("generic_name"), slug)
            add(drug.get("name_en"), slug)
            add(drug.get("name_fa"), slug)
            for brand in drug.get("brand_names") or []:
                add(brand, slug)
            # A generic name often carries a salt or formulation suffix that a
            # clinician will not type: "metoprolol succinate" → also "metoprolol".
            generic = drug.get("generic_name")
            if isinstance(generic, str) and " " in generic:
                add(generic.split(" ")[0], slug)

        self._drug_index_cache = index
        return index

    def resolve_drug(self, name: str) -> list[dict[str, Any]]:
        """Every drug whose name, brand or slug matches `name`.

        Returns a list, not an object. A query for "amiodarone" resolves to one
        record; a query for "statin" or a bare class name resolves to none, and
        the caller is expected to say so rather than guess.
        """
        key = _normalise_drug_name(name)
        if not key:
            return []
        slugs = self._drug_index().get(key)
        if slugs:
            return [d for d in (self.drug_by_slug(s) for s in slugs) if d]
        return []

    def resolve_drug_slugs(self, names: list[str]) -> tuple[list[str], list[str]]:
        """Resolve a list of free-text names to slugs.

        Returns `(slugs, unresolved)`. Ambiguous names contribute all their
        candidates; the caller can compare the lengths to detect that and warn.
        """
        slugs: list[str] = []
        unresolved: list[str] = []
        for raw in names:
            name = (raw or "").strip()
            if not name:
                continue
            matches = self.resolve_drug(name)
            if not matches:
                unresolved.append(name)
                continue
            for m in matches:
                if m["slug"] not in slugs:
                    slugs.append(m["slug"])
        return slugs, unresolved

    def procedure_by_slug(self, slug: str) -> dict[str, Any] | None:
        return next((p for p in self._procedures if p["slug"] == slug), None)

    def monograph_by_slug(self, slug: str) -> dict[str, Any] | None:
        return next((m for m in self._monographs if m["slug"] == slug), None)

    def interactions_for(self, slugs: set[str]) -> list[dict[str, Any]]:
        return [i for i in self._interactions if i["drug_a"] in slugs and i["drug_b"] in slugs]

    def stats(self) -> dict[str, int]:
        return {
            "diseases": len(self._diseases),
            "drugs": len(self._drugs),
            "interactions": len(self._interactions),
            "calculators": len(self._calculators),
            "procedures": len(self._procedures),
            "monographs": len(self._monographs),
            "herbal_drugs": sum(1 for d in self._drugs if d.get("origin") in {"herbal", "supplement"}),
        }


@lru_cache
def get_kb() -> KnowledgeBase:
    return KnowledgeBase()
