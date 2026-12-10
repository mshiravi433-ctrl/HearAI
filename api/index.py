"""Vercel Python entrypoint for the CardioAI FastAPI service.

Vercel needs a module named `api/index.py` exporting an ASGI callable named
`app`. The application itself lives in `apps/api/app` so that it can be tested,
packaged into a container and run locally without any Vercel-specific code.

`vercel.json` bundles `apps/api/app/**` and `data/seed/**` with this function,
so both the code and the JSON knowledge base are present at runtime.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.main import app  # noqa: E402  (must come after sys.path is set)

__all__ = ["app"]
