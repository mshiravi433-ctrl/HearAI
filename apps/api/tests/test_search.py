"""Tests for unified search.

A search box that silently misses a collection is worse than no search box,
because it teaches the user that absence of a result means absence of content.
These tests check that every collection is actually reachable and that an empty
result is accompanied by an explicit statement that it is not evidence of
absence.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.knowledge import get_kb
from app.core.knowledge_graph import get_graph
from app.core.search import COLLECTION_META, UnifiedSearch, search_all
from app.main import app

client = TestClient(app)
KB, GRAPH = get_kb(), get_graph()


def _groups(result: dict) -> dict[str, list[dict]]:
    return {group["collection"]: group["items"] for group in result["groups"]}


# --------------------------------------------------------------- coverage


def test_every_collection_is_indexed() -> None:
    """Each declared collection must be reachable by at least one query.

    A collection in COLLECTION_META that never returns a hit is either dead code
    or silently broken, and both are worth failing a test over.
    """
    reachable: set[str] = set()
    probes = {
        "disease": "atrial",
        "drug": "metoprolol",
        "procedure": "ablation",
        "monograph": "heart failure",
        "calculator": "score",
        "graph": "ejection",
        "evidence": "guideline",
        # The index collections are reached by a term that is in medicine but not
        # in the curated corpus — which is the whole point of having them.
        "icd_code": "cholera",
        "atc_drug": "dulaglutide",
    }
    for expected, query in probes.items():
        result = search_all(KB, GRAPH, query)
        assert expected in result["matched_collections"], (
            f"collection '{expected}' was not reached by query '{query}'"
        )
        reachable.add(expected)
    assert reachable == set(COLLECTION_META), (
        f"untested collections: {set(COLLECTION_META) - reachable}"
    )


def test_persian_query_finds_persian_content() -> None:
    result = search_all(KB, GRAPH, "فیبریلاسیون")
    assert result["total"] > 0
    assert "disease" in result["matched_collections"]


def test_english_query_does_not_match_persian_by_coincidence() -> None:
    """Scripts do not overlap, so no transliteration is needed or faked."""
    result = search_all(KB, GRAPH, "zzzznotaword")
    assert result["total"] == 0


# ---------------------------------------------------------------- ranking


def test_exact_match_outranks_substring() -> None:
    search = UnifiedSearch(KB, GRAPH)
    result = search.search("aspirin")
    flat = [item for group in result["groups"] for item in group["items"]]
    assert flat
    assert flat[0]["match"] in {"exact", "prefix"}
    assert flat[0]["collection"] == "drug"


def test_name_match_outranks_category_match() -> None:
    """A drug whose name matches must beat one that only matches on class."""
    result = search_all(KB, GRAPH, "metoprolol")
    first = result["groups"][0]["items"][0]
    assert "metoprolol" in first["title_en"].lower()
    assert first["match"] in {"exact", "prefix", "word_start"}


def test_within_a_group_shorter_title_wins_a_tie() -> None:
    """Ties break toward the shorter label, and groups keep rank order.

    Ordering is per group, not global: results are presented grouped by
    collection, so a group must be internally sorted and the groups themselves
    ordered by their best hit.
    """
    groups = search_all(KB, GRAPH, "heart")["groups"]
    best_scores = [group["best_score"] for group in groups]
    assert best_scores == sorted(best_scores, reverse=True)

    for group in groups:
        scores = [(item["score"], len(item["title_en"])) for item in group["items"]]
        assert scores == sorted(scores, key=lambda pair: (-pair[0], pair[1])), (
            f"group {group['collection']} is not sorted by rank then title length"
        )


# -------------------------------------------------------------- honesty


def test_empty_result_says_it_is_not_absence() -> None:
    result = search_all(KB, GRAPH, "zzzznotaword")
    assert result["total"] == 0
    assert "No match" in result["note_en"]
    assert result["note_fa"].strip()


def test_every_hit_carries_a_destination() -> None:
    result = search_all(KB, GRAPH, "atrial")
    for group in result["groups"]:
        for item in group["items"]:
            assert item["href"].startswith("/")
            assert "{" not in item["href"], f"unfilled placeholder in {item['href']}"
            assert item["collection_label"]["en"]
            assert item["title_en"]


def test_truncation_is_reported() -> None:
    result = search_all(KB, GRAPH, "a", limit=5)
    if result["total"] > 5:
        assert result["truncated"] is True
        assert result["returned"] < result["total"]


def test_blank_query_returns_the_hint_not_an_error() -> None:
    result = search_all(KB, GRAPH, "   ")
    assert result["total"] == 0
    assert "Enter a term" in result["note_en"]


# ------------------------------------------------------------------ HTTP


def test_search_endpoint_groups_results() -> None:
    response = client.get("/api/v1/search", params={"q": "atrial fibrillation"})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] > 0
    assert {"disease", "graph"} <= set(body["matched_collections"])
    for group in body["groups"]:
        assert group["label"]["en"] and group["label"]["fa"]


def test_collections_endpoint_declares_scope() -> None:
    response = client.get("/api/v1/search/collections")
    assert response.status_code == 200
    body = response.json()
    assert len(body["collections"]) == len(COLLECTION_META)
    assert "not evidence of absence" in body["note_en"]


def test_query_is_required() -> None:
    assert client.get("/api/v1/search").status_code == 422
