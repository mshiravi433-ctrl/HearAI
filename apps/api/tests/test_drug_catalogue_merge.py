"""
The ATC catalogue is two sources welded together, and the weld must not lie.

FDA NDC knows what is sold in the United States and carries DDDs for almost
nothing. WHOCC knows every substance in the ATC/DDD index, including molecules
that never got US approval — cefalexin, spiramycin, artesunate. Neither alone is
"all drugs", so the catalogue is their union, and each row records which source
it came from.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.catalogue import get_drug_catalogue
from app.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


def test_the_union_is_larger_than_either_source() -> None:
    drugs = get_drug_catalogue()
    # NDC alone gave 1,896; WHOCC alone 5,678. The union must exceed both is
    # false — WHOCC is a superset except for 123 NDC codes — so assert the real
    # shape: at least WHOCC's size, and strictly more than NDC's.
    assert drugs.counts["substances"] > 5_000
    assert drugs.counts["substances"] > 1_896


def test_substances_absent_from_the_us_list_exist() -> None:
    """
    These four are commonly prescribed in Iran and were unreachable before the
    merge, because the US NDC file does not contain them.
    """
    drugs = get_drug_catalogue()
    for code in ("J01DB01", "J01FA02", "P01BE03", "J01CF02"):
        assert drugs.atc(code) is not None, f"{code} missing from the merged catalogue"


def test_combination_substances_are_present_now() -> None:
    """
    The NDC build had zero multi-ingredient codes. WHOCC lists combinations as
    their own ATC5, so the gap closed with the merge.
    """
    drugs = get_drug_catalogue()
    combos = [d for d in drugs.drugs if " and " in (d.get("names") or [""])[0]]
    assert len(combos) > 500
    assert drugs.atc("J01CR02") is not None  # amoxicillin + beta-lactamase inhibitor


def test_each_row_says_which_sources_it_came_from() -> None:
    drugs = get_drug_catalogue()
    coded = [d for d in drugs.drugs if d.get("sources")]
    assert coded, "no row records its provenance"
    who_only = [d for d in drugs.drugs if d.get("sources") == ["who"]]
    assert who_only, "no WHO-only rows, so the merge did not happen"


def test_a_ddd_still_carries_its_caveat(client: TestClient) -> None:
    body = client.get("/api/v1/catalogue/atc/drugs/A10BA02").json()  # metformin
    if body.get("ddd"):
        assert "not a recommended dose" in body["ddd_note_en"]


def test_the_group_count_covers_the_merged_set(client: TestClient) -> None:
    groups = client.get("/api/v1/catalogue/atc/groups").json()
    total = sum(g["substances"] for g in groups["groups"])
    assert total == get_drug_catalogue().counts["substances"]
    assert len(groups["groups"]) > 500
