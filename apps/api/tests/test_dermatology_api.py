"""Tests for the dermatology HTTP layer and the case solver.

The theme throughout: the system must never let a gap read as a finding. Each
test below pins one place where an absence could be mistaken for a negative.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.integrations.case_solver import solve
from app.main import app

client = TestClient(app)
BASE = "/api/v1/dermatology"


# --------------------------------------------------------------------------- #
# Disease intelligence
# --------------------------------------------------------------------------- #

def test_every_vertical_condition_is_listed_even_without_a_deep_dive():
    r = client.get(f"{BASE}/diseases")
    assert r.status_code == 200
    slugs = {i["slug"] for i in r.json()["items"]}
    assert slugs == {
        "atopic-dermatitis", "allergic-contact-dermatitis", "irritant-contact-dermatitis",
        "seborrheic-dermatitis", "nummular-eczema", "dyshidrotic-eczema",
        "drug-induced-dermatitis", "plaque-psoriasis",
    }


def test_disease_detail_carries_its_images_and_provenance():
    r = client.get(f"{BASE}/diseases/atopic-dermatitis")
    body = r.json()
    assert r.status_code == 200
    assert body["deep"] is not None
    assert body["provenance"]["deep_version"]
    for img in body["images"]:
        assert img.get("licence")
        assert img.get("source_url")


def test_unknown_condition_is_404_not_empty():
    assert client.get(f"{BASE}/diseases/melanoma").status_code == 404


# --------------------------------------------------------------------------- #
# Treatment: uncovered lines are named, not invented
# --------------------------------------------------------------------------- #

def test_treatment_reports_uncovered_lines_explicitly():
    body = client.get(f"{BASE}/treatment/atopic-dermatitis").json()
    assert "surgical" in body["not_covered"], (
        "atopic dermatitis has no sourced surgical protocol; the API must say so "
        "rather than leave the group silently empty"
    )
    total = sum(body["coverage"].values())
    assert total == len([r for g in body["groups"].values() for r in g])


def test_psoriasis_has_a_phototherapy_row_and_atopic_dermatitis_does_not():
    ps = client.get(f"{BASE}/treatment/plaque-psoriasis").json()
    ad = client.get(f"{BASE}/treatment/atopic-dermatitis").json()
    assert ps["coverage"]["phototherapy"] >= 1
    assert ad["coverage"]["phototherapy"] == 0
    assert "phototherapy" in ad["not_covered"]


def test_every_treatment_row_keeps_its_own_source():
    body = client.get(f"{BASE}/treatment/plaque-psoriasis").json()
    rows = [r for g in body["groups"].values() for r in g]
    assert rows
    for row in rows:
        assert row.get("source_url"), "a claim without a source URL cannot be rendered"


# --------------------------------------------------------------------------- #
# Sources
# --------------------------------------------------------------------------- #

def test_source_endpoint_counts_match_the_registry():
    """Counts are derived from the registry file, not pinned to a literal.

    This test used to assert 25 and the date 2026-12-14. Both are facts about the
    registry, not about the endpoint, so every audit that added a source broke a
    test that was not actually checking anything. It now reads the same file the
    endpoint reads and checks the arithmetic, which is the real invariant.
    """
    import json
    from pathlib import Path

    registry = json.loads(
        (Path(__file__).resolve().parents[3] / "data" / "seed" / "source-registry.json")
        .read_text(encoding="utf-8")
    )
    expected = len(registry["sources"])
    body = client.get(f"{BASE}/sources").json()
    assert body["version"] == registry["verified_on"]
    assert len(body["sources"]) == expected
    assert sum(body["counts"].values()) == expected
    for status, ids in body["by_status"].items():
        assert body["counts"][status] == len(ids)


def test_iranian_regulators_are_reported_unreachable_not_missing():
    body = client.get(f"{BASE}/sources").json()
    by_id = {s["id"]: s for s in body["sources"]}
    for sid in ("iran_fda", "iran_irc", "iran_nfi"):
        assert by_id[sid]["status"] == "blocked_egress"
        assert by_id[sid]["caveats_en"]


def test_cochrane_is_licence_gated_not_faked():
    body = client.get(f"{BASE}/sources").json()
    by_id = {s["id"]: s for s in body["sources"]}
    assert by_id["cochrane"]["status"] == "requires_licence"


# --------------------------------------------------------------------------- #
# Research: an outage must not look like "nothing published"
# --------------------------------------------------------------------------- #

def test_research_failure_returns_no_papers_plus_a_reason(monkeypatch):
    from app.integrations import connectors as cx

    class Failing:
        ok = False
        data = None
        def as_dict(self):
            return {"ok": False, "error": "simulated outage"}

    monkeypatch.setattr(cx, "europepmc_search", lambda *a, **k: Failing())
    body = client.get(f"{BASE}/research", params={"q": "dupilumab"}).json()
    assert body["ok"] is False
    assert body["papers"] == []
    assert "would read as" in body["error_en"]


def test_trials_always_carry_the_unproven_warning():
    body = client.get(f"{BASE}/trials", params={"condition": "psoriasis"}).json()
    assert "not evidence of efficacy" in body["warning_en"]


# --------------------------------------------------------------------------- #
# Case solver
# --------------------------------------------------------------------------- #

def test_solver_never_claims_calibration():
    r = solve({"morphology": ["scaly"], "distribution": ["extensor"]})
    assert r["calibration"] == "none"
    for d in r["differential"]:
        assert "not calibrated" in d["confidence"]


def test_solver_ranks_drug_eruption_when_a_new_drug_and_wide_spread_rash():
    r = solve({
        "morphology": ["scaly", "papular"],
        "distribution": ["generalised"],
        "history_en": "started allopurinol 8 days ago, fever",
        "duration_weeks": 1,
    })
    assert r["differential"][0]["slug"] == "drug-induced-dermatitis"
    assert {f["flag"] for f in r["red_flags"]} >= {"fever_systemic"}


def test_mucosal_involvement_outranks_the_differential_as_a_red_flag():
    r = solve({"morphology": ["papular"], "history_en": "mouth ulcers and lip crusting"})
    flags = {f["flag"] for f in r["red_flags"]}
    assert "mucosal_involvement" in flags
    assert "red flags" in r["recommended_next_steps"][0]["step_en"].lower()


def test_solver_reports_missing_information_instead_of_guessing():
    r = solve({"history_en": "itchy"})
    fields = {m["en"] for m in r["missing_information"]}
    assert {"Lesion morphology", "Distribution and body sites", "Duration in weeks"} <= fields


def test_flexural_distribution_favours_atopic_over_psoriasis():
    atopic = solve({"morphology": ["lichenified"], "distribution": ["flexural"]})
    psor = solve({"morphology": ["scaly"], "distribution": ["extensor"]})
    assert atopic["differential"][0]["slug"] == "atopic-dermatitis"
    assert psor["differential"][0]["slug"] == "plaque-psoriasis"


def test_interaction_check_flags_a_real_contraindication():
    r = solve({"morphology": ["scaly"], "current_medications": ["warfarin", "ibuprofen"]})
    assert r["interactions"]["checked"] is True
    assert r["interactions"]["max_severity"] == "contraindicated"
    assert r["interaction_caveat_en"] is None


def test_uncovered_drugs_produce_a_coverage_caveat_not_a_clean_bill():
    """The dataset holds no dermatology drug, so methotrexate + ibuprofen — a real
    interaction — must come back with a coverage warning, not 'no interactions'."""
    r = solve({"morphology": ["scaly"], "current_medications": ["methotrexate", "ibuprofen"]})
    assert r["interactions"]["checked"] is True
    assert r["interactions"]["max_severity"] is None
    assert "methotrexate" in r["interactions"]["drugs_without_any_curated_pair"]
    assert r["interactions"]["partial_coverage"] is True
    assert "not about the patient" in r["interaction_caveat_en"]


def test_case_post_endpoint_rejects_an_empty_body():
    assert client.post(f"{BASE}/case", json={}).status_code == 422


def test_case_post_endpoint_returns_the_full_envelope():
    body = client.post(f"{BASE}/case", json={
        "morphology": ["scaly"], "distribution": ["extensor"], "duration_weeks": 12,
    }).json()
    for key in ("differential", "missing_information", "red_flags", "interactions",
                "recommended_next_steps", "disclaimer_en", "disclaimer_fa"):
        assert key in body


def test_solver_disclaimer_says_no_image_was_interpreted():
    body = client.post(f"{BASE}/case", json={"morphology": ["scaly"]}).json()
    assert "No photograph was interpreted" in body["disclaimer_en"]
