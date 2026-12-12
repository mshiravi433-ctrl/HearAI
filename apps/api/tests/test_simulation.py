"""Tests for the simulation lab.

The thing under test is restraint. A feature called a simulation lab is where a
platform is most tempted to invent an outcome curve, so these tests check that
no outcome is ever produced and that the educational label travels with every
response.
"""

from __future__ import annotations

import re

from fastapi.testclient import TestClient

from app.core.knowledge import get_kb
from app.core.knowledge_graph import get_graph
from app.core.simulation import SimulationLab
from app.main import app

client = TestClient(app)
LAB = SimulationLab(get_kb(), get_graph())


def test_every_scenario_carries_the_educational_label() -> None:
    for entry in LAB.catalogue()["scenarios"]:
        if not entry["has_scenario"]:
            continue
        result = LAB.scenario(entry["slug"])
        assert result["label"]["kind"] == "educational"
        assert "does not predict any outcome" in result["label"]["en"]
        assert result["label"]["fa"].strip()


def test_no_outcome_estimate_appears_anywhere() -> None:
    """No mortality percentage, no predicted EF, no length of stay."""
    result = LAB.scenario("hfref")
    blob = repr(result).lower()
    forbidden = [
        r"predicted (ef|ejection fraction)",
        r"mortality (reduction|of) \d",
        r"\d+% (reduction|improvement)",
        r"length of stay",
        r"lives saved",
    ]
    for pattern in forbidden:
        assert re.search(pattern, blob) is None, f"scenario contains '{pattern}'"


def test_exploration_states_that_no_patient_changed() -> None:
    result = LAB.explore("hfref", ["dc:sglt2i"])
    assert result["withheld"]["count"] == 1
    assert "there is no patient" in result["withheld"]["note_en"]
    assert "no_outcome_prediction" in result


def test_withholding_a_class_removes_only_that_class() -> None:
    base = LAB.scenario("hfref")
    explored = LAB.explore("hfref", ["dc:sglt2i"])
    assert len(explored["treatment_classes"]) == len(base["treatment_classes"]) - 1
    assert all(c["id"] != "dc:sglt2i" for c in explored["treatment_classes"])


def test_scenario_reports_graph_gaps_not_silence() -> None:
    """A disease with no recorded treatment must say so rather than look empty."""
    for entry in LAB.catalogue()["scenarios"]:
        if entry["has_scenario"]:
            continue
        scenario = LAB.scenario(entry["slug"])
        assert scenario["gaps"], f"{entry['slug']} has no treatment and no stated gap"
        assert "not evidence that no treatment exists" in scenario["gaps"][0]


def test_treatment_classes_carry_tiers_and_sources() -> None:
    for item in LAB.scenario("hfref")["treatment_classes"]:
        assert item["tier"] in {"established", "supported", "emerging", "uncertain"}
        assert isinstance(item["evidence"], list)


def test_unknown_disease_raises() -> None:
    try:
        LAB.scenario("not-a-disease")
    except KeyError:
        return
    raise AssertionError("unknown disease should raise KeyError")


def test_catalogue_is_scoped_to_diseases() -> None:
    catalogue = LAB.catalogue()
    # The simulation catalogue covers the diseases that have a scenario defined.
    # Asserting equality with the disease count encoded "16 diseases"; the count
    # changes as the knowledge base grows, so the invariant is that every
    # scenario names a real disease and none are invented.
    disease_slugs = {d["slug"] for d in get_kb().diseases}
    assert catalogue["count"] == len(catalogue["scenarios"])
    assert all(entry["slug"] for entry in catalogue["scenarios"])
    assert all(entry["slug"] in disease_slugs for entry in catalogue["scenarios"]), (
        "a simulation scenario names a disease that does not exist"
    )


def test_endpoints() -> None:
    assert client.get("/api/v1/simulation/scenarios").status_code == 200
    assert client.get("/api/v1/simulation/scenarios/hfref").status_code == 200
    assert client.get("/api/v1/simulation/scenarios/nope").status_code == 404

    explored = client.get("/api/v1/simulation/scenarios/hfref/explore", params={"withhold": ["dc:sglt2i"]})
    assert explored.status_code == 200
    assert explored.json()["no_outcome_prediction"]["en"]
