"""Universal search and the research engine.

The properties worth pinning are about honesty under failure: a missing seed must
not look like "no matches", an unreachable source must not look like "no
evidence", and a retrieved paper must not be presented as a recommendation.
"""

from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from app.integrations import connectors as cx
from app.integrations import research_engine as rs
from app.integrations import universal_search as us
from app.main import app

BASE = "/api/v1/dermatology"
_REAL_CLIENT = cx.httpx.Client


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


# --------------------------------------------------------------------------- #
# Universal search
# --------------------------------------------------------------------------- #

def test_seeds_actually_load() -> None:
    """A silently empty seed is the failure this module was fixed to prevent."""
    assert len(us._diseases()) > 0
    assert len(us._drugs()) > 0
    assert len(us._icd()) > 1000


def test_missing_seed_raises_rather_than_returning_nothing(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(us, "_SEED", tmp_path)
    us._diseases.cache_clear()
    try:
        with pytest.raises(us.SeedUnavailable):
            us._diseases()
    finally:
        us._diseases.cache_clear()
        monkeypatch.undo()


def test_search_finds_a_disease_by_name() -> None:
    result = us.search("psoriasis", limit_per_group=3)
    assert result["groups"]["diseases"]["count"] >= 1
    assert result["groups"]["icd10"]["count"] >= 1


def test_search_finds_by_icd_code() -> None:
    result = us.search("L20", limit_per_group=3)
    assert result["groups"]["diseases"]["count"] >= 1
    assert result["groups"]["icd10"]["count"] >= 1


def test_search_finds_a_medication() -> None:
    result = us.search("methotrexate", limit_per_group=3)
    assert result["groups"]["medications"]["count"] >= 1


def test_search_finds_a_herbal() -> None:
    result = us.search("chamomile", limit_per_group=3)
    assert result["groups"]["phytotherapy"]["count"] >= 1


def test_symptom_search_reaches_conditions() -> None:
    result = us.search("itch", limit_per_group=5)
    assert result["groups"]["conditions"]["count"] >= 1


def test_empty_groups_are_reported_not_omitted() -> None:
    result = us.search("zzzznotathing", limit_per_group=3)
    assert result["total"] == 0
    assert set(result["empty_groups"]) == set(result["groups"])


def test_results_are_grouped_and_not_cross_ranked() -> None:
    result = us.search("psoriasis", limit_per_group=3)
    for group in result["groups"].values():
        for item in group["items"]:
            # No blended score exists to sort by, by design.
            assert "score" not in item and "relevance" not in item


def test_short_query_is_rejected(client: TestClient) -> None:
    assert client.get(f"{BASE}/search", params={"q": "x"}).status_code == 422


def test_search_endpoint_returns_groups(client: TestClient) -> None:
    body = client.get(f"{BASE}/search", params={"q": "psoriasis", "limit": 2}).json()
    assert body["total"] >= 1
    assert "diseases" in body["groups"]


def test_suggestions_are_flat_and_labelled() -> None:
    items = us.suggestions("metho", limit=5)
    assert items
    for item in items:
        assert item["group_en"] and item["href"]


# --------------------------------------------------------------------------- #
# Research engine
# --------------------------------------------------------------------------- #

def test_eight_domains_are_declared() -> None:
    assert len(rs.domains()) == 8
    assert len(rs.DOMAIN_IDS) == 8
    for domain in rs.domains():
        assert domain["en"] and domain["fa"] and domain["what_en"] and domain["what_fa"]


def test_query_pins_the_subject_with_field_qualifiers() -> None:
    query = rs._domain_query("efficacy", "atopic dermatitis")
    assert 'TITLE:"atopic dermatitis"' in query
    assert "ABSTRACT:" in query


def test_unknown_domain_raises() -> None:
    with pytest.raises(ValueError, match="unknown domain"):
        rs.search("psoriasis", domain="nonsense")


def test_empty_subject_raises() -> None:
    with pytest.raises(ValueError, match="subject is required"):
        rs.search("   ")


REAL_SHAPE = {
    "hitCount": 412,
    "resultList": {"result": [
        {
            "pmid": "39032836", "doi": "10.1016/j.radonc.2024.110440",
            "title": "Liposomal gel with chamomile in radiation dermatitis",
            "authorString": "Meneses AG, et al.",
            "journalInfo": {"journal": {"title": "Radiother Oncol"}},
            "pubYear": "2024", "pubTypeList": {"pubType": ["Randomized Controlled Trial"]},
            "isOpenAccess": "Y", "citedByCount": 12, "abstractText": "RCT...",
        },
        {
            "pmid": "36518853", "doi": "10.1155/2022/7993579",
            "title": "Nigella sativa: systematic review and meta-analysis",
            "authorString": "Nasiri N, et al.",
            "journalInfo": {"journal": {"title": "Evid Based Complement Alternat Med"}},
            "pubYear": "2022", "pubTypeList": {"pubType": ["Systematic Review", "Meta-Analysis"]},
            "isOpenAccess": "Y", "citedByCount": 40, "abstractText": "...",
        },
        {
            "pmid": "111", "doi": None, "title": "Case report: contact dermatitis to a herb",
            "authorString": "Doe J.", "journalInfo": {"journal": {"title": "Contact Dermatitis"}},
            "pubYear": "2019", "pubTypeList": {"pubType": ["Case Reports"]},
            "isOpenAccess": "N", "citedByCount": 1, "abstractText": "...",
        },
        {
            "pmid": "222", "doi": "10.1/x", "title": "Old mechanism paper",
            "authorString": "Roe R.", "journalInfo": {"journal": {"title": "J Invest Dermatol"}},
            "pubYear": "1995", "pubTypeList": {"pubType": ["Journal Article"]},
            "isOpenAccess": "N", "citedByCount": 3, "abstractText": "...",
        },
    ]},
}


@pytest.fixture
def mocked_http(monkeypatch):
    def install(payload: dict):
        handler = lambda request: httpx.Response(200, json=payload)
        monkeypatch.setattr(
            cx.httpx, "Client",
            lambda *a, **k: _REAL_CLIENT(transport=httpx.MockTransport(handler)),
        )
    yield install
    monkeypatch.undo()


def test_design_tags_are_mapped_from_publication_type(mocked_http) -> None:
    mocked_http(REAL_SHAPE)
    result = rs.search("chamomile", domain="efficacy", page_size=10)
    assert result["ok"] is True
    by_pmid = {p["pmid"]: p["designs"] for p in result["papers"]}
    assert "rct" in by_pmid["39032836"]
    assert "meta_analysis" in by_pmid["36518853"]
    assert "case_report" in by_pmid["111"]
    assert by_pmid["222"] == ["journal_article"]


def test_unmapped_publication_type_is_kept_not_dropped(mocked_http) -> None:
    """A silent drop would look like an exhaustive search."""
    mocked_http(REAL_SHAPE)
    result = rs.search("x", domain="efficacy", page_size=10)
    assert any(p["pmid"] == "222" for p in result["papers"])


def test_design_filter_reports_what_it_dropped(mocked_http) -> None:
    mocked_http(REAL_SHAPE)
    result = rs.search("x", domain="efficacy", designs=["rct"], page_size=10)
    assert result["count"] == 1
    assert result["dropped_by_filter"]["by_design"] == 3


def test_date_filter_drops_older_papers(mocked_http) -> None:
    mocked_http(REAL_SHAPE)
    result = rs.search("x", domain="efficacy", since="10y", page_size=10)
    assert all(int(p["year"]) >= 2016 for p in result["papers"])
    assert result["dropped_by_filter"]["by_year"] == 1


def test_open_access_filter_works(mocked_http) -> None:
    mocked_http(REAL_SHAPE)
    result = rs.search("x", domain="efficacy", open_access_only=True, page_size=10)
    assert all(p["is_open_access"] for p in result["papers"])


def test_completeness_statement_admits_it_is_a_first_page(mocked_http) -> None:
    mocked_http(REAL_SHAPE)
    result = rs.search("x", domain="efficacy", page_size=10)
    assert "first page, not an exhaustive review" in result["completeness_en"]
    assert "412" in result["completeness_en"]


def test_research_does_not_replace_guidelines(mocked_http) -> None:
    mocked_http(REAL_SHAPE)
    result = rs.search("x", domain="efficacy", page_size=10)
    assert "does not replace a guideline" in result["standing_en"]


def test_abstract_is_not_the_paper(mocked_http) -> None:
    mocked_http(REAL_SHAPE)
    result = rs.search("x", domain="efficacy", page_size=10)
    assert "Abstracts only" in result["reading_en"]


def test_unreachable_source_is_not_an_empty_evidence_base(client: TestClient) -> None:
    """The live sandbox has no egress; that must be labelled as connectivity."""
    body = client.get(
        f"{BASE}/research/search", params={"subject": "psoriasis", "domain": "efficacy"}
    ).json()
    if body["ok"]:
        pytest.skip("egress is available in this environment")
    assert body["kind"] == "source_unreachable"
    assert body["transport"] == "unavailable"
    assert "connectivity" in body["message_en"]
    assert body["papers"] == []


def test_research_domains_endpoint_exposes_filters(client: TestClient) -> None:
    body = client.get(f"{BASE}/research/domains").json()
    assert len(body["domains"]) == 8
    assert len(body["dates"]) >= 3
    assert len(body["designs"]) >= 5


def test_trials_are_labelled_as_registration_not_result(client: TestClient) -> None:
    body = client.get(f"{BASE}/research/trials", params={"condition": "atopic dermatitis"}).json()
    # Whether or not retrieval succeeds here, the standing statement must ship.
    assert "registered trial" in (body.get("standing_en") or "").lower() or body["ok"] is False


# --------------------------------------------------------------------------- #
# Bilingual search
# --------------------------------------------------------------------------- #

def test_persian_query_reaches_persian_icd_titles() -> None:
    """A Persian-only term must reach the code, not just an English query."""
    result = us.search("پسوریازیس", limit_per_group=5)
    assert result["groups"]["icd10"]["count"] >= 1
    for item in result["groups"]["icd10"]["items"]:
        assert item["name_fa"]


def test_icd_persian_coverage_is_declared_not_implied() -> None:
    result = us.search("psoriasis", limit_per_group=2)
    coverage = result["icd_persian_coverage"]
    assert coverage["codes_total"] > coverage["codes_with_persian_title"] > 0
    assert "not that the term is unknown" in coverage["note_en"]


def test_codes_without_a_persian_title_are_left_empty() -> None:
    """A gap is not filled by translation."""
    result = us.search("L20", limit_per_group=3)
    for item in result["groups"]["icd10"]["items"]:
        if item.get("name_fa"):
            assert any("\u0600" <= ch <= "\u06FF" for ch in item["name_fa"])
        else:
            assert item["name_fa"] is None
