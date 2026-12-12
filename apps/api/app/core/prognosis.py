"""Prognostic model registry.

The failure mode this module guards against is a score presented as a fact. A
number like "c-statistic 0.84" looks identical whether it came from a derivation
cohort (optimistic by construction), an external validation (honest), or a
plausible extrapolation (fabricated). Without the cohort and the validation
status beside it, the number cannot be interpreted, and an uninterpretable
number presented to a clinician is a liability.

So every record here carries: the population it applies to, its inputs, its
discrimination *with the cohort it came from*, its calibration status, and its
validation level. `derivation_only` is a distinct status from `external` because
a model validated only where it was built is not a validated model.

The registry also distinguishes models this platform implements from models it
merely documents. `implemented_in_platform: false` is not a gap; it is a
boundary, and the interface shows it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

REGISTRY_FILE = "prognostic-models.json"

VALIDATION_LABELS = {
    "derivation_only": {
        "en": "Derivation only",
        "fa": "فقط اشتقاق",
        "meaning": {
            "en": "The model has only been evaluated in the cohort it was built from. "
            "Performance there is optimistic by construction.",
            "fa": "مدل فقط در کوهورتی ارزیابی شده که از آن ساخته شده است. عملکرد در آن به‌طور ساختاری خوش‌بینانه است.",
        },
    },
    "external": {
        "en": "Externally validated",
        "fa": "اعتبارسنجی خارجی",
        "meaning": {
            "en": "Performance has been assessed in at least one independent cohort.",
            "fa": "عملکرد در حداقل یک کوهورت مستقل ارزیابی شده است.",
        },
    },
    "multiple_external": {
        "en": "Multiple external validations",
        "fa": "چند اعتبارسنجی خارجی",
        "meaning": {
            "en": "Assessed in several independent cohorts, which is the strongest of the "
            "three levels and still not a guarantee for an individual patient.",
            "fa": "در چند کوهورت مستقل ارزیابی شده، که قوی‌ترین سطح از این سه است و هنوز برای یک بیمار تضمین نیست.",
        },
    },
    "none": {
        "en": "No validation recorded",
        "fa": "هیچ اعتبارسنجی ثبت نشده",
        "meaning": {
            "en": "No validation status has been recorded for this model.",
            "fa": "هیچ وضعیت اعتبارسنجی برای این مدل ثبت نشده است.",
        },
    },
}


def _registry_path() -> Path:
    for base in Path(__file__).resolve().parents:
        candidate = base / "data" / "seed" / REGISTRY_FILE
        if candidate.is_file():
            return candidate
    candidate = Path.cwd() / "data" / "seed" / REGISTRY_FILE
    if candidate.is_file():
        return candidate
    raise FileNotFoundError(f"{REGISTRY_FILE} not found under data/seed")


@dataclass
class ModelRecord:
    raw: dict[str, Any]

    @property
    def id(self) -> str:
        return self.raw["id"]

    def to_dict(self) -> dict[str, Any]:
        status = self.raw.get("validation_status", "none")
        discrimination = self.raw.get("discrimination", {})
        return {
            "id": self.id,
            "name_en": self.raw.get("name_en", self.id),
            "name_fa": self.raw.get("name_fa", self.id),
            "purpose_en": self.raw.get("purpose_en", ""),
            "purpose_fa": self.raw.get("purpose_fa", ""),
            "outcome": {
                "en": self.raw.get("outcome_en", ""),
                "fa": self.raw.get("outcome_fa", ""),
            },
            "population": self.raw.get("population", {}),
            "version": self.raw.get("version", ""),
            "inputs": self.raw.get("inputs", []),
            "discrimination": {
                "c_statistic": discrimination.get("c_statistic"),
                # A c-statistic without its cohort is uninterpretable, so the
                # two are returned together and the cohort is never optional.
                "cohort_en": discrimination.get("cohort_en", ""),
                "cohort_fa": discrimination.get("cohort_fa", ""),
                "reported": discrimination.get("c_statistic") is not None,
            },
            "calibration": self.raw.get("calibration", {}),
            "validation": {
                "status": status,
                "label": VALIDATION_LABELS.get(status, VALIDATION_LABELS["none"]),
                "note_en": self.raw.get("validation_note_en", ""),
                "note_fa": self.raw.get("validation_note_fa", ""),
            },
            "source_documents": self.raw.get("source_documents", []),
            "implemented_in_platform": self.raw.get("implemented_in_platform", False),
            "calculator_key": self.raw.get("calculator_key"),
            "platform_implementation_status": self.raw.get(
                "platform_implementation_status", "not-implemented"
            ),
            "platform_caveat_en": self.raw.get("platform_caveat_en", ""),
            "platform_caveat_fa": self.raw.get("platform_caveat_fa", ""),
            "review_status": self.raw.get("platform_review_status", ""),
        }


class PrognosticRegistry:
    def __init__(self, raw: dict[str, Any]):
        self.raw = raw
        self.version = raw.get("version", "0")
        self.models = [ModelRecord(entry) for entry in raw.get("models", [])]
        self.methods = raw.get("methods", {})

    def list(self) -> list[ModelRecord]:
        return list(self.models)

    def get(self, model_id: str) -> ModelRecord | None:
        for model in self.models:
            if model.id == model_id:
                return model
        return None

    def summary(self) -> dict[str, Any]:
        implemented = [m for m in self.models if m.raw.get("implemented_in_platform")]
        documented = [m for m in self.models if not m.raw.get("implemented_in_platform")]
        without_c = [
            m.id for m in self.models if m.raw.get("discrimination", {}).get("c_statistic") is None
        ]
        demo = [
            m.id
            for m in self.models
            if m.raw.get("platform_implementation_status") == "demo-unvalidated"
        ]
        return {
            "total": len(self.models),
            "implemented_in_platform": len(implemented),
            "documented_only": len(documented),
            "without_confirmed_c_statistic": without_c,
            "platform_unvalidated_implementations": demo,
            "note_en": (
                f"{len(implemented)} models are implemented here and {len(documented)} are documented "
                "only. Where a c-statistic could not be confirmed from its source it is left empty "
                "rather than estimated."
            ),
            "note_fa": (
                f"{len(implemented)} مدل اینجا پیاده‌سازی شده و {len(documented)} فقط مستند است. هرجا "
                "c-statistic از منبع تأیید نشده، خالی مانده و برآورد نشده است."
            ),
            "methods_en": self.methods.get("en", ""),
            "methods_fa": self.methods.get("fa", ""),
        }

    def validate(self) -> dict[str, list[str]]:
        problems: dict[str, list[str]] = {
            "c_statistic_without_cohort": [],
            "implemented_without_calculator": [],
            "unknown_validation_status": [],
            "missing_population": [],
        }
        for model in self.models:
            discrimination = model.raw.get("discrimination", {})
            if discrimination.get("c_statistic") is not None and not discrimination.get("cohort_en"):
                problems["c_statistic_without_cohort"].append(model.id)
            if model.raw.get("implemented_in_platform") and not model.raw.get("calculator_key"):
                problems["implemented_without_calculator"].append(model.id)
            if model.raw.get("validation_status") not in VALIDATION_LABELS:
                problems["unknown_validation_status"].append(model.id)
            if not model.raw.get("population", {}).get("en"):
                problems["missing_population"].append(model.id)
        return {key: value for key, value in problems.items() if value}


@lru_cache(maxsize=1)
def get_registry() -> PrognosticRegistry:
    with _registry_path().open(encoding="utf-8") as handle:
        return PrognosticRegistry(json.load(handle))
