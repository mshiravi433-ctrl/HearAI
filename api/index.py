"""Vercel Python entrypoint for the CardioAI FastAPI service.

Vercel needs a module named `api/index.py` exporting an ASGI callable named
`app`. The application itself lives in `apps/api/app` so it can be tested,
containerised and run locally without any Vercel-specific code.

Two Vercel-specific details are handled here:

1. Bundling — `vercel.json` includes `apps/api/app/**` and `data/seed/**` with
   this function, so both the code and the JSON knowledge base exist at runtime.

2. Path restoration — Vercel rewrites every request to `/api/index/$1`, so the
   function receives `/api/index/api/v1/health` instead of `/api/v1/health`.
   `_RestorePath` strips the prefix so FastAPI sees the path the client asked
   for. Without this every endpoint answers 404.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.main import app as _app  # noqa: E402  (must come after sys.path is set)

#: Prefix Vercel prepends when it routes to this function.
_PREFIX = "/api/index"


class _RestorePath:
    """Strip the `/api/index` prefix Vercel adds when rewriting to us."""

    def __init__(self, asgi_app: Any) -> None:
        self.asgi_app = asgi_app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") in {"http", "websocket"}:
            path: str = scope.get("path", "")
            if path == _PREFIX or path.startswith(_PREFIX + "/"):
                restored = path[len(_PREFIX) :] or "/"
                scope = {**scope, "path": restored, "raw_path": restored.encode()}
        await self.asgi_app(scope, receive, send)


app = _RestorePath(_app)

__all__ = ["app"]
