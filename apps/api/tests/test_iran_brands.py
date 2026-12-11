"""
Iranian trade names: loaded from a source, refused when unattributed.

The interesting property is not that a name can be stored — it is that a name
cannot be stored without a source. A hallucinated brand is read off the screen and
repeated at a pharmacy, so the validator is the feature.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.iran_brands import IranBrandBook, validate_entry
from app.main import app

BRANDS = Path(__file__).resolve().parents[3] / "data" / "seed" / "iran-brands.json"


# --------------------------------------------------------------- the validator

def test_a_brand_with_a_registration_number_is_accepted() -> None:
    entry = validate_entry(
        {
            "brand_fa": "نمونه",
            "manufacturer": "شرکت نمونه",
            "registration": "IRC-12345",
            "source": "irc.fda.gov.ir (read 2026-12-10)",
        }
    )
    assert entry.brand_fa == "نمونه"
    assert entry.registration == "IRC-12345"


def test_a_brand_with_no_registration_needs_a_manufacturer() -> None:
    """
    A source string alone validates anything, because every import carries one.
    """
    with pytest.raises(ValueError):
        validate_entry({"brand_fa": "نمونه", "source": "some catalogue"})

    accepted = validate_entry(
        {
            "brand_fa": "نمونه",
            "manufacturer": "شرکت نمونه",
            "source": "product leaflet (read 2026-12-10)",
        }
    )
    assert accepted.manufacturer == "شرکت نمونه"


def test_a_placeholder_brand_is_rejected() -> None:
    for placeholder in ("", "  ", "-", "—", "?"):
        with pytest.raises(Exception):
            validate_entry(
                {"brand_fa": placeholder, "manufacturer": "m", "registration": "r", "source": "s"}
            )


def test_an_entry_missing_its_source_is_rejected() -> None:
    with pytest.raises(ValueError):
        validate_entry({"brand_fa": "نمونه", "manufacturer": "شرکت", "registration": "r"})


# --------------------------------------------------------------- the empty file

def test_the_shipped_file_is_empty_and_says_so() -> None:
    """
    A blank list must not read as "this drug is unregistered in Iran".
    """
    data = json.loads(BRANDS.read_text(encoding="utf-8"))
    book = IranBrandBook(data)
    status = book.status()
    if not status["populated"]:
        assert status["note_en"], "an empty list must explain itself"
        assert status["brands_listed"] == 0


def test_the_drug_endpoint_reports_an_empty_list_as_empty_not_as_absent() -> None:
    client = TestClient(app)
    body = client.get("/api/v1/drugs/metoprolol").json()
    assert "iran_brands" in body
    assert isinstance(body["iran_brands"], list)
    status = body["iran_brands_status"]
    assert status["listed"] == len(body["iran_brands"])
    if not status["populated"]:
        assert status["note_en"], "the response must say the list was never imported"


# --------------------------------------------------------------- search

def test_persian_brand_is_searchable_when_present() -> None:
    """
    Uses whatever the file holds, so this passes both before and after an import
    — the point is that the search reads the field, not that a specific brand
    exists.
    """
    data = json.loads(BRANDS.read_text(encoding="utf-8"))
    book = IranBrandBook(data)
    if not book.populated:
        pytest.skip("no Iranian brands imported in this build")

    client = TestClient(app)
    slug, brand = book.all_brand_terms()[0]
    body = client.get("/api/v1/search", params={"q": brand}).json()
    titles = [i["slug"] for g in body["groups"] for i in g["items"] if i["collection"] == "drug"]
    assert slug in titles, f"searching {brand!r} did not reach {slug}"


def test_a_brand_written_with_a_space_finds_the_zwnj_brand() -> None:
    data = json.loads(BRANDS.read_text(encoding="utf-8"))
    book = IranBrandBook(data)
    spaced = [(s, b) for s, b in book.all_brand_terms() if "\u200c" in b]
    if not spaced:
        pytest.skip("no ZWNJ brand imported in this build")
    slug, brand = spaced[0]
    client = TestClient(app)
    body = client.get("/api/v1/search", params={"q": brand.replace("\u200c", " ")}).json()
    titles = [i["slug"] for g in body["groups"] for i in g["items"] if i["collection"] == "drug"]
    assert slug in titles


# --------------------------------------------------------------- the importer

def test_importer_writes_attributed_entries_and_refuses_the_rest(tmp_path, monkeypatch) -> None:
    """
    The importer is the only way data enters the file, so its refusal behaviour is
    the guard. Everything runs against a temporary data directory, so no invented
    brand can reach the shipped corpus.
    """
    import shutil

    from app.core import iran_brands as module
    from app.scripts import import_iran_brands as importer

    data_dir = tmp_path / "seed"
    data_dir.mkdir()
    shutil.copy(Path(__file__).resolve().parents[3] / "data" / "seed" / "drugs.json", data_dir)
    (data_dir / "iran-brands.json").write_text(
        json.dumps({"version": "0.1.0", "drugs": {}, "source_note_en": ""}), encoding="utf-8"
    )
    monkeypatch.setattr("app.core.config.settings.data_dir", str(data_dir))

    source = tmp_path / "source.json"
    source.write_text(
        json.dumps(
            {
                "source": "unit-test catalogue",
                "products": [
                    {
                        "brand_fa": "نمونه لوزار",
                        "manufacturer": "شرکت نمونه",
                        "registration": "T-1",
                        "generic": "losartan",
                    },
                    # no registration and no manufacturer → must be refused
                    {"brand_fa": "نامعتبر", "generic": "aspirin"},
                    # no such drug → must be refused
                    {"brand_fa": "بی‌هدف", "manufacturer": "م", "registration": "T-2",
                     "generic": "no-such-drug"},
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    exit_code = importer.main(["--file", str(source)])
    written = json.loads((data_dir / "iran-brands.json").read_text(encoding="utf-8"))

    assert exit_code == 1, "a run with refusals must not report success"
    assert list(written["drugs"]) == ["losartan"], "only the valid, matched entry is written"
    assert written["drugs"]["losartan"][0]["registration"] == "T-1"
    assert written["source_note_en"].startswith("Iranian trade names imported from")

    # And the loader reads it back as populated.
    module.clear_cache()
    monkeypatch.setattr("app.core.iran_brands._path", lambda: data_dir / "iran-brands.json")
    book = module.get_iran_brands()
    assert book.populated and book.drug_count == 1
    module.clear_cache()


def test_importer_refuses_a_file_that_does_not_name_its_source(tmp_path) -> None:
    from app.scripts import import_iran_brands as importer

    bad = tmp_path / "source.json"
    bad.write_text(json.dumps({"products": []}), encoding="utf-8")
    assert importer.main(["--file", str(bad), "--dry-run"]) == 2
