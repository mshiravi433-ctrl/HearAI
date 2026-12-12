"""
Iranian trade names keyed by ATC5, from a real sourced file.

The point of this dataset is that a Persian prescriber can type the name that is
printed on the box. Every test below is about that promise holding, and about the
file not quietly overstating what it covers.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.iran_brands import get_iran_brands_atc
from app.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


# --------------------------------------------------------------- the data file

def test_the_book_is_populated_from_a_named_source() -> None:
    book = get_iran_brands_atc()
    assert book.populated
    assert book.brand_count > 1000
    assert book.source.get("via"), "a brand list without a source cannot be trusted"


def test_every_brand_reaches_at_least_one_atc5() -> None:
    book = get_iran_brands_atc()
    orphans = [
        row["brand_fa"]
        for rows in book._by_atc.values()
        for row in rows
        if not row["atc5"]
    ]
    assert not orphans


def test_the_file_states_how_much_it_could_not_map() -> None:
    """
    Covering 49% of the source generics is the honest number. The file must say
    so, because a caller reading "1,585 brands" will otherwise assume that is all
    the brands that exist in Iran.
    """
    book = get_iran_brands_atc()
    cov = book.coverage
    assert cov["generics_in_source"] > cov["generics_mapped_to_atc"]
    assert "could not be mapped" in cov["note_en"]
    assert "وصل نشد" in cov["note_fa"]


def test_a_brand_that_spans_two_codes_lists_both() -> None:
    """
    An Iranian brand sold as both plain and combined amoxicillin genuinely
    reaches two codes. Narrowing to one would be a guess, so both are kept.
    """
    book = get_iran_brands_atc()
    spans = [
        rows[0]["brand_fa"]
        for code in ("J01CA04",)
        for rows in [book.for_atc5(code)]
        if rows and len(rows[0]["atc5"]) > 1
    ]
    assert spans, "no brand spans more than one ATC5; the fixture assumption is wrong"


# -------------------------------------------------------------------- the API

def test_a_substance_carries_its_persian_name_and_iranian_brands(
    client: TestClient,
) -> None:
    body = client.get("/api/v1/catalogue/atc/drugs/C09CA01").json()  # losartan
    assert body["name_fa"] == "لوزارتان"
    assert len(body["iran_brands"]) >= 2
    assert all("brand_fa" in b for b in body["iran_brands"])
    assert "نام‌های تجاری" in body["iran_brands_note_fa"]


def test_the_summary_reports_iranian_coverage_with_its_ratio(client: TestClient) -> None:
    body = client.get("/api/v1/catalogue").json()
    iran = body["drugs"]["iran_brands"]
    assert iran["populated"] is True
    assert iran["brands_listed"] > 1000
    assert iran["atc5_covered"] < body["drugs"]["substances"]


def test_a_persian_brand_finds_its_substance(client: TestClient) -> None:
    """«لوسار» is the box a patient brings in; it must reach losartan."""
    body = client.get("/api/v1/search", params={"q": "لوسار"}).json()
    assert body["total"] >= 1
    hits = [i for g in body["groups"] for i in g["items"]]
    assert any("losartan" in i["title_en"].lower() for i in hits)


def test_a_persian_generic_name_finds_its_substance(client: TestClient) -> None:
    body = client.get("/api/v1/search", params={"q": "متفورمین"}).json()
    assert body["total"] >= 1
    hits = [i for g in body["groups"] for i in g["items"]]
    assert any("metformin" in i["title_en"].lower() for i in hits)


@pytest.mark.parametrize(
    "typed,stored",
    [
        ("لووتیروکسین", "لواتیروکسین"),   # one و or two
        ("آسیکلووییر", "آسیکلوویر"),       # one ی or two
        ("نیتروفورانتوین", "نیتروفورانتوئین"),  # ئ vs ی
    ],
)
def test_a_long_vowel_typed_twice_still_matches(typed: str, stored: str) -> None:
    """
    Persian long vowels are transliterated inconsistently by every source. A
    prescriber who types the vowel twice must reach the same drug.
    """
    from app.core.search import _score_text

    assert _score_text(typed, stored) is not None


def test_the_atc_list_carries_brand_counts(client: TestClient) -> None:
    body = client.get("/api/v1/catalogue/atc/drugs", params={"q": "losartan"}).json()
    assert body["items"]
    first = body["items"][0]
    assert first["name_fa"]
    assert isinstance(first["iran_brands"], int)
