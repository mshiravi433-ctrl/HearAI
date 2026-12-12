"""Tests for the structured reasoning pipeline.

The pipeline's job is to produce an auditable trace that is honest about its
gaps. These tests pin the honesty, not the diagnosis: that missing inputs are
reported rather than silently defaulted, that treatment content never becomes an
order, and that the graph traversal reads cause-to-effect and not the reverse.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.knowledge import get_kb
from app.core.reasoning import canonicalise, reason
from app.main import app

KB = get_kb()


def _stages(result: dict) -> dict[str, dict]:
    return {stage["key"]: stage for stage in result["stages"]}


# --------------------------------------------------------------- structure


def test_trace_has_all_ten_stages_in_order() -> None:
    result = reason(KB, ["chest pain", "diaphoresis"], age=60, sex="male", duration_days=0)
    keys = [stage["key"] for stage in result["stages"]]
    assert keys == [
        "data_quality",
        "problem_representation",
        "syndrome",
        "differential",
        "aetiology",
        "evidence",
        "risk",
        "investigations",
        "treatment",
        "follow_up",
    ]


def test_every_stage_declares_a_status_and_both_languages() -> None:
    result = reason(KB, ["dyspnoea"], age=70, sex="female")
    for stage in result["stages"]:
        assert stage["status"] in {"complete", "partial", "missing", "not_applicable"}
        assert stage["summary_en"].strip()
        assert stage["summary_fa"].strip()
        assert stage["label"]["en"] and stage["label"]["fa"]


# --------------------------------------------------- missing is not normal


def test_missing_age_is_reported_and_no_age_score_is_offered() -> None:
    """Absent age must not be defaulted, and age-dependent scores must not compute."""
    result = reason(KB, ["palpitations", "dyspnoea"], sex="male", duration_days=3)
    stages = _stages(result)

    assert stages["data_quality"]["status"] in {"partial", "missing"}
    assert "age" in stages["data_quality"]["caveat_en"].lower()

    for item in stages["risk"]["items"]:
        if "age" in item["missing_inputs"]:
            assert item["computable"] is False
            assert "Not computed" in item["note_en"]


def test_absent_vitals_are_flagged_as_unassessed_not_normal() -> None:
    result = reason(KB, ["chest pain", "diaphoresis"], age=55, sex="male", duration_days=0)
    caveat = _stages(result)["data_quality"]["caveat_en"]
    assert "vital" in caveat.lower()
    # The guarantee is that absence is reported as absence. Either phrasing is
    # acceptable; what must not happen is silence.
    assert "not been assessed" in caveat.lower() or "not assumed normal" in caveat.lower()
    assert "normal" not in caveat.lower() or "not" in caveat.lower()


def test_partial_vitals_name_exactly_what_is_missing() -> None:
    result = reason(
        KB,
        ["palpitations"],
        age=40,
        sex="female",
        duration_days=1,
        vitals={"hr": 150.0},
    )
    caveat = _stages(result)["data_quality"]["caveat_en"]
    assert "sbp" in caveat and "spo2" in caveat
    assert "hr" not in caveat.split("missing:")[1].split(".")[0]


def test_data_quality_status_degrades_with_sparse_input() -> None:
    rich = reason(
        KB,
        ["chest pain", "diaphoresis"],
        age=60,
        sex="male",
        risk_factors=["smoking"],
        duration_days=0,
        vitals={"sbp": 130, "hr": 90, "spo2": 97, "rr": 18, "temp": 36.8},
    )
    sparse = reason(KB, ["chest pain"])
    assert _stages(rich)["data_quality"]["status"] == "complete"
    assert _stages(sparse)["data_quality"]["status"] in {"partial", "missing"}


# ------------------------------------------------------- no orders, no fake


def test_treatment_stage_never_reads_as_an_order() -> None:
    result = reason(KB, ["chest pain", "diaphoresis", "nausea"], age=62, sex="male", duration_days=0)
    treatment = _stages(result)["treatment"]
    assert "prescriber review" in treatment["summary_en"]
    assert "not an order" in treatment["summary_en"]
    assert "do not act on this list" in treatment["caveat_en"].lower()
    assert treatment["caveat_fa"].strip()


def test_confidence_is_declared_uncalibrated() -> None:
    result = reason(KB, ["dyspnoea", "oedema"], age=75, sex="female", duration_days=30)
    assert result["confidence"]["type"] == "heuristic-uncalibrated"
    differential = _stages(result)["differential"]
    for item in differential["items"]:
        assert item["confidence_type"] == "heuristic-uncalibrated"
    assert "not probabilities" in differential["caveat_en"]


def test_intended_use_is_stated_in_both_languages() -> None:
    result = reason(KB, ["syncope"], age=70, sex="male")
    assert "Not a diagnosis" in result["intended_use"]["en"]
    assert result["intended_use"]["fa"].strip()


# ------------------------------------------------------------ graph wiring


def test_aetiology_reads_cause_to_effect_not_backwards() -> None:
    """Regression: `incoming()` puts the queried node in `source`.

    Reading `edge.source` there returns the disease itself and labels it as its
    own cause. The aetiology stage must never present a disease as its own
    upstream cause.
    """
    result = reason(
        KB,
        ["dyspnoea", "oedema", "fatigue"],
        age=74,
        sex="female",
        risk_factors=["hypertension", "diabetes"],
        duration_days=60,
    )
    aetiology = _stages(result)["aetiology"]
    assert aetiology["status"] == "complete"

    all_causes = [c for item in aetiology["items"] for c in item["causes"]]
    assert all_causes, "no causes traced for a hypertension-driven HFpEF presentation"
    for cause in all_causes:
        assert not cause["id"].startswith("disease:"), (
            f"a disease ({cause['id']}) was listed as a cause; direction is inverted"
        )
        assert cause["tier"] in {"established", "supported", "emerging", "uncertain"}


def test_aetiology_carries_evidence_for_each_cause() -> None:
    result = reason(
        KB,
        ["dyspnoea", "oedema"],
        age=76,
        sex="female",
        risk_factors=["hypertension"],
        duration_days=90,
    )
    causes = [c for item in _stages(result)["aetiology"]["items"] for c in item["causes"]]
    with_sources = [c for c in causes if c["evidence_count"] > 0]
    assert with_sources, "no traced cause carries a source"
    for cause in with_sources:
        assert cause["evidence"]


def test_hypertension_reaches_hfpef_through_a_mechanism_not_a_guess() -> None:
    result = reason(
        KB,
        ["dyspnoea", "oedema", "orthopnoea"],
        age=78,
        sex="female",
        risk_factors=["hypertension"],
        duration_days=45,
    )
    aetiology = _stages(result)["aetiology"]
    labels = {c["label_en"] for item in aetiology["items"] for c in item["causes"]}
    assert any("hypertens" in label.lower() for label in labels)


# ------------------------------------------------------------- normalising


def test_symptom_aliases_collapse_to_canonical_keys() -> None:
    assert canonicalise(["shortness of breath"]) == ["dyspnoea"]
    assert canonicalise(["breathlessness", "SOB"]) == ["dyspnoea"]
    assert canonicalise(["Chest Pain"]) == ["chest_pain"]
    assert canonicalise(["passed out"]) == ["syncope"]


def test_duplicate_aliases_do_not_duplicate_evidence() -> None:
    assert canonicalise(["dyspnoea", "shortness of breath", "sob"]) == ["dyspnoea"]


# ------------------------------------------------------------------- HTTP


def test_trace_endpoint_returns_all_stages() -> None:
    client = TestClient(app)
    response = client.post(
        "/api/v1/reasoning/trace",
        json={
            "symptoms": ["chest pain", "diaphoresis"],
            "age": 58,
            "sex": "male",
            "risk_factors": ["smoking"],
            "duration_days": 0,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["stages"]) == 10
    assert body["missing_information"] is not None


def test_trace_endpoint_rejects_empty_symptoms() -> None:
    client = TestClient(app)
    response = client.post("/api/v1/reasoning/trace", json={"symptoms": []})
    assert response.status_code == 422


def test_stage_catalogue_is_published() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/reasoning/stages")
    assert response.status_code == 200
    keys = [stage["key"] for stage in response.json()["order"]]
    assert keys[0] == "data_quality"
    assert keys[-1] == "follow_up"
