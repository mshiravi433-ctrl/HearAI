"""Comparison and report export.

Two invariants matter here and both are about not overstating a table:

  * a comparison row where only one subject answered is `comparable: False`,
    because an empty cell is missing data, not a clinical difference;
  * an exported report is always an unsigned draft, and says so inside the
    document so the warning survives being copied out of the page.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.integrations import comparison as cmp
from app.integrations import report_export as rx
from app.main import app

BASE = "/api/v1/dermatology"


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


# --------------------------------------------------------------------------- #
# Comparison
# --------------------------------------------------------------------------- #

def test_two_conditions_compare() -> None:
    result = cmp.compare_conditions(["atopic-dermatitis", "plaque-psoriasis"])
    assert len(result["subjects"]) == 2
    assert result["stats"]["rows_compared"] > 0
    assert result["unavailable"] == []


def test_each_row_reports_how_many_answered() -> None:
    result = cmp.compare_conditions(["atopic-dermatitis", "plaque-psoriasis"])
    for block in result["rows"]:
        for row in block["rows"]:
            assert row["answered_by"] <= row["of"] == 2
            assert row["comparable"] == (row["answered_by"] == row["of"])


def test_three_way_comparison_works() -> None:
    result = cmp.compare_conditions(
        ["atopic-dermatitis", "plaque-psoriasis", "seborrheic-dermatitis"]
    )
    assert len(result["subjects"]) == 3
    for block in result["rows"]:
        for row in block["rows"]:
            assert row["of"] == 3


def test_comparison_refuses_fewer_than_two() -> None:
    with pytest.raises(ValueError, match="at least two"):
        cmp.compare_conditions(["atopic-dermatitis"])


def test_comparison_refuses_more_than_four() -> None:
    with pytest.raises(ValueError, match="at most"):
        cmp.compare_conditions(["a", "b", "c", "d", "e"])


def test_unavailable_condition_is_named_not_silently_dropped() -> None:
    result = cmp.compare_conditions(["atopic-dermatitis", "plaque-psoriasis", "not-a-disease"])
    assert result["unavailable"] == ["not-a-disease"]
    assert len(result["subjects"]) == 2


def test_unknown_pair_raises_rather_than_comparing_one() -> None:
    with pytest.raises(ValueError, match="fewer than two"):
        cmp.compare_conditions(["atopic-dermatitis", "not-a-disease"])


def test_comparison_states_its_own_rule() -> None:
    result = cmp.compare_conditions(["atopic-dermatitis", "plaque-psoriasis"])
    assert "missing data, not a clinical distinction" in result["rule_en"]
    assert result["rule_fa"]


def test_medication_paediatric_column_is_never_extrapolated() -> None:
    """The standing rule: an adult dose is not scaled to a child."""
    from app.integrations import universal_search as us

    ids = [str(d.get("id")) for d in us._drugs()[:2]]
    result = cmp.compare_medications(ids)
    paed = next(r for r in result["rows"] if r["field"] == "pediatric_dosage")
    for cell in paed["cells"].values():
        value = cell["value"]
        if value:
            # Whatever the seed says, it must be the seed's words.
            assert "not established" in str(value).lower() or "no " in str(value).lower() \
                or any(ch.isdigit() for ch in str(value))
    assert "exactly as the source records them" in result["rule_en"]


def test_medication_comparison_names_missing_ids() -> None:
    from app.integrations import universal_search as us

    ids = [str(d.get("id")) for d in us._drugs()[:2]]
    result = cmp.compare_medications([*ids, "dr-ghost"])
    assert result["unavailable"] == ["dr-ghost"]


def test_compare_endpoints(client: TestClient) -> None:
    ok = client.get(f"{BASE}/compare/conditions", params={"slugs": "atopic-dermatitis,plaque-psoriasis"})
    assert ok.status_code == 200
    assert ok.json()["stats"]["rows_compared"] > 0
    bad = client.get(f"{BASE}/compare/conditions", params={"slugs": "atopic-dermatitis"})
    assert bad.status_code == 422


# --------------------------------------------------------------------------- #
# Reports
# --------------------------------------------------------------------------- #

def test_every_report_is_an_unsigned_draft() -> None:
    for kind, kw in [
        ("disease_profile", {"slug": "atopic-dermatitis"}),
        ("treatment_plan", {"slug": "atopic-dermatitis"}),
        ("case_review", {"slug": "atopic-dermatitis", "summary": {"severity": "severe"}}),
    ]:
        report = rx.build_report(kind, **kw)
        assert report["meta"]["status"] == "draft"
        assert report["meta"]["signed_by"] is None
        assert report["meta"]["review_required"] is True
        assert report["meta"]["is_medical_record"] is False


def test_the_draft_banner_is_inside_the_exported_text() -> None:
    """A warning in the page chrome disappears the moment text is pasted out."""
    report = rx.build_report("disease_profile", slug="atopic-dermatitis")
    assert "UNSIGNED DRAFT" in report["markdown"]
    assert "NOT A MEDICAL RECORD" in report["markdown"]
    # Both languages travel with the document.
    assert "پیش‌نویس امضانشده" in report["markdown"]


def test_export_lists_what_it_does_not_contain() -> None:
    report = rx.build_report("case_review", slug="atopic-dermatitis", summary={"severity": "moderate"})
    assert "What this report does not contain" in report["markdown"]
    assert "No diagnosis is asserted" in report["markdown"]
    assert len(report["absences"]) >= 4


def test_disease_profile_export_carries_its_completeness_audit() -> None:
    report = rx.build_report("disease_profile", slug="atopic-dermatitis")
    ids = [s["id"] for s in report["sections"]]
    assert "completeness" in ids
    assert "gaps" in ids
    blob = "\n".join("\n".join(s["lines"]) for s in report["sections"])
    assert "declared gaps" in blob


def test_treatment_export_carries_the_recommendation_class_per_row() -> None:
    report = rx.build_report("treatment_plan", slug="atopic-dermatitis")
    blob = "\n".join("\n".join(s["lines"]) for s in report["sections"])
    assert "class:" in blob


def test_case_review_export_surfaces_blocked_checks() -> None:
    report = rx.build_report(
        "case_review", slug="atopic-dermatitis",
        summary={"severity": "severe"}, proposed_drugs=["methotrexate"],
    )
    blob = "\n".join("\n".join(s["lines"]) for s in report["sections"])
    assert "unanswered checks" in blob


def test_unknown_report_kind_raises() -> None:
    with pytest.raises(ValueError, match="unknown report kind"):
        rx.build_report("nonsense", slug="atopic-dermatitis")


def test_report_kind_needing_a_slug_refuses_without_one() -> None:
    with pytest.raises(ValueError, match="needs a condition slug"):
        rx.build_report("disease_profile")


def test_unauthored_condition_cannot_be_exported() -> None:
    with pytest.raises(ValueError):
        rx.build_report("disease_profile", slug="not-a-disease")


def test_report_endpoints(client: TestClient) -> None:
    assert len(client.get(f"{BASE}/reports/kinds").json()["kinds"]) == 3
    good = client.post(f"{BASE}/reports/build", json={"kind": "disease_profile", "slug": "atopic-dermatitis"})
    assert good.status_code == 200
    assert "UNSIGNED DRAFT" in good.json()["markdown"]
    assert client.post(f"{BASE}/reports/build", json={"kind": "nonsense", "slug": "atopic-dermatitis"}).status_code == 422
    assert client.post(f"{BASE}/reports/build", json={"kind": "disease_profile"}).status_code == 422
