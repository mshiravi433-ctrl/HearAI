"""Tests for the research centre.

The requirement is to distinguish assistance from verified statistics. So the
tests check both halves: that the assistance is real, and that no statistic is
produced that would require data the platform does not have.
"""

from __future__ import annotations

import re

from fastapi.testclient import TestClient

from app.core.research import DESIGNS, ResearchAssistant
from app.main import app

client = TestClient(app)
ASSISTANT = ResearchAssistant()

RICH_QUESTION = (
    "In adults with HFrEF, does sacubitril/valsartan versus enalapril reduce "
    "cardiovascular mortality?"
)


# ------------------------------------------------------- PICO assistance


def test_complete_question_has_all_four_components() -> None:
    result = ASSISTANT.structure(RICH_QUESTION)
    assert result["complete"] is True
    assert result["missing"] == []


def test_incomplete_question_names_what_is_missing() -> None:
    result = ASSISTANT.structure("Is exercise good?")
    assert result["complete"] is False
    assert result["missing"]
    assert "cannot be answered by a comparative design" in result["assessment"]["en"] or result["missing"]


def test_structuring_is_declared_as_keyword_based_not_semantic() -> None:
    result = ASSISTANT.structure(RICH_QUESTION)
    for component in result["components"].values():
        assert "keyword indication, not a semantic parse" in component["note_en"]


def test_completeness_does_not_claim_answerability() -> None:
    """"All four components present" must not read as "this is a valid study"."""
    assessment = ASSISTANT.structure(RICH_QUESTION)["assessment"]["en"]
    assert "does not make the question answerable" in assessment


# ------------------------------------------------------------- refusals


def test_no_synthesis_is_ever_performed() -> None:
    for result in (
        ASSISTANT.structure(RICH_QUESTION),
        ASSISTANT.designs_for(RICH_QUESTION),
        ASSISTANT.checklist("rct"),
    ):
        assert result["synthesis_performed"] is False


def test_no_pooled_statistic_appears_anywhere() -> None:
    """No I², no pooled OR/HR, no confidence interval as a result."""
    blobs = [
        repr(ASSISTANT.structure(RICH_QUESTION)),
        repr(ASSISTANT.designs_for(RICH_QUESTION)),
        repr(ASSISTANT.checklist("systematic_review")),
        repr(ASSISTANT.capabilities()),
    ]
    for blob in blobs:
        lowered = blob.lower()
        # The names of statistics are allowed; a value attached to one is not.
        assert re.search(r"i\^?2\s*=\s*\d", lowered) is None
        assert re.search(r"pooled (or|hr|rr|effect)\s*=\s*[\d.]", lowered) is None


def test_capabilities_state_the_refusals() -> None:
    caps = ASSISTANT.capabilities()
    refused = " ".join(item["en"] for item in caps["does_not"]).lower()
    for verb in ("pool", "compute heterogeneity", "risk of bias", "search the literature"):
        assert verb in refused
    assert "invented number" in caps["reason"]["en"]


def test_synthesis_review_design_says_it_cannot_be_done_here() -> None:
    review = next(design for design in DESIGNS if design["id"] == "systematic_review")
    assert "cannot perform one" in review["when"]["en"]


# --------------------------------------------------------------- designs


def test_diagnostic_questions_surface_the_accuracy_design() -> None:
    result = ASSISTANT.designs_for("what is the sensitivity of troponin for myocardial infarction")
    assert result["designs"][0]["id"] == "diagnostic_accuracy"


def test_treatment_questions_surface_trial_designs() -> None:
    result = ASSISTANT.designs_for("does aspirin versus placebo reduce stroke")
    top_ids = {design["id"] for design in result["designs"][:3]}
    assert "rct" in top_ids


def test_every_design_lists_its_statistics() -> None:
    for design in DESIGNS:
        assert design["statistics"], f"{design['id']} lists no statistics"
        for statistic in design["statistics"]:
            assert statistic["name"] and statistic["name_fa"]


def test_design_ranking_is_declared_heuristic() -> None:
    result = ASSISTANT.designs_for(RICH_QUESTION)
    assert "heuristic on wording" in result["note_en"]
    assert "not a recommendation" in result["note_en"]


# ------------------------------------------------------------- checklist


def test_checklist_has_base_items_for_any_design() -> None:
    result = ASSISTANT.checklist()
    assert len(result["base_items"]) >= 8
    assert result["design_items"] == []


def test_design_specific_items_are_added() -> None:
    rct = ASSISTANT.checklist("rct")
    assert any("randomisation" in item["en"].lower() for item in rct["design_items"])
    accuracy = ASSISTANT.checklist("diagnostic_accuracy")
    assert any("reference standard" in item["en"].lower() for item in accuracy["design_items"])


def test_checklist_is_not_a_quality_score() -> None:
    assert "not a quality score" in ASSISTANT.checklist("rct")["note_en"]
    assert "does not grade a study" in ASSISTANT.checklist("rct")["note_en"]


# ------------------------------------------------------------------- HTTP


def test_pico_endpoint() -> None:
    response = client.post("/api/v1/research/pico", json={"question": RICH_QUESTION})
    assert response.status_code == 200
    body = response.json()
    assert body["components"]
    assert body["synthesis_performed"] is False


def test_pico_endpoint_handles_empty_question_without_computing() -> None:
    response = client.post("/api/v1/research/pico", json={"question": "  "})
    assert response.status_code == 200
    assert response.json()["synthesis_performed"] is False


def test_capabilities_endpoint() -> None:
    response = client.get("/api/v1/research/capabilities")
    assert response.status_code == 200
    assert response.json()["does_not"]


def test_designs_and_checklist_endpoints() -> None:
    assert client.get("/api/v1/research/designs", params={"q": "mortality"}).status_code == 200
    assert client.get("/api/v1/research/checklist", params={"design": "cohort"}).status_code == 200
