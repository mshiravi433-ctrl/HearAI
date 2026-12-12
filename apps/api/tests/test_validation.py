"""Tests for the validation centre.

The danger this module has to resist is looking convincing. A dashboard of ten
green ticks reads as "validated". These tests pin the counterweight: that the
unmeasurable claims are published alongside the checks, that they are refused in
plain language, and that the report never presents an accuracy figure it has no
way to compute.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.knowledge import get_kb
from app.core.knowledge_graph import get_graph
from app.core.validation import DECLARED_ABSENCES, build_report
from app.main import app

client = TestClient(app)
REPORT = build_report(get_kb(), get_graph())


# ------------------------------------------------------------- the checks


def test_every_check_declares_severity_and_both_languages() -> None:
    for check in REPORT["checks"]:
        assert check["severity"] in {"information", "warning", "blocker"}
        assert check["detail_en"].strip()
        assert check["detail_fa"].strip()
        assert check["label"]["en"] and check["label"]["fa"]


def test_evidence_coverage_is_computed_from_the_graph() -> None:
    checks = {check["id"]: check for check in REPORT["checks"]}
    edges = checks["graph_edges_evidenced"]
    assert edges["denominator"] == len(get_graph().edges)
    assert edges["passed"] is True


def test_unvalidated_calculators_are_named_not_hidden() -> None:
    """The two demo calculators must be identifiable by name, not just counted."""
    checks = {check["id"]: check for check in REPORT["checks"]}
    named = checks["unvalidated_calculators_named"]
    assert named["passed"] is True
    assert "grace" in named["detail_en"] or "timi" in named["detail_en"]


def test_blockers_are_reported_as_open_when_a_check_fails() -> None:
    """A failing blocker must surface in blockers_open, not be averaged away."""
    report = build_report(get_kb(), get_graph())
    failing_blockers = [
        check["id"]
        for check in report["checks"]
        if check["severity"] == "blocker" and not check["passed"]
    ]
    assert report["summary"]["blockers_open"] == failing_blockers


# ----------------------------------------------------- the honest refusal


def test_no_accuracy_figure_is_reported() -> None:
    """There is no cohort and no study, so no accuracy can exist.

    The words themselves are allowed — the report uses them to say the figures
    do not exist. What must never appear is a number attached to one. So the
    check is for a metric word within a short distance of a percentage.
    """
    import re

    blob = repr(REPORT).lower()
    metric = r"(sensitivity|specificity|\bauc\b|accuracy|calibration slope)"
    pattern = re.compile(metric + r"[^,;]{0,40}?\d+(\.\d+)?\s*%")
    match = pattern.search(blob)
    assert match is None, (
        f"the report attaches a number to '{match.group(1)}': {match.group(0)!r}. "
        "No study exists to support such a figure."
    )

    # And the absence must be stated, not merely unmentioned.
    assert "no sensitivity or specificity can be reported" in blob


def test_absences_are_published_with_the_checks() -> None:
    assert REPORT["not_established"], "the report must publish what it cannot claim"
    ids = {entry["id"] for entry in REPORT["not_established"]}
    assert {"diagnostic_accuracy", "calibration", "regulatory_status"} <= ids


def test_regulatory_position_is_explicit_and_negative() -> None:
    regulatory = next(
        entry for entry in REPORT["not_established"] if entry["id"] == "regulatory_status"
    )
    assert regulatory["status"] == "none"
    combined = (regulatory["why_en"] + regulatory["why_fa"]).lower()
    for word in ("ce mark", "fda", "certification"):
        assert word in combined


def test_absences_cannot_be_claimed_as_validated() -> None:
    """No declared absence may carry a status that reads as success."""
    allowed = {"not_established", "none", "pending"}
    for entry in DECLARED_ABSENCES:
        assert entry["status"] in allowed, (
            f"{entry['id']} has status {entry['status']!r}, which would imply a claim was established"
        )


def test_headline_separates_artefact_checks_from_medicine() -> None:
    headline = REPORT["summary"]["headline_en"]
    assert "not the medicine" in headline
    assert "not that it is clinically correct" in headline


# ------------------------------------------------------------------ HTTP


def test_report_endpoint_returns_both_halves() -> None:
    response = client.get("/api/v1/validation/report")
    assert response.status_code == 200
    body = response.json()
    assert body["checks"]
    assert body["not_established"]
    assert body["summary"]["checks_total"] == len(body["checks"])


def test_claims_endpoint_lists_the_refusals() -> None:
    response = client.get("/api/v1/validation/claims")
    assert response.status_code == 200
    body = response.json()
    assert len(body["claims"]) == len(DECLARED_ABSENCES)
    assert "not make" in body["note_en"]
