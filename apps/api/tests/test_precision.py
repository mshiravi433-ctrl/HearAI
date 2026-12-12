"""Tests for precision cardiology observations.

The rule under test is the brief's: do not assume missing = normal. Almost every
test here is a variation on proving that the system says "not recorded" instead
of "fine".
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.precision import (
    PrecisionRecord,
    build_observation,
    trend_for,
)
from app.main import app

client = TestClient(app)


def _obs(**kwargs):
    base = {
        "kind": "lab",
        "label": "potassium",
        "value": 4.2,
        "unit": "mmol/L",
        "recorded_at": "2026-01-01T08:00",
        "source": "lab",
    }
    base.update(kwargs)
    return build_observation(base, 0)


# ------------------------------------------------------- missing != normal


def test_absent_observation_is_not_normal() -> None:
    observation = _obs(value=None)
    interpretation = observation.interpretation()
    assert interpretation["position"] == "not_recorded"
    assert "not a normal result" in interpretation["en"].lower()


def test_coverage_names_what_is_absent() -> None:
    observations = [_obs(label="potassium", value=4.2)]
    coverage = PrecisionRecord(observations).coverage(
        ["potassium", "creatinine", "nt_probnp"]
    )
    assert coverage["recorded"] == 1
    assert set(coverage["absent_labels"]) == {"creatinine", "nt_probnp"}
    assert "not the same as normal" in coverage["statement_en"]
    assert "creatinine" in coverage["statement_en"]


def test_no_imputation_anywhere() -> None:
    """A missing creatinine must not acquire a value on the way through."""
    observations = [_obs(label="creatinine", value=None)]
    record = PrecisionRecord(observations)
    rendered = record.render(["creatinine"])
    assert rendered["trends"]["creatinine"]["direction"] == "insufficient"
    assert rendered["trends"]["creatinine"]["n"] == 0
    assert rendered["critical_values"] == []


# ------------------------------------------------------------- the ranges


def test_default_range_is_flagged_as_illustrative() -> None:
    observation = _obs(label="potassium", value=4.2)
    assert observation.reference_source == "illustrative-default"
    interpretation = observation.interpretation()
    assert interpretation["reference_flagged"] is True
    assert "illustrative default" in interpretation["en"]


def test_supplied_range_is_used_and_not_flagged() -> None:
    observation = _obs(
        label="potassium", value=5.4, reference_low=3.5, reference_high=5.0
    )
    interpretation = observation.interpretation()
    assert interpretation["position"] == "above"
    assert interpretation["reference_flagged"] is False


def test_value_outside_range_is_positioned_correctly() -> None:
    assert _obs(label="potassium", value=3.0).interpretation()["position"] == "below"
    assert _obs(label="potassium", value=5.5).interpretation()["position"] == "above"
    assert _obs(label="potassium", value=4.0).interpretation()["position"] == "within"


def test_critical_values_are_identified_but_not_acted_on() -> None:
    observations = [
        _obs(label="potassium", value=6.9),
        _obs(label="potassium", value=4.1, recorded_at="2026-01-02T08:00"),
    ]
    critical = PrecisionRecord(observations).critical_values()
    assert len(critical) == 1
    assert critical[0]["interpretation"]["position"] == "critical_high"


def test_observation_without_range_cannot_be_positioned() -> None:
    observation = build_observation(
        {"kind": "note", "label": "clinical_impression", "value": "stable", "recorded_at": "2026-01-01"},
        0,
    )
    assert observation.interpretation()["position"] == "not_recorded"
    numeric_bare = build_observation(
        {"kind": "lab", "label": "bespoke_assay", "value": 12.0, "recorded_at": "2026-01-01"},
        0,
    )
    assert numeric_bare.interpretation()["position"] == "no_reference"


# ---------------------------------------------------------------- trends


def test_two_points_are_not_a_trend() -> None:
    observations = [
        _obs(label="nt_probnp", value=400, recorded_at="2026-01-01T08:00"),
        _obs(label="nt_probnp", value=900, recorded_at="2026-01-05T08:00"),
    ]
    trend = trend_for(observations)
    assert trend["direction"] == "insufficient"
    assert "two points can be joined into any line" in trend["reason_en"].lower()


def test_three_points_produce_a_direction() -> None:
    observations = [
        _obs(label="nt_probnp", value=400, recorded_at="2026-01-01T08:00"),
        _obs(label="nt_probnp", value=700, recorded_at="2026-01-05T08:00"),
        _obs(label="nt_probnp", value=1100, recorded_at="2026-01-09T08:00"),
    ]
    trend = trend_for(observations)
    assert trend["direction"] == "rising"
    assert trend["n"] == 3
    assert "not a test of clinical significance" in trend["threshold_note_en"]


def test_small_change_reads_as_stable_not_a_trend() -> None:
    observations = [
        _obs(label="sodium", value=140, recorded_at="2026-01-01T08:00"),
        _obs(label="sodium", value=141, recorded_at="2026-01-02T08:00"),
        _obs(label="sodium", value=140.5, recorded_at="2026-01-03T08:00"),
    ]
    assert trend_for(observations)["direction"] == "stable"


# ---------------------------------------------------------------- timeline


def test_timeline_groups_by_day() -> None:
    observations = [
        _obs(label="potassium", recorded_at="2026-01-01T08:00"),
        _obs(label="sodium", recorded_at="2026-01-01T10:00"),
        _obs(label="creatinine", recorded_at="2026-01-02T08:00"),
    ]
    timeline = PrecisionRecord(observations).render()["timeline"]
    assert [day["date"] for day in timeline] == ["2026-01-01", "2026-01-02"]
    assert timeline[0]["count"] == 2


def test_render_states_its_own_limits() -> None:
    rendered = PrecisionRecord([_obs()]).render()
    assert "does not assess the patient" in rendered["limits"]["en"]
    assert rendered["limits"]["fa"].strip()
    assert "never treated as a normal result" in rendered["rule"]["en"]


# ------------------------------------------------------------------ HTTP


@pytest.fixture()
def patient_id() -> str:
    created = client.post(
        "/api/v1/patients",
        json={"name": "Test Patient", "age": 74, "sex": "female", "conditions": ["hfpef"]},
    )
    assert created.status_code == 201
    return created.json()["id"]


def test_observation_round_trip(patient_id: str) -> None:
    added = client.post(
        f"/api/v1/patients/{patient_id}/observations",
        json={
            "observations": [
                {"kind": "lab", "label": "nt_probnp", "value": 420, "recorded_at": "2026-01-01T09:00", "source": "lab"},
                {"kind": "lab", "label": "nt_probnp", "value": 610, "recorded_at": "2026-01-08T09:00", "source": "lab"},
                {"kind": "vital", "label": "sbp", "value": 148, "unit": "mmHg", "recorded_at": "2026-01-08T09:00", "source": "clinic"},
            ]
        },
    )
    assert added.status_code == 201
    assert added.json()["added"] == 3

    listed = client.get(f"/api/v1/patients/{patient_id}/observations")
    assert listed.status_code == 200
    assert listed.json()["count"] == 3


def test_precision_view_reports_gaps(patient_id: str) -> None:
    client.post(
        f"/api/v1/patients/{patient_id}/observations",
        json={"observations": [{"label": "nt_probnp", "value": 420, "recorded_at": "2026-01-01T09:00"}]},
    )
    view = client.get(
        f"/api/v1/patients/{patient_id}/precision",
        params={"expected": "nt_probnp,creatinine,potassium"},
    )
    body = view.json()
    assert body["coverage"]["recorded"] == 1
    assert set(body["coverage"]["absent_labels"]) == {"creatinine", "potassium"}
    # The absent ones must appear in the trend map as insufficient, not omitted.
    assert body["trends"]["creatinine"]["direction"] == "insufficient"


def test_unknown_patient_is_404() -> None:
    assert client.get("/api/v1/patients/nope/observations").status_code == 404
    assert (
        client.get("/api/v1/patients/nope/precision").status_code == 404
    )
