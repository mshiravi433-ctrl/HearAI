"""Vercel Python entrypoint for the CardioAI FastAPI service.

Vercel looks for `api/index.py` exporting an ASGI callable named `app`. The
application itself lives in `apps/api/app` so it can be tested, containerised
and run locally without any Vercel-specific code.

Two things are Vercel-specific here:

1. Bundling — `vercel.json` includes `apps/api/app/**` and `data/seed/**` with
   this function, so the code and the JSON knowledge base exist at runtime.

2. Prefix stripping — depending on how Vercel rewrites to this function the
   request can arrive as `/api/index/api/v1/health`. `_StripFunctionPrefix` is
   plain ASGI middleware added to the FastAPI app, so `app` stays a real
   FastAPI instance (Vercel's runtime detects ASGI by type) while the prefix is
   removed before routing.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from fastapi import FastAPI  # noqa: E402

from app.main import app  # noqa: E402


class _StripFunctionPrefix:
    """Remove the `/api/index` segment Vercel may prepend to the path."""

    def __init__(self, asgi_app: Any) -> None:
        self.app = asgi_app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") in {"http", "websocket"}:
            path: str = scope.get("path", "")
            for prefix in ("/api/index",):
                if path == prefix or path.startswith(prefix + "/"):
                    restored = path[len(prefix) :] or "/"
                    scope = {**scope, "path": restored, "raw_path": restored.encode()}
                    break
        await self.app(scope, receive, send)


app.add_middleware(_StripFunctionPrefix)


__all__ = ["app", "FastAPI"]
