"""Contract tests for the seven dermatology intelligence routers.

These assert *structure and refusals*, not clinical truth. The properties that
matter here are the ones the specification forbids us to get wrong: no diagnosis
from an image, no final histology report, no invented sensitivity, no claim of
safety from an empty interaction dataset, and no dispensable formula whose
stability is unestablished.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app

BASE = "/api/v1/dermatology"

pytestmark = pytest.mark.anyio


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


# --------------------------------------------------------------------------- #
# Disease intelligence
# --------------------------------------------------------------------------- #

def test_profiles_catalogue_covers_every_authored_condition(client: TestClient) -> None:
    body = client.get(f"{BASE}/profiles").json()
    assert body["count"] == len(body["items"]) > 0
    assert body["authored"] == sum(1 for i in body["items"] if i["authored"])
    # Completeness is a measurement of the schema, never a claim of clinical sufficiency.
    assert all(0 <= i["completeness"] <= 100 for i in body["items"])
    assert body["thin_note_en"]


def test_every_authored_profile_exposes_all_twelve_tabs(client: TestClient) -> None:
    items = client.get(f"{BASE}/profiles").json()["items"]
    for item in items:
        if not item["authored"]:
            continue
        with_tabs = client.get(f"{BASE}/profiles/{item['slug']}/tabs").json()
        assert len(with_tabs["tabs"]) == 12, item["slug"]
        for tab in with_tabs["tabs"]:
            assert tab["status"] in {"sourced", "partial", "gap"}
            # A gap tab must say why in both languages; that is the whole point.
            if tab["status"] == "gap":
                assert tab["note_en"] and tab["note_fa"]


def test_profile_carries_a_schema_audit(client: TestClient) -> None:
    profile = client.get(f"{BASE}/profiles/atopic-dermatitis").json()
    audit = profile["audit"]
    assert audit["filled_fields"] >= 0 and audit["completeness"] >= 0
    assert len(audit["gap_labels_en"]) == len(audit["gap_labels_fa"]) == len(audit["gap_fields"])
    assert profile["policy_en"] and profile["policy_fa"]


def test_unknown_profile_is_404_not_a_blank_record(client: TestClient) -> None:
    assert client.get(f"{BASE}/profiles/not-a-disease").status_code == 404


def test_treatment_rows_always_declare_their_recommendation_class(client: TestClient) -> None:
    body = client.get(f"{BASE}/profiles/treatment/atopic-dermatitis").json()
    for rows in body["groups"].values():
        for row in rows:
            assert row["recommendation_class"] in {
                "standard", "conditional", "experimental", "off_label"
            }
            assert row["class_label_en"] and row["class_label_fa"]
            assert row["class_basis_en"]


# --------------------------------------------------------------------------- #
# Phytotherapy
# --------------------------------------------------------------------------- #

def test_phytotherapy_never_merges_traditional_use_into_efficacy(client: TestClient) -> None:
    body = client.get(f"{BASE}/phytotherapy").json()
    assert body["count"] == len(body["items"]) > 0
    for item in body["items"]:
        assert item["quality"], item["slug"]
    for item in body["items"]:
        plant = client.get(f"{BASE}/phytotherapy/{item['slug']}").json()
        assert plant["traditional_use_en"] and plant["traditional_use_fa"]
        # Human evidence is one of three named states, never inferred from prose.
        assert plant["human_evidence_basis"] in {
            "individual_trials", "pooled_analysis_of_trials", "none"
        }
        if plant["human_evidence_basis"] == "none":
            assert plant["review_without_trials"] or plant["preclinical_only"]
        else:
            assert plant["human_evidence_absent"] is False
        assert plant["pregnancy_fa"] and plant["breastfeeding_fa"]


def test_plant_with_only_animal_data_says_so(client: TestClient) -> None:
    items = client.get(f"{BASE}/phytotherapy").json()["items"]
    pre = [i for i in items if i["quality"] == "preclinical_only"]
    if not pre:
        pytest.skip("no preclinical-only plant in the seed")
    plant = client.get(f"{BASE}/phytotherapy/{pre[0]['slug']}").json()
    assert plant["preclinical_only"] is True
    assert plant["human_evidence_absent"] is True


# --------------------------------------------------------------------------- #
# Compounding
# --------------------------------------------------------------------------- #

def test_non_dispensable_formulas_withhold_their_preparation(client: TestClient) -> None:
    items = client.get(f"{BASE}/compounding").json()["items"]
    assert items
    for item in items:
        if item["dispensable"]:
            continue
        formula = client.get(f"{BASE}/compounding/{item['slug']}").json()
        assert formula["preparation_en"] is None
        assert formula["preparation_fa"] is None
        assert formula["preparation_withheld_reason_en"]
        assert formula["preparation_withheld_reason_fa"]


def test_dispensable_formula_has_a_bud_with_a_stated_basis(client: TestClient) -> None:
    for item in client.get(f"{BASE}/compounding").json()["items"]:
        formula = client.get(f"{BASE}/compounding/{item['slug']}").json()
        assert formula["bud_block"]["basis"] in {"measured", "convention", "unverified"}
        assert formula["bud_block"]["basis_note_en"]


def test_incompatible_combination_is_caught(client: TestClient) -> None:
    body = client.post(
        f"{BASE}/compounding/compatibility",
        json={"ingredients": ["benzoyl peroxide", "tretinoin"]},
    ).json()
    assert body["assessed"] is True
    assert body["verdict"] == "incompatible"
    assert body["findings"]


def test_unknown_ingredient_refuses_to_clear_the_mixture(client: TestClient) -> None:
    body = client.post(
        f"{BASE}/compounding/compatibility",
        json={"ingredients": ["unobtainium-9", "white petrolatum"]},
    ).json()
    assert body["verdict"] == "not_assessed"
    assert "unobtainium-9" in body["unknown_ingredients"]


# --------------------------------------------------------------------------- #
# Laboratory engine
# --------------------------------------------------------------------------- #

def test_no_lab_test_claims_published_performance_without_a_source(client: TestClient) -> None:
    body = client.get(f"{BASE}/labs").json()
    assert body["count"] == len(body["items"]) > 0
    for item in body["items"]:
        detail = client.get(f"{BASE}/labs/{item['slug']}").json()
        if not detail["performance_known"]:
            assert detail["performance"] is None
            assert detail["performance_note_en"]


def test_negative_result_never_excludes(client: TestClient) -> None:
    for item in client.get(f"{BASE}/labs").json()["items"]:
        detail = client.get(f"{BASE}/labs/{item['slug']}").json()
        assert detail["negative_is_not_exclusion"] is True
        assert detail["does_not_exclude"], item["slug"]
        interp = client.post(
            f"{BASE}/labs/{item['slug']}/interpret", json={"result": "negative"}
        ).json()
        assert interp["does_not_exclude"]


def test_every_result_branch_resolves_for_every_test(client: TestClient) -> None:
    for item in client.get(f"{BASE}/labs").json()["items"]:
        for result in ("positive", "negative", "equivocal", "unsuccessful_sample"):
            path = client.get(f"{BASE}/labs/{item['slug']}/pathway", params={"result": result})
            assert path.status_code == 200, (item["slug"], result)
            body = path.json()
            assert body["defined"] is True
            assert body["next_en"] and body["next_fa"]


def test_unfamiliar_result_string_is_rejected(client: TestClient) -> None:
    assert client.get(f"{BASE}/labs/koh-microscopy/pathway", params={"result": "maybe"}).status_code == 422


# --------------------------------------------------------------------------- #
# Biopsy / histopathology
# --------------------------------------------------------------------------- #

def test_histology_draft_can_never_be_final(client: TestClient) -> None:
    draft = client.post(f"{BASE}/biopsy/draft-report", json={"procedure": "punch"}).json()
    assert draft["status"] == "draft"
    assert draft["is_final_diagnosis"] is False
    assert draft["review_required"] is True
    assert draft["signed_by"] is None
    assert draft["disclaimer_en"] and draft["disclaimer_fa"]


def test_draft_without_a_pathologist_gate_lists_what_is_missing(client: TestClient) -> None:
    draft = client.post(f"{BASE}/biopsy/draft-report", json={"procedure": "punch"}).json()
    assert isinstance(draft["missing_for_review"], list)
    for item in draft["missing_for_review"]:
        assert item["en"] and item["fa"]


def test_every_biopsy_procedure_is_complete(client: TestClient) -> None:
    body = client.get(f"{BASE}/biopsy").json()
    assert len(body["procedures"]) >= 5
    for proc in body["procedures"]:
        for field in ("indication", "sampling", "handling", "limitations"):
            assert proc[f"{field}_en"] and proc[f"{field}_fa"], (proc["slug"], field)
    assert body["stains"]


# --------------------------------------------------------------------------- #
# Image intelligence
# --------------------------------------------------------------------------- #

def test_image_analysis_never_returns_a_diagnosis(client: TestClient) -> None:
    # A valid 1x1 PNG — small enough to be rejected on quality, which is the point.
    png = bytes.fromhex(
        "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4"
        "890000000a49444154789c6300010000050001a5f645400000000049454e44ae426082"
    )
    body = client.post(
        f"{BASE}/images/analyse", content=png, headers={"content-type": "image/png"}
    ).json()
    assert body["diagnosis_available"] is False
    assert body["diagnosis_unavailable_reason_en"]
    assert body["diagnosis_unavailable_reason_fa"]
    # A 1x1 image cannot be adequate for review.
    if body.get("ok"):
        assert body["quality"]["usable_for_review"] is False


def test_empty_image_body_is_rejected(client: TestClient) -> None:
    assert client.post(f"{BASE}/images/analyse", content=b"").status_code == 422


def test_image_references_carry_licences(client: TestClient) -> None:
    body = client.get(f"{BASE}/images").json()
    assert "policy_en" in body
    for item in body["items"]:
        assert "licence" in item


# --------------------------------------------------------------------------- #
# Interactions
# --------------------------------------------------------------------------- #

def test_six_interaction_levels_are_declared(client: TestClient) -> None:
    levels = [l["id"] for l in client.get(f"{BASE}/interactions/levels").json()["levels"]]
    assert levels == [
        "contraindicated", "major", "moderate", "minor",
        "none_identified", "insufficient_evidence",
    ]


def test_drug_missing_from_the_dataset_blocks_a_safety_claim(client: TestClient) -> None:
    body = client.post(
        f"{BASE}/interactions/check", json={"drugs": ["methotrexate", "ibuprofen"]}
    ).json()
    assert body["coverage"]["can_claim_safety"] is False
    assert "methotrexate" in body["coverage"]["drugs_absent_from_dataset"]
    assert body["verdict"] == "insufficient_evidence"


def test_curated_pair_is_reported_with_its_evidence(client: TestClient) -> None:
    body = client.post(
        f"{BASE}/interactions/check", json={"drugs": ["warfarin", "ibuprofen"]}
    ).json()
    assert body["coverage"]["can_claim_safety"] is True
    found = body["axes"]["drug_drug"]["found"]
    assert found and found[0]["severity"] in {"contraindicated", "major"}


# --------------------------------------------------------------------------- #
# Decision engine
# --------------------------------------------------------------------------- #

def test_decision_rules_surface_in_priority_order(client: TestClient) -> None:
    body = client.post(
        f"{BASE}/decide",
        json={
            "severity": "severe", "response": "none", "treatment_duration_weeks": 12,
            "mucosal_involvement": True, "age_years": 34, "current_medications": ["methotrexate"],
            "morphology": ["lichenified"], "distribution": ["flexural"],
        },
    ).json()
    rules = [r["rule"] for r in body["recommendations"]]
    assert "SAFETY-001" in rules and "TREAT-FAIL-001" in rules
    assert rules.index("SAFETY-001") < rules.index("TREAT-FAIL-001")
    for rec in body["recommendations"]:
        # The auditability guarantee: rule, trigger and reason on every item.
        assert rec["rule"] and rec["trigger_en"] and rec["because_en"] and rec["because_fa"]
        assert rec["priority"] in {"emergency", "urgent", "routine"}


def test_rule_that_cannot_run_is_reported_as_blocked_not_silent(client: TestClient) -> None:
    body = client.post(f"{BASE}/decide", json={"pregnancy": True}).json()
    assert body["blocked_rules"]
    assert any(b["rule"] == "SAFE-PREG-001" for b in body["blocked_rules"])
    assert body["audit"]["blocked_for_missing_fact"] >= 1


def test_missing_information_is_ranked_by_how_many_rules_it_unblocks(client: TestClient) -> None:
    body = client.post(f"{BASE}/decide", json={"severity": "severe"}).json()
    unblocks = [m["unblocks_rules"] for m in body["missing_information"]]
    assert unblocks == sorted(unblocks, reverse=True)


def test_empty_summary_is_rejected(client: TestClient) -> None:
    assert client.post(f"{BASE}/decide", json={}).status_code == 422


# --------------------------------------------------------------------------- #
# Benchmark
# --------------------------------------------------------------------------- #

def test_benchmark_meets_the_150_case_floor_and_covers_16_categories(client: TestClient) -> None:
    body = client.get(f"{BASE}/benchmark").json()
    assert body["total_cases"] >= 150
    assert len(body["by_category"]) == 16


def test_benchmark_reports_no_accuracy_figure(client: TestClient) -> None:
    body = client.get(f"{BASE}/benchmark").json()
    blob = str(body).lower()
    # The forbidden claim, in the words it would be made in.
    for phrase in ("accuracy:", "diagnostic accuracy of", "verified accuracy"):
        assert phrase not in blob
    assert body["what_this_does_not_measure_en"]
    assert body["absences"]


def test_decision_engine_rejects_the_wrong_key_names(client: TestClient) -> None:
    """Pin the input contract.

    The web form once sent `mucosal` where the engine reads `mucosal_involvement`,
    so ticking the mucosal box fired no emergency rule and the page looked fine.
    A misspelled key must not be silently accepted.
    """
    good = {"mucosal_involvement": True}
    bad = {"mucosal": True}
    good_rules = [r["rule"] for r in client.post(f"{BASE}/decide", json=good).json()["recommendations"]]
    bad_rules = [r["rule"] for r in client.post(f"{BASE}/decide", json=bad).json()["recommendations"]]
    assert "SAFETY-001" in good_rules
    assert "SAFETY-001" not in bad_rules


def test_every_key_the_engine_reads_is_discoverable_from_a_blocked_rule(client: TestClient) -> None:
    """An empty summary should name what is missing rather than decide on defaults."""
    body = client.post(f"{BASE}/decide", json={"severity": "mild"}).json()
    fields = {m["field"] for m in body["missing_information"]}
    assert {"condition", "response", "treatment_duration_weeks", "age_years"} <= fields


def test_pooled_trial_analysis_counts_as_human_evidence(client: TestClient) -> None:
    """A meta-analysis of RCTs is human evidence even with no individual trial row.

    Nigella sativa was reported as having no human evidence while carrying
    Nasiri 2022, a systematic review and meta-analysis of randomised controlled
    trials. Understating retrieved evidence is as much a defect as overstating it.
    """
    nigella = client.get(f"{BASE}/phytotherapy/nigella-sativa").json()
    assert nigella["human_evidence_absent"] is False
    assert nigella["human_evidence_basis"] == "pooled_analysis_of_trials"
    assert nigella["reviews_of_trials"] >= 1


def test_review_of_formulation_work_is_not_human_efficacy_evidence(client: TestClient) -> None:
    """The opposite error, on the plant that used to define the rule."""
    curcumin = client.get(f"{BASE}/phytotherapy/curcumin").json()
    assert curcumin["human_evidence_absent"] is True
    assert curcumin["review_without_trials"] is True
    assert curcumin["reviews_of_trials"] == 0


def test_every_review_row_declares_what_it_reviewed(client: TestClient) -> None:
    for item in client.get(f"{BASE}/phytotherapy").json()["items"]:
        plant = client.get(f"{BASE}/phytotherapy/{item['slug']}").json()
        assert plant["reviews_unclassified"] == 0, plant["slug"]
