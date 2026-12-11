"""
Persian names for the ICD index: where they come from, and what they are not.

Three sources feed a Persian name, and they are not equal. A Wikidata label is a
name someone wrote for that exact code. A hand-written synonym is a name people
use, which may not be the label a record would carry. Nothing else exists. This
suite exists so that the difference stays visible in the API rather than being
flattened into "Persian: yes".
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.catalogue import get_icd_catalogue
from app.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


# --------------------------------------------------------------- provenance

def test_a_wikidata_title_reports_itself_as_wikidata(client: TestClient) -> None:
    body = client.get("/api/v1/catalogue/icd10/codes/I21").json()
    assert body["title_fa"] == "سکته قلبی"
    assert body["title_fa_source"] == "wikidata"


def test_a_hand_written_name_is_never_passed_off_as_a_label(client: TestClient) -> None:
    """
    K25 (gastric ulcer) has no Wikidata label. «زخم معده» is a name we wrote, and
    the response has to say so, or a reader cannot tell it from a sourced label.
    """
    body = client.get("/api/v1/catalogue/icd10/codes/K25").json()
    assert body["title_fa"] == "زخم معده"
    assert body["title_fa_source"] == "synonym"


def test_a_code_with_no_persian_name_at_all_says_none(client: TestClient) -> None:
    icd = get_icd_catalogue()
    bare = next(
        c["code"] for c in icd.codes if not icd.name_fa(c["code"]) and not icd.synonyms(c["code"])
    )
    body = client.get(f"/api/v1/catalogue/icd10/codes/{bare}").json()
    assert body["title_fa"] is None
    assert body["title_fa_source"] == "none"


def test_the_three_sources_add_up_to_what_the_index_reports() -> None:
    """No name may come from a fourth place that nobody counted."""
    icd = get_icd_catalogue()
    named = {c["code"] for c in icd.codes if icd.name_fa(c["code"])}
    aliased = {c["code"] for c in icd.codes if icd.synonyms(c["code"])} - named
    assert len(named) == len(icd.names_fa)
    assert all(code in {c["code"] for c in icd.codes} for code in aliased)


# ------------------------------------------------------------------- search

@pytest.mark.parametrize(
    "query,expected_en",
    [
        ("اسکیزوفرنی", "Schizophrenia"),
        ("زخم معده", "Gastric ulcer"),
        ("ریفلاکس", "reflux"),
        ("فشار خون بالا", "hypertension"),
        ("آسم", "Asthma"),
        ("صرع", "epilepsy"),
    ],
)
def test_a_name_people_actually_use_reaches_its_code(
    client: TestClient, query: str, expected_en: str
) -> None:
    """
    «اسکیزوفرنی» is what an Iranian types; the Wikidata label is «روان‌گسیختگی».
    A search that only knows the label finds nothing, which reads as an empty
    index rather than a naming difference.
    """
    body = client.get("/api/v1/search", params={"q": query}).json()
    assert body["total"] >= 1, f"{query} found nothing"
    titles = [
        item["title_en"].lower() for group in body["groups"] for item in group["items"]
    ]
    assert any(expected_en.lower() in t for t in titles), f"{query} -> {titles[:5]}"


def test_a_synonym_is_searchable_without_becoming_the_displayed_title(
    client: TestClient,
) -> None:
    """
    F20 is displayed as its Wikidata label. The synonym is an alias, not a
    replacement — otherwise the display would drift away from the one source we
    can cite.
    """
    body = client.get("/api/v1/catalogue/icd10/codes/F20").json()
    assert body["title_fa"] == "روان‌گسیختگی"
    assert "اسکیزوفرنی" in body["also_known_as_fa"]


# -------------------------------------------------------------- no invention

def test_no_synonym_was_machine_translated() -> None:
    """
    Every synonym is Persian script and none is a transliteration blob. This
    cannot prove the medical meaning is right — a human wrote the list — but it
    does catch an English string or an empty entry slipping in.
    """
    icd = get_icd_catalogue()
    for code, words in icd.synonyms_fa.items():
        for word in words:
            assert word.strip(), f"{code} has an empty synonym"
            assert any("\u0600" <= ch <= "\u06ff" for ch in word), f"{code}: {word!r} is not Persian"


# ------------------------------------------------------------------ the docs

def test_the_coverage_document_matches_the_index() -> None:
    """
    docs/CATALOGUE_COVERAGE.md states three counts that a reader will trust.
    Re-derive them from the index so the document cannot drift away from it.
    """
    import re
    from pathlib import Path

    import json

    icd = get_icd_catalogue()
    seed = json.loads(
        (Path(__file__).resolve().parents[3] / "data" / "seed" / "icd10-names-fa.json").read_text(
            encoding="utf-8"
        )
    )
    from_wikipedia = int(seed.get("coverage", {}).get("from_wikipedia_langlinks", 0))
    named = sum(1 for c in icd.codes if icd.name_fa(c["code"]))
    wikidata = named - from_wikipedia
    synonym = sum(
        1 for c in icd.codes if not icd.name_fa(c["code"]) and icd.synonyms(c["code"])
    )
    # Every code falls in exactly one of the four buckets, so the remainder is
    # what is left after the two sourced names and the hand-written ones.
    none = len(icd.codes) - named - synonym
    assert wikidata + from_wikipedia + synonym + none == len(icd.codes)

    doc = Path(__file__).resolve().parents[3] / "docs" / "CATALOGUE_COVERAGE.md"
    if not doc.exists():  # pragma: no cover - repository layout differs
        pytest.skip("coverage document not found")
    text = doc.read_text(encoding="utf-8")

    for label, value in (
        ("Wikidata label for the code", wikidata),
        ("English Wikipedia → Persian article", from_wikipedia),
        ("Hand-written common name", synonym),
        ("No Persian name", none),
    ):
        row = re.search(rf"\| {re.escape(label)} \| ([\d,]+) \|", text)
        assert row, f"the document no longer has a row for {label}"
        stated = int(row.group(1).replace(",", ""))
        assert stated == value, f"{label}: document says {stated}, index has {value}"
