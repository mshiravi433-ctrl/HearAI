"""Safety layer: the property under test is that it never reassures falsely.

Every test here is written as "what would a clinician wrongly conclude?" rather
than "does the function return the right key". A green check must mean the check
ran; the only way to earn `clear` is to answer every question it asked.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.integrations import safety_layer as sl
from app.main import app

BASE = "/api/v1/dermatology"


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


CLEAN_ADULT = {
    "age_years": 34, "pregnancy": False, "lactation": False,
    "allergies": ["penicillin"], "renal_impairment": False, "hepatic_impairment": False,
}


# --------------------------------------------------------------------------- #
# The core policy
# --------------------------------------------------------------------------- #

def test_empty_summary_never_clears() -> None:
    result = sl.validate({})
    assert result["clear"] is False
    assert result["may_proceed_unqualified"] is False
    assert result["overall"] == "unverified"
    assert result["blocked"], "an unanswered check must be blocked, not passed"


def test_a_check_that_cannot_run_is_blocked_not_passed() -> None:
    result = sl.validate({"age_years": 40})
    assert "allergy" in result["blocked"]
    assert "allergy" not in result["passed"]
    for check in result["checks"]:
        if check["verdict"] == "blocked":
            assert check["needs"], "a blocked check must name the fact it needs"


def test_clear_requires_every_check_to_have_run() -> None:
    result = sl.validate(CLEAN_ADULT, proposed_drugs=["hydrocortisone"])
    assert result["checks_run"] == len(sl.checks()) == 8
    assert result["blocked"] == []
    assert result["flagged"] == []
    assert result["clear"] is True


def test_human_approval_is_always_required() -> None:
    for summary in ({}, CLEAN_ADULT):
        assert sl.validate(summary)["human_approval_required"] is True


# --------------------------------------------------------------------------- #
# Emergency
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("feature", ["mucosal_involvement", "skin_detachment", "blistering", "necrosis"])
def test_emergency_features_always_flag_and_outrank(feature: str) -> None:
    result = sl.validate({**CLEAN_ADULT, feature: True}, proposed_drugs=[])
    assert "high_risk_alert" in result["flagged"]
    assert "emergency_warning" in result["flagged"]
    assert result["overall"] == "emergency"


def test_emergency_outranks_a_contraindication() -> None:
    result = sl.validate(
        {**CLEAN_ADULT, "mucosal_involvement": True, "pregnancy": True},
        proposed_drugs=["methotrexate"],
    )
    assert "pregnancy_lactation" in result["flagged"]
    assert result["overall"] == "emergency"


# --------------------------------------------------------------------------- #
# Pregnancy / lactation
# --------------------------------------------------------------------------- #

def test_teratogen_in_pregnancy_is_contraindicated() -> None:
    result = sl.validate({"pregnancy": True, "age_years": 29}, proposed_drugs=["methotrexate"])
    finding = next(c for c in result["checks"] if c["check"] == "pregnancy_lactation")
    assert finding["verdict"] == "flag"
    assert finding["severity"] == "contraindicated"
    assert result["overall"] == "contraindicated"


def test_paediatric_patient_does_not_get_a_pregnancy_alert() -> None:
    result = sl.validate(
        {"age_years": 4, "pregnancy": False, "lactation": False},
        proposed_drugs=["hydrocortisone"],
    )
    finding = next(c for c in result["checks"] if c["check"] == "pregnancy_lactation")
    assert finding["verdict"] == "pass", finding["finding_en"]


def test_explicit_not_pregnant_is_not_a_flag() -> None:
    result = sl.validate(
        {"age_years": 31, "pregnancy": False, "lactation": False, "allergies": [],
         "renal_impairment": False, "hepatic_impairment": False},
        proposed_drugs=["doxycycline"],
    )
    finding = next(c for c in result["checks"] if c["check"] == "pregnancy_lactation")
    assert finding["verdict"] == "pass"


def test_lactation_is_assessed_separately_from_pregnancy() -> None:
    result = sl.validate(
        {"age_years": 30, "pregnancy": False, "lactation": True, "allergies": [],
         "renal_impairment": False, "hepatic_impairment": False},
        proposed_drugs=["azathioprine"],
    )
    finding = next(c for c in result["checks"] if c["check"] == "pregnancy_lactation")
    assert finding["verdict"] == "flag"
    assert "Breastfeeding" in finding["finding_en"]


def test_unknown_lactation_with_a_systemic_agent_is_blocked_not_passed() -> None:
    result = sl.validate(
        {"age_years": 31, "pregnancy": False, "allergies": [],
         "renal_impairment": False, "hepatic_impairment": False},
        proposed_drugs=["methotrexate"],
    )
    finding = next(c for c in result["checks"] if c["check"] == "pregnancy_lactation")
    assert finding["verdict"] == "blocked"
    assert "lactation" in finding["needs"]


# --------------------------------------------------------------------------- #
# Paediatric
# --------------------------------------------------------------------------- #

def test_child_with_systemic_agent_and_no_weight_is_blocked() -> None:
    result = sl.validate({"age_years": 4, "pregnancy": False, "lactation": False},
                         proposed_drugs=["methotrexate"])
    finding = next(c for c in result["checks"] if c["check"] == "paediatric_dose")
    assert finding["verdict"] == "blocked"
    assert "weight_kg" in finding["needs"]


def test_child_dose_is_never_extrapolated_from_an_adult_one() -> None:
    """With a weight, the layer still refuses to produce a dose itself."""
    result = sl.validate(
        {"age_years": 4, "weight_kg": 16, "pregnancy": False, "lactation": False},
        proposed_drugs=["methotrexate"],
    )
    finding = next(c for c in result["checks"] if c["check"] == "paediatric_dose")
    assert finding["verdict"] == "flag"
    assert "paediatric-specific source" in finding["because_en"]


def test_adult_does_not_enter_the_paediatric_gate() -> None:
    result = sl.validate({**CLEAN_ADULT}, proposed_drugs=["methotrexate"])
    finding = next(c for c in result["checks"] if c["check"] == "paediatric_dose")
    assert finding["verdict"] == "pass"


# --------------------------------------------------------------------------- #
# Allergy
# --------------------------------------------------------------------------- #

def test_direct_allergy_is_contraindicated() -> None:
    result = sl.validate({**CLEAN_ADULT, "allergies": ["doxycycline"]}, proposed_drugs=["doxycycline"])
    finding = next(c for c in result["checks"] if c["check"] == "allergy")
    assert finding["severity"] == "contraindicated"


def test_cross_reactivity_is_flagged_rather_than_cleared() -> None:
    result = sl.validate({**CLEAN_ADULT, "allergies": ["penicillin"]}, proposed_drugs=["cephalexin"])
    finding = next(c for c in result["checks"] if c["check"] == "allergy")
    assert finding["verdict"] == "flag"
    assert "cross-reactivity" in finding["finding_en"]


def test_unrelated_allergy_passes() -> None:
    result = sl.validate({**CLEAN_ADULT, "allergies": ["peanut"]}, proposed_drugs=["hydrocortisone"])
    finding = next(c for c in result["checks"] if c["check"] == "allergy")
    assert finding["verdict"] == "pass"


# --------------------------------------------------------------------------- #
# Organ function
# --------------------------------------------------------------------------- #

def test_renal_impairment_with_methotrexate_flags() -> None:
    result = sl.validate(
        {**CLEAN_ADULT, "renal_impairment": True}, proposed_drugs=["methotrexate"]
    )
    finding = next(c for c in result["checks"] if c["check"] == "renal_hepatic")
    assert finding["verdict"] == "flag"
    assert "no adjusted dose it can source" in finding["because_en"]


def test_hepatic_impairment_names_the_correct_organ() -> None:
    result = sl.validate(
        {**CLEAN_ADULT, "hepatic_impairment": True}, proposed_drugs=["terbinafine"]
    )
    finding = next(c for c in result["checks"] if c["check"] == "renal_hepatic")
    assert "Hepatic" in finding["finding_en"]


def test_organ_status_unknown_is_blocked() -> None:
    result = sl.validate({"age_years": 50, "pregnancy": False, "lactation": False, "allergies": []})
    finding = next(c for c in result["checks"] if c["check"] == "renal_hepatic")
    assert finding["verdict"] == "blocked"


# --------------------------------------------------------------------------- #
# Interactions
# --------------------------------------------------------------------------- #

def test_serious_pair_flags() -> None:
    result = sl.validate(CLEAN_ADULT, proposed_drugs=["warfarin", "ibuprofen"])
    finding = next(c for c in result["checks"] if c["check"] == "interactions")
    assert finding["verdict"] == "flag"
    assert finding["severity"] == "contraindicated"


def test_absent_drug_blocks_a_safety_claim() -> None:
    result = sl.validate(CLEAN_ADULT, proposed_drugs=["methotrexate", "ibuprofen"])
    finding = next(c for c in result["checks"] if c["check"] == "interactions")
    assert finding["verdict"] == "blocked"
    assert "methotrexate" in finding["finding_en"]
    assert "does not establish safety" in finding["finding_en"]


def test_single_agent_has_no_pair_to_check() -> None:
    result = sl.validate(CLEAN_ADULT, proposed_drugs=["hydrocortisone"])
    finding = next(c for c in result["checks"] if c["check"] == "interactions")
    assert finding["verdict"] == "pass"


# --------------------------------------------------------------------------- #
# Stewardship
# --------------------------------------------------------------------------- #

def test_antimicrobial_without_confirmation_flags() -> None:
    result = sl.validate(
        {**CLEAN_ADULT, "microbiology_confirmed": False}, proposed_drugs=["terbinafine"]
    )
    finding = next(c for c in result["checks"] if c["check"] == "antimicrobial_stewardship")
    assert finding["verdict"] == "flag"


def test_antimicrobial_basis_unknown_is_blocked() -> None:
    result = sl.validate(CLEAN_ADULT, proposed_drugs=["terbinafine"])
    finding = next(c for c in result["checks"] if c["check"] == "antimicrobial_stewardship")
    assert finding["verdict"] == "blocked"
    assert "microbiology_confirmed" in finding["needs"]


# --------------------------------------------------------------------------- #
# API surface
# --------------------------------------------------------------------------- #

def test_safety_checks_are_exported_for_the_ui(client: TestClient) -> None:
    body = client.get(f"{BASE}/safety/checks").json()
    assert len(body["checks"]) == 8
    assert [c["id"] for c in body["checks"]] == sl.CHECK_IDS
    for check in body["checks"]:
        assert check["en"] and check["fa"] and check["what_en"] and check["what_fa"]


def test_validate_endpoint_matches_the_module(client: TestClient) -> None:
    payload = {"summary": {"age_years": 40, "mucosal_involvement": True}, "proposed_drugs": []}
    body = client.post(f"{BASE}/safety/validate", json=payload).json()
    assert body["overall"] == "emergency"
    assert body["may_proceed_unqualified"] is False


def test_validate_decision_reports_both_without_merging(client: TestClient) -> None:
    body = client.post(
        f"{BASE}/safety/validate-decision",
        json={"severity": "severe", "mucosal_involvement": True, "age_years": 40},
    ).json()
    assert "decision" in body and "safety" in body
    assert body["combination_note_en"]
    # The decision engine fired an emergency rule while the safety layer blocked
    # checks for missing facts; both are visible and neither hides the other.
    assert body["safety"]["blocked"]
    assert any(r["rule"] == "SAFETY-001" for r in body["decision"]["recommendations"])
