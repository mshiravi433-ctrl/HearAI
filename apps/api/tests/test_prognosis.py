"""Tests for the prognostic model registry.

The registry's job is to stop a discrimination statistic from being read in
isolation. A c-statistic without its cohort looks the same whether it came from
a derivation cohort or an external validation, and those mean different things.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.prognosis import VALIDATION_LABELS, get_registry
from app.main import app

client = TestClient(app)
REGISTRY = get_registry()


def test_registry_data_is_internally_consistent() -> None:
    problems = REGISTRY.validate()
    assert not problems, f"model registry violates its own rules: {problems}"


def test_no_c_statistic_appears_without_its_cohort() -> None:
    """The single rule that makes a discrimination figure interpretable."""
    for model in REGISTRY.list():
        rendered = model.to_dict()
        discrimination = rendered["discrimination"]
        if discrimination["reported"]:
            assert discrimination["cohort_en"].strip(), (
                f"{model.id} reports a c-statistic with no cohort description"
            )
            assert discrimination["cohort_fa"].strip()


def test_unconfirmed_statistics_are_null_not_estimated() -> None:
    """A missing c-statistic must stay missing."""
    for model in REGISTRY.list():
        raw_value = model.raw.get("discrimination", {}).get("c_statistic")
        rendered = model.to_dict()["discrimination"]
        assert rendered["c_statistic"] == raw_value
        if raw_value is None:
            assert rendered["reported"] is False


def test_every_validation_status_is_a_known_level() -> None:
    for model in REGISTRY.list():
        assert model.raw.get("validation_status") in VALIDATION_LABELS


def test_derivation_only_is_distinct_from_external() -> None:
    """The vocabulary must not collapse the two into 'validated'."""
    assert "derivation_only" in VALIDATION_LABELS
    assert VALIDATION_LABELS["derivation_only"]["en"] != VALIDATION_LABELS["external"]["en"]
    assert "optimistic" in VALIDATION_LABELS["derivation_only"]["meaning"]["en"]


def test_platform_unvalidated_implementations_are_named() -> None:
    """GRACE and TIMI are validated models with unvalidated implementations here."""
    summary = REGISTRY.summary()
    assert set(summary["platform_unvalidated_implementations"]) == {"grace", "timi-nstemi"}

    grace = REGISTRY.get("grace")
    assert grace is not None
    rendered = grace.to_dict()
    assert rendered["platform_implementation_status"] == "demo-unvalidated"
    assert "must not be relied on" in rendered["platform_caveat_en"]


def test_documented_only_models_are_marked_not_implemented() -> None:
    documented = [m for m in REGISTRY.list() if not m.raw.get("implemented_in_platform")]
    assert documented, "the registry should hold at least one reference-only model"
    for model in documented:
        assert model.to_dict()["implemented_in_platform"] is False


def test_every_model_states_its_population() -> None:
    for model in REGISTRY.list():
        population = model.to_dict()["population"]
        assert population.get("en", "").strip()
        assert population.get("fa", "").strip()


def test_models_endpoint_includes_levels_and_summary() -> None:
    response = client.get("/api/v1/prognosis/models")
    assert response.status_code == 200
    body = response.json()
    assert body["models"]
    assert body["summary"]["total"] == len(body["models"])
    assert "derivation_only" in body["validation_levels"]


def test_unknown_model_is_404() -> None:
    assert client.get("/api/v1/prognosis/models/nope").status_code == 404
