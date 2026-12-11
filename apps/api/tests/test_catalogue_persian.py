"""
Persian titles for the catalogue, and the limits of them.

The overlay covers roughly one code in ten. Every test here is about keeping
that number honest: a code with a Persian title must expose it, a code without
one must expose None, and search must not quietly fall back to something that
looks like a translation.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.catalogue import get_icd_catalogue
from app.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


def test_the_overlay_loads_and_is_a_minority_of_the_index() -> None:
    """
    If this ever reads 12,246, someone has machine-translated the index and the
    numbers in the UI are no longer describing real provenance.
    """
    icd = get_icd_catalogue()
    assert len(icd.names_fa) > 500
    assert len(icd.names_fa) < len(icd.codes) / 2


def test_every_persian_title_belongs_to_a_real_code() -> None:
    icd = get_icd_catalogue()
    codes = {c["code"] for c in icd.codes}
    orphans = [code for code in icd.names_fa if code not in codes]
    assert not orphans, f"{len(orphans)} Persian titles point at codes that do not exist"


def test_every_persian_title_is_written_in_persian() -> None:
    icd = get_icd_catalogue()
    latin = [c for c, t in icd.names_fa.items() if not any("\u0600" <= ch <= "\u06ff" for ch in t)]
    assert not latin, f"{len(latin)} titles contain no Persian characters, e.g. {latin[:3]}"


def test_a_code_with_a_persian_title_exposes_it(client: TestClient) -> None:
    body = client.get("/api/v1/catalogue/icd10/codes/E11").json()
    assert body["title_fa"] == "دیابت نوع ۲"
    assert body["title"] == "Type 2 diabetes mellitus"


def test_a_code_without_a_persian_title_says_null_not_english(client: TestClient) -> None:
    """
    The field must be absent, not quietly filled with the English title — a
    caller cannot tell a translation from a fallback once the two look alike.
    """
    # A00.1 (cholera due to Vibrio cholerae O1, El Tor) has no Persian title,
    # and I21 («سکته قلبی») used to be the example here until Wikidata supplied
    # one. Pick the code from the index rather than naming one, so the test keeps
    # its meaning as the overlay grows.
    icd = get_icd_catalogue()
    untitled = next(c["code"] for c in icd.codes if c["code"] not in icd.names_fa)
    body = client.get(f"/api/v1/catalogue/icd10/codes/{untitled}").json()
    assert body["title_fa"] is None


def test_persian_search_finds_a_disease_by_its_persian_name(client: TestClient) -> None:
    body = client.get("/api/v1/search", params={"q": "سنگ کلیه"}).json()
    assert body["total"] >= 1
    titles = [i["title_en"] for g in body["groups"] for i in g["items"]]
    assert any("kidney" in t.lower() or "calculus" in t.lower() for t in titles)


def test_persian_search_finds_hepatitis_b(client: TestClient) -> None:
    body = client.get("/api/v1/search", params={"q": "هپاتیت ب"}).json()
    assert body["total"] >= 1


def test_a_persian_phrase_does_not_match_a_latin_neighbour_by_substring(
    client: TestClient,
) -> None:
    """
    «وبا» (cholera) used to match «جینکوبیلوبا» (ginkgo biloba) and return a
    herbal extract. Arabic script is joined, so substring matching is wrong here.
    """
    body = client.get("/api/v1/search", params={"q": "وبا"}).json()
    titles = [i["title_en"].lower() for g in body["groups"] for i in g["items"]]
    assert not any("ginkgo" in t for t in titles)


def test_summary_reports_persian_coverage_rather_than_implying_full(
    client: TestClient,
) -> None:
    body = client.get("/api/v1/catalogue").json()
    diseases = body["diseases"]
    assert diseases["persian_titles"] > 0
    assert diseases["persian_titles"] < diseases["codes"]
    coverage = diseases["persian_coverage"]
    assert coverage["catalogue_codes"] == diseases["codes"]
    assert 0 < coverage["fraction"] < 0.5
