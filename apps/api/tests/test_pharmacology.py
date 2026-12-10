"""Tests for pharmacology comparison.

The dangerous failure here is a comparison that reads as "these are basically
the same" because a wording difference was presented as a clinical one, or
because a blank row was read as agreement. The tests below check that
contraindication differences survive to the top, that interaction severity is
never averaged, and that unrecorded fields are named.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.knowledge import get_kb
from app.core.pharmacology import PharmacologyComparison, _comparison_key
from app.main import app

client = TestClient(app)
COMPARATOR = PharmacologyComparison(get_kb())


# ------------------------------------------------------ contraindications


def test_wording_differences_are_not_clinical_differences() -> None:
    """'Severe bradycardia' and 'severe bradycardia/AV block' must merge."""
    assert _comparison_key("Severe bradycardia or high-grade AV block without pacemaker") == _comparison_key(
        "Severe bradycardia/AV block"
    )


def test_a_genuine_contraindication_difference_survives() -> None:
    """Metoprolol lists severe asthma; bisoprolol does not. That is real."""
    result = COMPARATOR.compare("metoprolol", "bisoprolol")
    differences = result["contraindication_differences"]
    assert differences["has_differences"] is True
    assert any("asthma" in item.lower() for item in differences["only_a"])
    assert result["clinically_important"]


def test_original_text_is_preserved_not_the_normalised_key() -> None:
    displayed = COMPARATOR.compare("metoprolol", "bisoprolol")["contraindication_differences"][
        "shared"
    ]
    assert any("Cardiogenic shock" == item for item in displayed)


def test_contraindication_note_precedes_the_dosing_table() -> None:
    note = COMPARATOR.compare("metoprolol", "bisoprolol")["contraindication_differences"]["note_en"]
    assert "Read this before the dosing table" in note


# ----------------------------------------------------------- interactions


def test_interaction_severity_is_preserved_per_record() -> None:
    result = COMPARATOR.compare("warfarin", "apixaban")
    for bucket in ("only_a", "only_b"):
        for item in result["interaction_differences"][bucket]:
            assert item["severity"] in {"contraindicated", "major", "moderate", "minor"}


def test_no_averaged_severity_score_exists() -> None:
    """There must be no single number summarising interaction risk."""
    result = COMPARATOR.compare("warfarin", "apixaban")
    blob = repr(result["interaction_differences"]["counts"])
    assert set(result["interaction_differences"]["counts"]) == {"a", "b", "shared"}
    assert "risk_score" not in repr(result).lower()
    assert "severity" not in blob


def test_interactions_unique_to_one_drug_are_sorted_by_severity() -> None:
    bucket = COMPARATOR.compare("warfarin", "aspirin")["interaction_differences"]["only_a"]
    rank = {"contraindicated": 4, "major": 3, "moderate": 2, "minor": 1}
    severities = [rank.get(item["severity"], 0) for item in bucket]
    assert severities == sorted(severities, reverse=True)


# --------------------------------------------------------------- absence


def test_unrecorded_fields_are_listed_not_left_blank() -> None:
    result = COMPARATOR.compare("metoprolol", "bisoprolol")
    not_recorded = result["not_recorded"]
    assert "fields" in not_recorded
    if not_recorded["count"]:
        assert "not evidence that they are the same" in not_recorded["note_en"]
        assert not_recorded["note_fa"].strip()


def test_scalar_fields_report_whether_each_side_is_recorded() -> None:
    for entry in COMPARATOR.compare("metoprolol", "bisoprolol")["scalar_comparison"]:
        assert "recorded_a" in entry and "recorded_b" in entry


def test_same_drug_is_refused_rather_than_returned_as_identical() -> None:
    result = COMPARATOR.compare("metoprolol", "metoprolol")
    assert result["same_drug"] is True
    assert "same drug" in result["message_en"]


def test_comparison_never_recommends_a_drug() -> None:
    note = COMPARATOR.compare("metoprolol", "bisoprolol")["intended_use"]["en"]
    assert "does not recommend" in note
    assert "prescriber" in note or "replace the product label" in note


# --------------------------------------------------------------- classes


def test_class_members_share_a_class_code() -> None:
    result = COMPARATOR.class_members("anticoagulant")
    assert result["count"] >= 5
    assert "warfarin" in [member["slug"] for member in result["members"]]


def test_class_vocabulary_is_declared_internal() -> None:
    result = COMPARATOR.class_members("anticoagulant")
    assert "internal grouping" in result["note_en"]


# ------------------------------------------------------------------- HTTP


def test_compare_endpoint() -> None:
    response = client.get("/api/v1/pharmacology/compare", params={"a": "metoprolol", "b": "bisoprolol"})
    assert response.status_code == 200
    body = response.json()
    assert body["same_class"] is True
    assert body["contraindication_differences"]


def test_unknown_drug_is_404() -> None:
    response = client.get("/api/v1/pharmacology/compare", params={"a": "nope", "b": "metoprolol"})
    assert response.status_code == 404


def test_classes_endpoint_lists_groups() -> None:
    response = client.get("/api/v1/pharmacology/classes")
    assert response.status_code == 200
    body = response.json()
    assert body["total_classes"] >= 50
    assert body["classes"][0]["count"] >= body["classes"][-1]["count"]


def test_empty_class_is_404() -> None:
    assert client.get("/api/v1/pharmacology/classes/nonexistent").status_code == 404
