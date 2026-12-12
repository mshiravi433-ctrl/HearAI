"""
The universal catalogue: breadth without pretending to be depth.

The property that matters most is not that the index is large — it is that a
catalogue row can never be mistaken for clinical advice. Every test below checks
one of the two halves of that: the index is complete and correct, and the depth
marker tells the truth.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.catalogue import get_drug_catalogue, get_icd_catalogue, who_code_for
from app.core.config import settings
from app.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


# --------------------------------------------------------------- completeness

def test_the_icd_index_covers_all_twenty_two_who_chapters() -> None:
    icd = get_icd_catalogue()
    assert len(icd.chapters) == 22
    assert [c["num"] for c in icd.chapters] == list(range(1, 23))


def test_the_icd_index_holds_thousands_of_codes_not_a_sample() -> None:
    icd = get_icd_catalogue()
    # A curated hand-written list is ~20. A real index is four figures. If this
    # ever drops below a thousand, somebody has replaced the data with a sample.
    assert icd.counts["codes"] > 10_000
    assert icd.counts["blocks"] > 200


def test_every_code_has_a_title_and_a_chapter() -> None:
    icd = get_icd_catalogue()
    missing = [c["code"] for c in icd.codes if not c.get("title") or not c.get("chapter")]
    assert not missing, f"{len(missing)} codes lack a title or chapter, e.g. {missing[:5]}"


def test_the_drug_index_covers_every_atc_chapter() -> None:
    drugs = get_drug_catalogue()
    letters = {d["atc5"][0] for d in drugs.drugs}
    expected = set("ABCDGHJLMNPRSV")
    assert letters == expected, f"missing ATC letters: {expected - letters}"


def test_the_drug_index_holds_hundreds_of_therapeutic_groups() -> None:
    drugs = get_drug_catalogue()
    assert drugs.counts["substances"] > 1_500
    assert drugs.counts["groups"] > 400


# ------------------------------------------------------------------- the API

def test_summary_reports_breadth_and_the_curated_count_separately(
    client: TestClient,
) -> None:
    body = client.get("/api/v1/catalogue").json()
    assert body["diseases"]["codes"] > 10_000
    # Derived, not hardcoded: a literal made the count a tripwire every time the
    # knowledge base grew, which is the opposite of what it was there to catch.
    seed = json.loads((Path(settings.data_dir) / "diseases.json").read_text(encoding="utf-8"))
    assert body["diseases"]["curated_records"] == len(seed)
    assert body["drugs"]["substances"] > 1_500
    # The note is the product decision, not decoration: it is what stops a
    # catalogue row from being read as a diagnosis.
    assert "not an explanation" in body["depth_note_en"]
    assert "نمایه" in body["depth_note_fa"]


def test_pagination_reports_the_filtered_total_not_the_page(client: TestClient) -> None:
    body = client.get("/api/v1/catalogue/icd10/codes", params={"limit": 5}).json()
    assert body["returned"] == 5
    assert body["total"] > 10_000


def test_filtering_by_chapter_narrows_to_that_chapter(client: TestClient) -> None:
    body = client.get(
        "/api/v1/catalogue/icd10/codes", params={"chapter": "IX", "limit": 500}
    ).json()
    assert body["total"] > 100
    assert all(i["chapter"] == "IX" for i in body["items"])


def test_text_search_finds_a_condition_by_its_name(client: TestClient) -> None:
    body = client.get("/api/v1/catalogue/icd10/codes", params={"q": "diabetes"}).json()
    assert body["total"] > 20
    assert all("diabetes" in i["title"].lower() or "diabetes" in i["code"].lower() for i in body["items"])


def test_an_unknown_code_is_a_404_with_a_useful_hint(client: TestClient) -> None:
    r = client.get("/api/v1/catalogue/icd10/codes/ZZZ.9")
    assert r.status_code == 404
    assert "icd_code_not_found" in str(r.json())


# ------------------------------------------------------------- the depth rule

def test_a_code_without_a_written_record_says_catalogue(client: TestClient) -> None:
    body = client.get("/api/v1/catalogue/icd10/codes/E11").json()  # type 2 diabetes
    assert body["depth"] == "catalogue"
    assert body["curated"] is None


def test_a_code_with_a_written_record_says_curated_and_links_it(
    client: TestClient,
) -> None:
    body = client.get("/api/v1/catalogue/icd10/codes/I21.0").json()
    assert body["depth"] == "curated"
    assert body["curated"]["slug"] == "stemi"
    assert body["curated"]["href"] == "/diseases/stemi"


def test_a_parent_code_reaches_the_record_written_on_its_child(
    client: TestClient,
) -> None:
    """
    I21 is where a physician browses; I21.0 is where the record lives.
    """
    body = client.get("/api/v1/catalogue/icd10/codes/I21").json()
    assert body["depth"] == "curated"
    assert body["curated"]["slug"] == "stemi"


def test_the_who_stem_mapping_is_explicit_not_guessed() -> None:
    """
    Curated records carry ICD-10-CM (US) codes; the catalogue is WHO ICD-10.
    The mapping lives in one named table so it can be audited.
    """
    assert who_code_for("hfref", "I50.20") == "I50"
    assert who_code_for("af", "I48.91") == "I48"
    assert who_code_for("stemi", "I21.0") == "I21.0"  # already WHO
    assert who_code_for("preeclampsia", "O14.9") == "O14.9"


def test_a_drug_without_a_written_record_says_catalogue(client: TestClient) -> None:
    body = client.get("/api/v1/catalogue/atc/drugs/A10BJ05").json()
    assert body["depth"] == "catalogue"
    assert body["curated"] is None


def test_a_ddd_carries_the_note_that_it_is_not_a_dose(client: TestClient) -> None:
    body = client.get("/api/v1/catalogue/atc/drugs/A10BJ05").json()
    if body.get("ddd"):
        assert "not a recommended dose" in body["ddd_note_en"]


def test_atc_groups_add_up_to_the_substance_count(client: TestClient) -> None:
    groups = client.get("/api/v1/catalogue/atc/groups").json()
    total = sum(g["substances"] for g in groups["groups"])
    assert total == get_drug_catalogue().counts["substances"]


# ------------------------------------------------- catalogue in unified search

def test_a_disease_outside_the_curated_corpus_is_now_findable(
    client: TestClient,
) -> None:
    """
    Cholera has no written record and never will unless somebody writes one. It
    is still in medicine, and the catalogue makes it reachable.
    """
    body = client.get("/api/v1/search", params={"q": "cholera"}).json()
    collections = {g["collection"] for g in body["groups"]}
    assert "icd_code" in collections


def test_a_drug_outside_the_curated_corpus_is_now_findable(
    client: TestClient,
) -> None:
    body = client.get("/api/v1/search", params={"q": "dulaglutide"}).json()
    assert body["total"] >= 1
    assert any(g["collection"] == "atc_drug" for g in body["groups"])


def test_an_index_row_never_outranks_a_written_record(client: TestClient) -> None:
    """
    "Myocardial infarction" matches both the STEMI record and the ICD index row.
    The record must come first — the ranker's whole job is to put the readable
    answer above the reference that only names it.
    """
    body = client.get("/api/v1/search", params={"q": "myocardial infarction"}).json()
    flat = [i for g in body["groups"] for i in g["items"]]
    collections = [i["collection"] for i in flat]
    assert "disease" in collections
    first_disease = collections.index("disease")
    if "icd_code" in collections:
        assert first_disease < collections.index("icd_code")


def test_catalogue_collections_declare_that_they_are_index_only(
    client: TestClient,
) -> None:
    body = client.get("/api/v1/search/collections").json()
    by_key = {c["key"]: c for c in body["collections"]}
    # The wording may change; the claim may not. Both entries must deny clinical
    # content, because that denial is what lets a caller trust the depth marker.
    icd_why = by_key["icd_code"]["why"]["en"].lower()
    atc_why = by_key["atc_drug"]["why"]["en"].lower()
    assert "no clinical advice" in icd_why or "index only" in icd_why
    assert "no dose" in atc_why
