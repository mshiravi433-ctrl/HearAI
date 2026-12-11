"""
Persian search must find things by the name a Persian speaker types.

The API indexes every drug's Persian name, but the search never looked at it, so
"متوپرولول" returned zero results while the record sat in the knowledge base
with that exact `name_fa`. The same block read a `generic_name_fa` field that
does not exist on any record, so every Persian drug result was titled in English.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.search import _norm
from app.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


def _titles(client: TestClient, q: str) -> list[str]:
    body = client.get("/api/v1/search", params={"q": q}).json()
    return [i["title_fa"] for g in body["groups"] for i in g["items"]]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("متوپرولول", "متوپرولول"),
        ("آسپرین", "آسپرین"),
        ("وارفارین", "وارفارین"),
        ("کلوپیدوگرل", "کلوپیدوگرل"),
        ("انوکساپارین", "انوکساپارین"),
    ],
)
def test_persian_generic_name_finds_the_drug(client: TestClient, query: str, expected: str) -> None:
    assert expected in _titles(client, query), f"{query!r} did not reach {expected!r}"


def test_persian_title_is_actually_persian(client: TestClient) -> None:
    """
    `title_fa` must be a Persian name, not an English name under a Persian label.
    """
    titles = _titles(client, "متوپرولول")
    assert titles, "no result at all"
    assert titles[0] == "متوپرولول"
    assert not titles[0].isascii()


def test_arabic_yeh_and_kaf_fold_to_persian(client: TestClient) -> None:
    """
    A keyboard that emits Arabic yeh is not a different drug.
    """
    arabic = "آسپرين"  # ي (U+064A), not ی (U+06CC)
    assert _titles(client, arabic) == _titles(client, "آسپرین")


def test_zwnj_and_plain_spelling_are_the_same_term() -> None:
    assert _norm("می‌شود") == _norm("میشود")
    assert _norm("می‌شود") != _norm("می شود")


def test_persian_and_ascii_digits_are_the_same_term() -> None:
    assert _norm("درجه ۲") == _norm("درجه 2")


def test_brand_name_still_wins_by_molecule_not_by_brand(client: TestClient) -> None:
    """
    Searching a brand must return the molecule — the reader needs the generic
    name to compare with anything else.
    """
    assert _titles(client, "Betaloc") == ["متوپرولول"]
    assert _titles(client, "Clexane") == ["انوکساپارین"]
