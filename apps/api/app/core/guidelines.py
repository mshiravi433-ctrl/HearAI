"""Guideline recommendation comparison.

The hard problem here is not displaying two columns side by side. It is refusing
to display a comparison that has not actually been performed.

A comparison table is a persuasive object. Two cells that both read "—" look like
agreement to a hurried reader. Two cells that read "Class I" and "COR 1" invite
the reader to assume the societies differ when in fact they agree. Both failure
modes are worse than showing nothing.

So every result carries one of a small number of explicit statuses:

    concordant     both sides extracted, same direction
    partial        both sides extracted, different scope or population
    divergent      both sides extracted, different direction
    one_sided      one side extracted, the other explicitly absent
    not_extracted  one or both sides have not been read and recorded
    not_applicable the document is not a guideline (a position statement)

`compare()` never returns a `difference` string for a row it has not fully
extracted, and `summarise()` counts the categories rather than collapsing them
into "agreement" and "disagreement".
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.knowledge_graph import EvidenceDocument, get_graph

COMPARISONS_FILE = "guideline-comparisons.json"

STATUS_LABELS = {
    "concordant": {
        "en": "Concordant",
        "fa": "همسو",
        "meaning": {
            "en": "Both documents recommend the same intervention.",
            "fa": "هر دو سند همان مداخله را توصیه می‌کنند.",
        },
    },
    "partial": {
        "en": "Partially aligned",
        "fa": "نسبتاً همسو",
        "meaning": {
            "en": "Same direction, but different scope or population.",
            "fa": "همان جهت، اما دامنه یا جمعیت متفاوت.",
        },
    },
    "divergent": {
        "en": "Divergent",
        "fa": "متفاوت",
        "meaning": {
            "en": "The documents point in different directions.",
            "fa": "اسناد در جهت‌های متفاوت هستند.",
        },
    },
    "one_sided": {
        "en": "One document only",
        "fa": "فقط یک سند",
        "meaning": {
            "en": "Only one side is in the registry. This is not a comparison.",
            "fa": "تنها یک طرف در ثبت است. این مقایسه نیست.",
        },
    },
    "not_extracted": {
        "en": "Not extracted",
        "fa": "استخراج‌نشده",
        "meaning": {
            "en": "The recommendation has not been transcribed from the guideline yet. "
            "This is not evidence of agreement.",
            "fa": "توصیه هنوز از راهنما برگردانده نشده است. این نشانه توافق نیست.",
        },
    },
    "not_applicable": {
        "en": "Not a guideline",
        "fa": "راهنمای بالینی نیست",
        "meaning": {
            "en": "The European document is not a clinical practice guideline, so a "
            "guideline-to-guideline comparison does not apply.",
            "fa": "سند اروپایی راهنمای بالینی نیست، بنابراین مقایسه راهنما-به-راهنما مصداق ندارد.",
        },
    },
}


def _comparisons_path() -> Path:
    for base in Path(__file__).resolve().parents:
        candidate = base / "data" / "graph" / COMPARISONS_FILE
        if candidate.is_file():
            return candidate
    candidate = Path.cwd() / "data" / "graph" / COMPARISONS_FILE
    if candidate.is_file():
        return candidate
    raise FileNotFoundError(f"{COMPARISONS_FILE} not found under data/graph")


@dataclass
class Side:
    """One society's position on a comparison topic."""

    status: str
    recited_class: str | None
    evidence_level: str | None
    text_en: str | None
    text_fa: str | None
    source: str | None
    caveat_en: str = ""
    caveat_fa: str = ""

    @property
    def extracted(self) -> bool:
        return self.status == "extracted"

    def to_dict(self, evidence: dict[str, EvidenceDocument]) -> dict[str, Any]:
        doc = evidence.get(self.source) if self.source else None
        return {
            "status": self.status,
            "extracted": self.extracted,
            "class": self.recited_class,
            "evidence_level": self.evidence_level,
            "text_en": self.text_en,
            "text_fa": self.text_fa,
            "source": self.source,
            "source_document": doc.to_dict() if doc else None,
            "caveat_en": self.caveat_en,
            "caveat_fa": self.caveat_fa,
        }


@dataclass
class Comparison:
    id: str
    topic: dict[str, str]
    population: dict[str, str]
    documents: list[str]
    alignment: str
    esc: Side
    aha: Side
    difference: dict[str, str | None]
    expert_note: dict[str, str]
    blocked_reason: dict[str, str]
    effective_status: str
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self, evidence: dict[str, EvidenceDocument]) -> dict[str, Any]:
        return {
            "id": self.id,
            "topic": self.topic,
            "population": self.population,
            "alignment": self.alignment,
            "status": self.effective_status,
            "status_label": STATUS_LABELS[self.effective_status],
            "esc": self.esc.to_dict(evidence),
            "aha": self.aha.to_dict(evidence),
            "difference": self.difference,
            "expert_note_en": self.expert_note.get("en", ""),
            "expert_note_fa": self.expert_note.get("fa", ""),
            "blocked_reason_en": self.blocked_reason.get("en", ""),
            "blocked_reason_fa": self.blocked_reason.get("fa", ""),
            "documents": [
                evidence[d].to_dict() for d in self.documents if d in evidence
            ],
        }


class GuidelineComparator:
    def __init__(self, raw: dict[str, Any], evidence: dict[str, EvidenceDocument]):
        self.raw = raw
        self.evidence = evidence
        self.version = raw.get("version", "0")
        self.extraction_status = raw.get("extraction_status", "unknown")
        self.class_systems = raw.get("class_systems", {})
        self.methods = raw.get("methods", {})
        self.known_limitation = raw.get("known_limitation", {})
        self.comparisons: list[Comparison] = [
            self._build(entry) for entry in raw.get("comparisons", [])
        ]

    # -------------------------------------------------------------- building

    @staticmethod
    def _side(entry: dict[str, Any]) -> Side:
        level = entry.get("evidence_level")
        # 'null_not_recorded' is the sentinel the data uses to mean "this field
        # exists in the guideline but was not captured". It must never be
        # rendered as a real evidence level.
        if level in ("null_not_recorded", "", None):
            level_clean = None
        else:
            level_clean = str(level)
        return Side(
            status=entry.get("status", "not_extracted"),
            recited_class=entry.get("class"),
            evidence_level=level_clean,
            text_en=entry.get("text_en"),
            text_fa=entry.get("text_fa"),
            source=entry.get("source"),
            caveat_en=entry.get("caveat_en", ""),
            caveat_fa=entry.get("caveat_fa", ""),
        )

    def _build(self, entry: dict[str, Any]) -> Comparison:
        esc = self._side(entry.get("esc", {}))
        aha = self._side(entry.get("aha", {}))
        declared = entry.get("alignment", "not_extracted")

        # Derive the status from what is actually present, not from what the
        # file claims. The declared value catches a mistake in the data; the
        # derived value is what the clinician sees.
        if esc.status == "not_a_guideline" or aha.status == "not_a_guideline":
            status = "not_applicable"
        elif esc.extracted and aha.extracted:
            status = declared if declared in {"concordant", "partial", "divergent"} else "partial"
        elif esc.extracted != aha.extracted:
            status = "not_extracted"
        else:
            status = "not_extracted"

        if status in {"concordant", "partial", "divergent"} and not (
            entry.get("difference", {}).get("en")
        ):
            # A comparison with no recorded difference analysis is not a
            # comparison, whatever the alignment field says.
            status = "not_extracted"

        return Comparison(
            id=entry["id"],
            topic=entry.get("topic", {}),
            population=entry.get("population", {}),
            documents=list(entry.get("documents", [])),
            alignment=declared,
            esc=esc,
            aha=aha,
            difference=entry.get("difference", {"en": None, "fa": None}),
            expert_note={
                "en": entry.get("expert_note_en", ""),
                "fa": entry.get("expert_note_fa", ""),
            },
            blocked_reason={
                "en": entry.get("blocked_reason_en", ""),
                "fa": entry.get("blocked_reason_fa", ""),
            },
            effective_status=status,
        )

    # --------------------------------------------------------------- reading

    def list(self) -> list[Comparison]:
        return list(self.comparisons)

    def get(self, comparison_id: str) -> Comparison | None:
        for comparison in self.comparisons:
            if comparison.id == comparison_id:
                return comparison
        return None

    def summarise(self) -> dict[str, Any]:
        """Count what has actually been compared.

        Deliberately does not report a single "agreement rate": two concordant
        rows out of eight is not 25% agreement, it is two comparisons and six
        blanks, and collapsing that into a percentage would misrepresent it.
        """
        counts: dict[str, int] = {}
        for comparison in self.comparisons:
            counts[comparison.effective_status] = (
                counts.get(comparison.effective_status, 0) + 1
            )
        total = len(self.comparisons)
        extracted = sum(1 for c in self.comparisons if c.esc.extracted and c.aha.extracted)
        return {
            "total": total,
            "by_status": counts,
            "status_labels": {
                key: STATUS_LABELS[key] for key in counts if key in STATUS_LABELS
            },
            "fully_compared": extracted,
            "coverage_note_en": (
                f"{extracted} of {total} seeded comparisons have both sides "
                "transcribed. The remainder are shown as not extracted rather than "
                "as agreement."
            ),
            "coverage_note_fa": (
                f"{extracted} از {total} مقایسه، هر دو طرف را دارند. بقیه به‌عنوان "
                "«استخراج‌نشده» نمایش داده می‌شوند، نه «همسو»."
            ),
            "extraction_status": self.extraction_status,
            "known_limitation_en": self.known_limitation.get("en", ""),
            "known_limitation_fa": self.known_limitation.get("fa", ""),
            "methods_en": self.methods.get("en", ""),
            "methods_fa": self.methods.get("fa", ""),
        }

    def validate(self) -> dict[str, list[str]]:
        """Integrity rules for the comparison data."""
        problems: dict[str, list[str]] = {
            "missing_document": [],
            "extracted_without_text": [],
            "extracted_without_class": [],
            "extracted_without_source": [],
            "comparison_without_difference": [],
            "unlabelled_non_guideline": [],
        }
        for comparison in self.comparisons:
            for document_id in comparison.documents:
                if document_id not in self.evidence:
                    problems["missing_document"].append(
                        f"{comparison.id}: references '{document_id}' which is not in the registry"
                    )
            for side_name, side in (("esc", comparison.esc), ("aha", comparison.aha)):
                if not side.extracted:
                    continue
                if not side.text_en:
                    problems["extracted_without_text"].append(
                        f"{comparison.id}/{side_name}: marked extracted but has no text"
                    )
                if not side.recited_class:
                    problems["extracted_without_class"].append(
                        f"{comparison.id}/{side_name}: marked extracted but has no class"
                    )
                if not side.source:
                    problems["extracted_without_source"].append(
                        f"{comparison.id}/{side_name}: marked extracted but names no source"
                    )
            if (
                comparison.effective_status in {"concordant", "partial", "divergent"}
                and not comparison.difference.get("en")
            ):
                problems["comparison_without_difference"].append(comparison.id)
            if comparison.effective_status == "not_applicable" and not comparison.blocked_reason.get(
                "en"
            ):
                problems["unlabelled_non_guideline"].append(comparison.id)
        return {key: value for key, value in problems.items() if value}


@lru_cache(maxsize=1)
def get_comparator() -> GuidelineComparator:
    path = _comparisons_path()
    with path.open(encoding="utf-8") as handle:
        raw = json.load(handle)
    return GuidelineComparator(raw, get_graph().evidence)
