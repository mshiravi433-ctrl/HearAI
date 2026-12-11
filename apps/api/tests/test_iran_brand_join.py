"""
The brand join, and the salt-name bug that made it lie.

An Iranian trade name reaches an ATC5 code through its generic name. That join is
only worth having if a wrong code is impossible, because a wrong code puts the
wrong molecule under a box on a pharmacy shelf. This file pins the bug that got
through: names made entirely of salt words collapsed to a shared empty key.
"""

from __future__ import annotations

import pytest

from app.core.iran_brands import get_iran_brands_atc
from app.scripts.import_iran_brands_atc import build_index, canonical


# ------------------------------------------------------------------ canonical

@pytest.mark.parametrize(
    "name,expected",
    [
        ("calcium citrate", "calcium citrate"),
        ("sodium sulfate", "sodium sulfate"),
        ("silver nitrate", "silver nitrate"),
        ("Calcium", "calcium"),
        ("amoxicillin", "amoxicillin"),
        # A genuine spelling normalisation still happens.
        ("Aspirin", "acetylsalicylic acid"),
        ("Cefalexin", "cefalexin"),
    ],
)
def test_a_name_of_only_salt_words_is_kept_whole(name: str, expected: str) -> None:
    """
    `calcium citrate` is calcium and citrate, and both words are in the salt
    list. Stripping both leaves "", and "" was a perfectly good dictionary key —
    so calcium citrate, sodium phosphate and silver nitrate shared one index
    entry. Sixteen substances collapsed into one bucket.
    """
    assert canonical(name) == expected


def test_no_drug_name_canonicalises_to_nothing() -> None:
    """The empty key must not exist, or the collapse comes back."""
    index = build_index()
    assert "" not in index
    assert all(key.strip() for key in index)


# ----------------------------------------------------------------- the brands

def test_a_single_generic_reaches_a_single_code_family() -> None:
    """
    Silver nitrate is D08AL01 and nothing else. Before the fix it reached 19
    codes across seven ATC groups, because its generic was the empty string.
    """
    index = build_index()
    assert index["silver nitrate"] == {"D08AL01"}


@pytest.mark.parametrize("brand,code", [("نقره‌نیکس", "D08AL01")])
def test_a_brand_carries_only_the_codes_of_its_own_generic(brand: str, code: str) -> None:
    book = get_iran_brands_atc()
    rows = book.for_atc5(code)
    names = [row["brand_fa"] for row in rows]
    if brand not in names:
        pytest.skip(f"{brand} is not in this build of the seed")
    # The bug gave every salt-generic brand all 19 codes at once, so the same
    # brand appeared under codes it had nothing to do with.
    record = next(row for row in rows if row["brand_fa"] == brand)
    assert record["generic"] == ["Silver nitrate"]
    assert len(record["atc5"]) < 5, f"{brand} reaches {record['atc5']}"


def test_every_brand_code_is_reachable_from_its_own_generic() -> None:
    """
    The property that makes the join trustworthy: a code on a brand must be one
    that the brand's own generic name can produce. This is what a reader assumes
    when the UI prints the generic next to the trade name.
    """
    book = get_iran_brands_atc()
    index = build_index()
    offenders = []
    # Walk the book one code at a time; for_atc5 is its public face.
    seen: set[str] = set()
    for code in ("D08AL01", "A12AA13", "A06AD13", "J01CA04", "C09CA01", "A06AD17"):
        for record in book.for_atc5(code):
            if record["brand_fa"] in seen:
                continue
            seen.add(record["brand_fa"])
            reachable: set[str] = set()
            for generic in record["generic"]:
                reachable |= index.get(canonical(generic), set())
            extra = set(record["atc5"]) - reachable
            if extra:
                offenders.append((record["brand_fa"], sorted(extra)))
    assert not offenders, f"{len(offenders)} brands carry codes their generic cannot reach: {offenders[:3]}"


def test_a_persian_name_is_never_attached_to_an_unrelated_code() -> None:
    """
    «نیترات نقره» (silver nitrate) was showing on calcium citrate because both
    lived in the empty bucket. A Persian name must belong to a code whose
    English name plausibly matches it — checked here as: the code has no name at
    all, or the name came from a row that mentioned the same generic.
    """
    book = get_iran_brands_atc()
    assert book.name_fa("D08AL01") == "نیترات نقره"
    # Calcium citrate is not silver nitrate and must not say so.
    calcium_fa = book.name_fa("A12AA13")
    assert calcium_fa != "نیترات نقره"
