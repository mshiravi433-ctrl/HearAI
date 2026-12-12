"""Agent primitives.

Every agent response is wrapped in an `AgentResponse` that carries:

- `evidence`   : structured pointers to the deterministic engines/datasets used
- `confidence` : numeric + qualitative, with the *type* of confidence
- `safety`     : whether human review is required, emergency flags, limitations
- `engine`     : "mock" when no LLM is configured — never claim otherwise

The orchestrator is the only component allowed to aggregate agents, and it
must annotate disagreements, not silently pick a winner.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentResponse:
    agent: str
    task: str
    content_en: str
    content_fa: str
    confidence: float
    confidence_type: str = "heuristic-uncalibrated"
    evidence: list[dict[str, Any]] = field(default_factory=list)
    safety: dict[str, Any] = field(default_factory=dict)
    engine: str = "mock"
    latency_ms: int = 0
    data: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "agent": self.agent,
            "task": self.task,
            "content_en": self.content_en,
            "content_fa": self.content_fa,
            "confidence": round(self.confidence, 2),
            "confidence_type": self.confidence_type,
            "evidence": self.evidence,
            "safety": self.safety,
            "engine": self.engine,
            "latency_ms": self.latency_ms,
            "data": self.data,
        }


class Timer:
    def __enter__(self) -> Timer:
        self._start = time.perf_counter()
        return self

    def __exit__(self, *exc: object) -> None:
        self.ms = int((time.perf_counter() - self._start) * 1000)


def evidence(source: str, detail: str, url: str = "", kind: str = "knowledge-base") -> dict[str, Any]:
    return {"source": source, "detail": detail, "url": url, "kind": kind}
