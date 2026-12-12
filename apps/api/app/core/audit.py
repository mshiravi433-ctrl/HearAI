"""Append-only audit log (JSONL).

Master Spec §9.5 requires that every access to a patient record is recorded.
This demo implementation writes to a local JSONL file; production replaces it
with an immutable store (WORM bucket or append-only Postgres table) and
role-based access controls.
"""

from __future__ import annotations

import json
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.config import settings


class AuditLog:
    def __init__(self, path: Path | None = None, enabled: bool = True) -> None:
        self.enabled = enabled
        self.path = path or (settings.runtime_var_dir / "audit.jsonl")
        self._lock = threading.Lock()

    def record(self, action: str, detail: dict[str, Any] | None = None, actor: str = "anonymous") -> None:
        if not self.enabled:
            return
        entry = {
            "ts": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "action": action,
            "actor": actor,
            "detail": detail or {},
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def tail(self, limit: int = 100) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()[-limit:]
        return [json.loads(line) for line in lines if line.strip()]
