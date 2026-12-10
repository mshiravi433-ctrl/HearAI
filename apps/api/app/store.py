"""In-memory + file-backed store for the demo API.

Replace with PostgreSQL + SQLAlchemy/Alembic in Phase 1 (Master Spec §11.4).
The interface is intentionally repository-shaped so the swap does not touch
the routers.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.models.schemas import PatientCreate

_VAR = settings.runtime_var_dir
_FILE = _VAR / "patients.json"


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _load() -> dict[str, dict[str, Any]]:
    if not _FILE.exists():
        return {}
    try:
        return json.loads(_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _save(data: dict[str, dict[str, Any]]) -> None:
    _VAR.mkdir(parents=True, exist_ok=True)
    _FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


class PatientStore:
    def __init__(self) -> None:
        self._data = _load()

    def list(self) -> list[dict[str, Any]]:
        return sorted(self._data.values(), key=lambda p: p["created_at"], reverse=True)

    def get(self, patient_id: str) -> dict[str, Any] | None:
        return self._data.get(patient_id)

    def create(self, payload: PatientCreate) -> dict[str, Any]:
        pid = str(uuid.uuid4())
        record = {
            **payload.model_dump(),
            "id": pid,
            "created_at": _now(),
            "updated_at": _now(),
        }
        self._data[pid] = record
        _save(self._data)
        return record

    def update(self, patient_id: str, payload: PatientCreate) -> dict[str, Any] | None:
        if patient_id not in self._data:
            return None
        record = {**self._data[patient_id], **payload.model_dump(), "updated_at": _now()}
        self._data[patient_id] = record
        _save(self._data)
        return record

    def delete(self, patient_id: str) -> bool:
        if patient_id not in self._data:
            return False
        del self._data[patient_id]
        _save(self._data)
        return True


patient_store = PatientStore()


class ObservationStore:
    """Per-patient observation log, keyed by patient id.

    Deliberately separate from the patient record. A patient record is identity
    and context; an observation log is a time series. Merging them would make
    "no labs" and "normal labs" the same thing, which is the failure this whole
    module exists to avoid.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._data: dict[str, list[dict[str, Any]]] = {}
        if path.exists():
            try:
                self._data = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                self._data = {}

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def list(self, patient_id: str) -> list[dict[str, Any]]:
        return list(self._data.get(patient_id, []))

    def add_many(self, patient_id: str, observations: list[dict[str, Any]]) -> list[dict[str, Any]]:
        bucket = self._data.setdefault(patient_id, [])
        bucket.extend(observations)
        self._save()
        return observations

    def clear(self, patient_id: str) -> int:
        removed = len(self._data.get(patient_id, []))
        self._data[patient_id] = []
        self._save()
        return removed


observation_store = ObservationStore(_VAR / "observations.json")
