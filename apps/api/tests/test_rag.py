"""Retrieval tests.

These encode the properties the RAG layer must never lose:

* Persian queries are tokenised (a regex bug once dropped every Persian token).
* A drug entity query resolves to that drug's own page.
* An out-of-domain question returns **nothing** rather than a confident wrong
  answer — this is the anti-hallucination guarantee the UI depends on.
"""

from __future__ import annotations

import pytest

from app.ai.rag import expand_query, get_retriever, tokenize, weighted_query
from app.core.knowledge import get_kb


@pytest.fixture(scope="module")
def retriever():
    return get_retriever(get_kb())


def test_persian_tokens_survive_tokenisation():
    assert tokenize("انفارکتوس قلبی") == ["انفارکتوس", "قلبی"]


def test_tokenizer_normalises_arabic_variants():
    # Arabic yeh/kaf must fold to Persian so keyboard differences do not matter.
    assert tokenize("قلبي") == tokenize("قلبی")


def test_expansion_is_bilingual():
    en = expand_query("heart failure")
    assert any("\u0600" <= ch <= "\u06ff" for t in en for ch in t)


def test_original_terms_outweigh_expansions():
    weights = dict(weighted_query("warfarin"))
    assert weights["warfarin"] > weights.get("وارفارین", 0)


@pytest.mark.parametrize(
    "query,expected",
    [
        ("amiodarone", "drug:amiodarone"),
        ("metoprolol", "drug:metoprolol"),
        ("bisoprolol", "drug:bisoprolol"),
        ("spironolactone", "drug:spironolactone"),
        ("CABG", "procedure:cabg"),
        ("TAVR", "procedure:tavr"),
        ("stemi", "disease:stemi"),
    ],
)
def test_entity_query_returns_its_own_page(retriever, query, expected):
    hits = retriever.search(query, lang="en", top_k=1)
    assert hits, f"{query!r} retrieved nothing"
    assert hits[0]["doc_id"] == expected


@pytest.mark.parametrize(
    "query,expected_kind",
    [
        ("انفارکتوس قلبی", "disease"),
        ("تنگی نفس شبانه", "disease"),
        ("digoxin toxicity", "interaction"),
        ("beta blocker heart failure", "disease"),
    ],
)
def test_clinical_question_hits_relevant_kind(retriever, query, expected_kind):
    hits = retriever.search(query, lang="fa" if "قلبی" in query or "شبانه" in query else "en")
    assert hits, f"{query!r} retrieved nothing"
    assert any(h["kind"] == expected_kind for h in hits[:3])


@pytest.mark.parametrize(
    "query",
    [
        "pizza recipe",
        "how to code python",
        "who won the 1998 world cup",
        # "fracture of femur" and "hyperkalemia" used to live here. They are
        # medical questions, and this is no longer a cardiology-only corpus: a
        # universal assistant that abstains on a fracture has a coverage gap, not
        # a safety property. The abstention guarantee is tested on genuinely
        # non-medical input, which is what it was ever about.
    ],
)
def test_out_of_domain_query_returns_nothing(retriever, query):
    """The retriever must abstain, not invent. This is the core safety property."""
    assert retriever.search(query, lang="en") == []


def test_hits_carry_citable_metadata(retriever):
    hits = retriever.search("warfarin bleeding", lang="en", top_k=3)
    assert hits
    for h in hits:
        assert h["doc_id"] and h["route"].startswith("/")
        assert h["snippet"]
        assert 0 < h["relevance"] <= 1.0


def test_persian_snippet_returned_for_fa(retriever):
    hits = retriever.search("انفارکتوس قلبی", lang="fa", top_k=1)
    assert hits
    assert any("\u0600" <= ch <= "\u06ff" for ch in hits[0]["snippet"])


def test_context_block_numbers_sources(retriever):
    hits = retriever.search("warfarin bleeding", lang="en", top_k=3)
    block = retriever.context_block(hits)
    assert "[S1]" in block and "[S2]" in block


def test_tail_cutoff_drops_diluting_matches(retriever):
    """A strong hit must not be padded with barely-related passages.

    "mechanism and monitoring of amiodarone" previously returned vancomycin and
    ondansetron (they share one token). Those citations made the answer look
    broader than the evidence supported.
    """
    hits = retriever.search("mechanism and monitoring of amiodarone", lang="en", top_k=8)
    assert hits
    assert hits[0]["doc_id"] == "drug:amiodarone"
    kinds = {h["doc_id"].split(":")[0] for h in hits}
    assert "vancomycin" not in " ".join(h["doc_id"] for h in hits)
    # every returned hit must stay reasonably close to the leader
    assert all(h["relevance"] >= 0.52 for h in hits), [h["relevance"] for h in hits]
    assert "drug" in kinds
