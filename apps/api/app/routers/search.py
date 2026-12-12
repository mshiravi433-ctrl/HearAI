"""Unified search across every knowledge collection."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from app.core.knowledge import get_kb
from app.core.knowledge_graph import get_graph
from app.core.search import COLLECTION_META, search_all

router = APIRouter(prefix="/search", tags=["search"])


@router.get("")
def unified_search(
    q: str = Query(min_length=1, max_length=120),
    limit: int = Query(default=40, ge=1, le=200),
) -> dict[str, Any]:
    """Search diseases, drugs, procedures, monographs, calculators, the graph
    and the evidence registry in one call.

    Results are grouped by collection rather than pooled, because the same word
    means different things in different collections and a flat list would not
    say which is which.
    """
    return search_all(get_kb(), get_graph(), q, limit)


@router.get("/collections")
def list_collections() -> dict[str, Any]:
    """What the search covers, published so the scope is legible before use."""
    return {
        "collections": [
            {"key": key, **meta} for key, meta in COLLECTION_META.items()
        ],
        "note_en": "A search only reaches these collections. Anything outside them — "
        "for example a guideline recommendation that has not been transcribed — "
        "will return nothing, and an empty result is not evidence of absence.",
        "note_fa": "جست‌وجو فقط به این مجموعه‌ها می‌رسد. هر چیز بیرون از آن‌ها — مثلاً توصیه‌ای "
        "که برگردانده نشده — نتیجه‌ای برنمی‌گرداند و نتیجه خالی نشانه نبودن نیست.",
    }
