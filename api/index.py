"""Vercel Python entrypoint for the CardioAI FastAPI service.

Vercel looks for an ASGI/WSGI callable named `app` in `api/index.py`.
The actual application lives in apps/api/app; this file only wires paths.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.main import app  # noqa: E402  (import after sys.path is set)

__all__ = ["app"]
