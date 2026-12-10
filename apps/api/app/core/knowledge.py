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
}


def _data_dir() -> Path:
    p = Path(settings.data_dir)
    if not p.is_absolute():
        # config is relative to apps/api; resolve from this file to be safe
        p = (Path(__file__).resolve().parents[2] / p).resolve()
    return p


class KnowledgeBase:
    def __init__(self) -> None:
        self.dir = _data_dir()
        self._diseases: list[dict[str, Any]] = []
        self._drugs: list[dict[str, Any]] = []
        self._interactions: list[dict[str, Any]] = []
        self._calculators: list[dict[str, Any]] = []
        self.reload()

    # ------------------------------------------------------------------ load
    def reload(self) -> None:
        self._diseases = self._read("diseases")
        self._drugs = self._read("drugs")
        self._interactions = [i for i in self._read("interactions") if not i.get("deprecated")]
        self._calculators = self._read("calculators") if (_SEED_FILES["calculators"]) else []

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

    def disease_by_slug(self, slug: str) -> dict[str, Any] | None:
        return next((d for d in self._diseases if d["slug"] == slug), None)

    def drug_by_slug(self, slug: str) -> dict[str, Any] | None:
        return next((d for d in self._drugs if d["slug"] == slug), None)

    def interactions_for(self, slugs: set[str]) -> list[dict[str, Any]]:
        return [i for i in self._interactions if i["drug_a"] in slugs and i["drug_b"] in slugs]

    def stats(self) -> dict[str, int]:
        return {
            "diseases": len(self._diseases),
            "drugs": len(self._drugs),
            "interactions": len(self._interactions),
            "calculators": len(self._calculators),
        }


@lru_cache
def get_kb() -> KnowledgeBase:
    return KnowledgeBase()
