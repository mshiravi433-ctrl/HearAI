"""The Central Medical Brain.

Phase C of the universal-platform transformation. Before this package, the API
answered questions through `app/ai/brain.py`: a single retrieval path, tuned for
cardiology, with an optional language model bolted on as a synthesis step. That
was correct for a cardiology tool and is the wrong shape for a platform that must
cover every specialty.

What replaces it is not a bigger `brain.py`. It is a set of registries and a
planner that compose them:

    specialties  -- who knows what
    models       -- what can reason, and at what cost and privacy
    tools        -- what can be computed rather than guessed
    intent       -- what the physician actually asked for
    router       -- which model may serve this request
    plan         -- what to run, in what order
    safety       -- what must interrupt all of the above

The order matters. Safety is consulted before anything expensive happens, and a
specialised tool result is never replaced by a language model's opinion of it.
"""

from __future__ import annotations

__all__ = [
    "specialties",
    "models",
    "tools",
    "intent",
    "router",
    "plan",
    "safety",
    "chat",
]
