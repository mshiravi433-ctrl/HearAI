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
}


#: Directory holding this file: <repo>/apps/api/app/core.
_HERE = Path(__file__).resolve()
#: <repo>/apps/api  — the historical base for a relative `data_dir`.
_API_ROOT = _HERE.parents[2]
#: <repo> — where `data/seed` actually lives.
_REPO_ROOT = _HERE.parents[3]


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
        self._drugs = self._read("drugs")
        self._interactions = [i for i in self._read("interactions") if not i.get("deprecated")]
        self._calculators = self._read("calculators") if (_SEED_FILES["calculators"]) else []
        self._procedures = self._read("procedures")
        self._monographs = self._read("monographs")
        self.generation += 1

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
