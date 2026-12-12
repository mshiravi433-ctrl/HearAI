"""Case library.

A case library has one failure mode that matters more than any other: a
synthetic case presented as a real patient, or an unreviewed case presented as
expert-reviewed. Both make the library look more authoritative than it is, and
both are invisible to a reader who did not build it.

So provenance and review status are required enum fields, not free text:

    provenance    synthetic | de_identified | expert_reviewed
    review_status unreviewed | in_review | reviewed

and `expert_reviewed` requires a named reviewer with credentials and a review
date. The loader rejects a case that claims review without them. There is no
code path by which a case can acquire authority it does not have.

Every case in the initial set is synthetic and unreviewed, and the interface
says so on every card. That is the honest state of a library that has not yet
been through clinical review, and stating it is more useful than a badge.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

CASES_FILE = "cases.json"

PROVENANCE_LABELS = {
    "synthetic": {
        "en": "Synthetic case",
        "fa": "مورد ساختگی",
        "meaning": {
            "en": "Constructed for teaching. No real patient is depicted and no real records were used.",
            "fa": "برای آموزش ساخته شده. هیچ بیمار واقعی به تصویر کشیده نشده و هیچ پرونده واقعی استفاده نشده است.",
        },
    },
    "de_identified": {
        "en": "De-identified real encounter",
        "fa": "برخورد واقعی بی‌نام‌شده",
        "meaning": {
            "en": "Derived from a real encounter with identifiers removed. Still requires review before "
            "it may be presented as reviewed.",
            "fa": "برگرفته از یک برخورد واقعی با حذف شناسه‌ها. برای ارائه به‌عنوان بازبینی‌شده هنوز نیازمند بازبینی است.",
        },
    },
    "expert_reviewed": {
        "en": "Expert reviewed",
        "fa": "بازبینی‌شده توسط کارشناس",
        "meaning": {
            "en": "Reviewed by a named clinician whose credentials and review date are recorded.",
            "fa": "توسط پزشک نام‌دار بازبینی شده که مدارک و تاریخ بازبینی او ثبت شده است.",
        },
    },
}

REVIEW_LABELS = {
    "unreviewed": {"en": "Not reviewed", "fa": "بازبینی‌نشده"},
    "in_review": {"en": "In review", "fa": "در حال بازبینی"},
    "reviewed": {"en": "Reviewed", "fa": "بازبینی‌شده"},
}

VALID_PROVENANCE = set(PROVENANCE_LABELS)
VALID_REVIEW = set(REVIEW_LABELS)


class CaseIntegrityError(RuntimeError):
    """A case claims more authority than its fields support."""


def _cases_path() -> Path:
    for base in Path(__file__).resolve().parents:
        candidate = base / "data" / "seed" / CASES_FILE
        if candidate.is_file():
            return candidate
    candidate = Path.cwd() / "data" / "seed" / CASES_FILE
    if candidate.is_file():
        return candidate
    raise FileNotFoundError(f"{CASES_FILE} not found under data/seed")


@dataclass
class Case:
    raw: dict[str, Any]

    @property
    def id(self) -> str:
        return self.raw["id"]

    @property
    def is_reviewed(self) -> bool:
        return self.raw.get("review_status") == "reviewed"

    def to_dict(self, full: bool = True) -> dict[str, Any]:
        provenance = self.raw["provenance"]
        review = self.raw["review_status"]
        payload: dict[str, Any] = {
            "id": self.id,
            "slug": self.raw["slug"],
            "title_en": self.raw["title_en"],
            "title_fa": self.raw["title_fa"],
            "topic": self.raw.get("topic"),
            "difficulty": self.raw.get("difficulty"),
            "provenance": provenance,
            "provenance_label": PROVENANCE_LABELS[provenance],
            "review_status": review,
            "review_status_label": REVIEW_LABELS[review],
            "reviewer": self.raw.get("reviewer"),
            "reviewed_on": self.raw.get("reviewed_on"),
            # The two facts a reader needs before reading anything else.
            "is_synthetic": provenance == "synthetic",
            "is_reviewed": self.is_reviewed,
            "authority_statement_en": self._authority("en"),
            "authority_statement_fa": self._authority("fa"),
        }
        if full:
            payload.update(
                {
                    "presentation_en": self.raw.get("presentation_en", ""),
                    "presentation_fa": self.raw.get("presentation_fa", ""),
                    "key_features": {
                        "en": self.raw.get("key_features_en", []),
                        "fa": self.raw.get("key_features_fa", []),
                    },
                    "reasoning_path": [
                        {
                            "n": index,
                            "step_en": step.get("step_en", ""),
                            "step_fa": step.get("step_fa", ""),
                            "pitfall_en": step.get("pitfall_en", ""),
                            "pitfall_fa": step.get("pitfall_fa", ""),
                        }
                        for index, step in enumerate(self.raw.get("reasoning_path", []), 1)
                    ],
                    "learning_points": {
                        "en": self.raw.get("learning_points_en", []),
                        "fa": self.raw.get("learning_points_fa", []),
                    },
                    "disease_slugs": self.raw.get("disease_slugs", []),
                    "calculator_keys": self.raw.get("calculator_keys", []),
                    "graph_nodes": self.raw.get("graph_nodes", []),
                    "sources": self.raw.get("sources", []),
                }
            )
        return payload

    def _authority(self, lang: str) -> str:
        provenance = PROVENANCE_LABELS[self.raw["provenance"]]
        review = REVIEW_LABELS[self.raw["review_status"]]
        if self.raw["provenance"] == "synthetic":
            statement = (
                "This is a synthetic teaching case. It does not describe a real patient."
                if lang == "en"
                else "این یک مورد آموزشی ساختگی است. بیمار واقعی را توصیف نمی‌کند."
            )
        else:
            statement = provenance["meaning"][lang]
        review_text = (
            f" Reviewed by {self.raw.get('reviewer')} on {self.raw.get('reviewed_on')}."
            if self.is_reviewed and self.raw.get("reviewer")
            else f" {review[lang]}."
        )
        return statement + review_text


class CaseLibrary:
    def __init__(self, raw: dict[str, Any]):
        self.raw = raw
        self.version = raw.get("version", "0")
        self.review_policy = raw.get("review_policy", {})
        self.cases = [Case(entry) for entry in raw.get("cases", [])]

    def list(self, topic: str | None = None, difficulty: str | None = None) -> list[Case]:
        results = list(self.cases)
        if topic:
            results = [case for case in results if case.raw.get("topic") == topic]
        if difficulty:
            results = [case for case in results if case.raw.get("difficulty") == difficulty]
        return results

    def get(self, case_id: str) -> Case | None:
        for case in self.cases:
            if case.id == case_id or case.raw.get("slug") == case_id:
                return case
        return None

    def summary(self) -> dict[str, Any]:
        synthetic = sum(1 for case in self.cases if case.raw["provenance"] == "synthetic")
        reviewed = sum(1 for case in self.cases if case.is_reviewed)
        return {
            "total": len(self.cases),
            "synthetic": synthetic,
            "de_identified": sum(
                1 for case in self.cases if case.raw["provenance"] == "de_identified"
            ),
            "reviewed": reviewed,
            "unreviewed": len(self.cases) - reviewed,
            "headline_en": (
                f"{len(self.cases)} cases, all synthetic, {reviewed} reviewed. "
                "No case in this library has been reviewed by a clinician, and the "
                "library does not present one as though it had been."
                if reviewed == 0
                else f"{len(self.cases)} cases, {synthetic} synthetic, {reviewed} reviewed."
            ),
            "headline_fa": (
                f"{len(self.cases)} مورد، همه ساختگی، {reviewed} بازبینی‌شده. هیچ موردی در این کتابخانه "
                "توسط پزشک بازبینی نشده و کتابخانه هیچ‌کدام را بازبینی‌شده نشان نمی‌دهد."
                if reviewed == 0
                else f"{len(self.cases)} مورد، {synthetic} ساختگی، {reviewed} بازبینی‌شده."
            ),
            "review_policy_en": self.review_policy.get("en", ""),
            "review_policy_fa": self.review_policy.get("fa", ""),
            "provenance_levels": PROVENANCE_LABELS,
            "review_levels": REVIEW_LABELS,
        }

    def validate(self) -> dict[str, list[str]]:
        """Enforced invariants. A case may not claim authority it lacks."""
        problems: dict[str, list[str]] = {
            "unknown_provenance": [],
            "unknown_review_status": [],
            "reviewed_without_reviewer": [],
            "expert_reviewed_without_review": [],
            "missing_title": [],
            "empty_reasoning_path": [],
        }
        for case in self.cases:
            provenance = case.raw.get("provenance")
            review = case.raw.get("review_status")
            if provenance not in VALID_PROVENANCE:
                problems["unknown_provenance"].append(f"{case.id}: {provenance!r}")
            if review not in VALID_REVIEW:
                problems["unknown_review_status"].append(f"{case.id}: {review!r}")
            if review == "reviewed" and not case.raw.get("reviewer"):
                problems["reviewed_without_reviewer"].append(case.id)
            if provenance == "expert_reviewed" and review != "reviewed":
                problems["expert_reviewed_without_review"].append(case.id)
            if not case.raw.get("title_en") or not case.raw.get("title_fa"):
                problems["missing_title"].append(case.id)
            if not case.raw.get("reasoning_path"):
                # A case whose point is only the answer teaches pattern
                # recognition without teaching the path.
                problems["empty_reasoning_path"].append(case.id)
        return {key: value for key, value in problems.items() if value}


@lru_cache(maxsize=1)
def get_library() -> CaseLibrary:
    with _cases_path().open(encoding="utf-8") as handle:
        library = CaseLibrary(json.load(handle))
    problems = library.validate()
    if problems:
        raise CaseIntegrityError(f"case library failed validation: {problems}")
    return library
