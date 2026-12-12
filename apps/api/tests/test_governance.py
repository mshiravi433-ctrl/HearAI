"""Tests for the governance module.

The claim that must never appear: that this software is approved, certified,
cleared or validated. The claim that must always appear: that it is none of
those things, stated plainly and in the same place as everything else.
"""

from __future__ import annotations

import re

from fastapi.testclient import TestClient

from app.core.governance import (
    DATA_STATEMENTS,
    REGULATORY_STATEMENTS,
    SAFETY_RULES,
    build_governance_report,
)
from app.main import app

client = TestClient(app)
REPORT = build_governance_report()


def test_every_statement_declares_its_kind() -> None:
    for statement in DATA_STATEMENTS + REGULATORY_STATEMENTS:
        assert statement["kind"] in {"structural", "procedural", "not_established"}
        assert statement["en"].strip()
        assert statement["fa"].strip()


def test_no_approval_is_claimed_anywhere() -> None:
    """A regulatory claim would most likely appear as a positive assertion."""
    blob = repr(REPORT).lower()
    patterns = [
        r"\bis (ce|fda|mdr) (marked|certified|approved|cleared)\b",
        r"\bhas been (approved|certified|cleared|validated) by\b",
        r"\bcompliant with (eu )?mdr\b",
        r"\bmeets (eu )?mdr\b",
    ]
    for pattern in patterns:
        assert re.search(pattern, blob) is None, f"report contains an approval claim: {pattern}"


def test_the_refusals_are_present_and_categorical() -> None:
    ids = {statement["id"] for statement in REGULATORY_STATEMENTS}
    assert {"mdr_classification", "ce_mark", "fda_status"} <= ids
    for statement in REGULATORY_STATEMENTS:
        if statement["id"] in {"ce_mark", "fda_status", "mdr_classification"}:
            assert statement["kind"] == "not_established"


def test_future_tense_certification_is_treated_as_a_current_claim() -> None:
    """"Will be certified" reads as "is on the path"; it must not appear."""
    blob = repr(REPORT).lower()
    for phrase in ("will be certified", "will be approved", "pending approval", "on track for"):
        assert phrase not in blob


def test_no_approval_claim_block_exists_and_is_negative() -> None:
    claim = REPORT["no_approval_claim"]["en"].lower()
    assert "no claim" in claim
    assert "not been reviewed by any regulator" in claim


def test_structural_statements_are_verifiable_claims() -> None:
    """A structural statement must describe something checkable in the repo."""
    keywords = {"file", "json", "log", "key", "provider", "network", "endpoint", "function"}
    for statement in DATA_STATEMENTS + REGULATORY_STATEMENTS:
        if statement["kind"] != "structural":
            continue
        assert any(word in statement["en"].lower() for word in keywords), (
            f"{statement['id']} claims to be structural but describes nothing checkable"
        )


def test_procedural_obligations_are_not_presented_as_done() -> None:
    for statement in DATA_STATEMENTS:
        if statement["kind"] == "procedural":
            assert "operator" in statement["en"].lower() or "responsibility" in statement["en"].lower()


def test_safety_rules_cover_the_four_hard_constraints() -> None:
    ids = {rule["id"] for rule in SAFETY_RULES}
    assert ids == {"no_prescribing", "emergency_routing", "uncertainty_required", "no_model_as_patient"}
    for rule in SAFETY_RULES:
        assert rule["en"].strip() and rule["fa"].strip()


def test_dpia_is_declared_missing_not_promised() -> None:
    dpia = next(s for s in DATA_STATEMENTS if s["id"] == "dpia_not_performed")
    assert dpia["kind"] == "not_established"
    assert "not ready" in dpia["en"].lower()


def test_summary_counts_the_three_kinds() -> None:
    summary = REPORT["summary"]
    assert summary["structural"] + summary["procedural"] + summary["not_established"] == (
        len(DATA_STATEMENTS) + len(REGULATORY_STATEMENTS)
    )
    assert "third group is the one to read first" in summary["headline_en"]


def test_endpoint_returns_the_report() -> None:
    response = client.get("/api/v1/governance/report")
    assert response.status_code == 200
    body = response.json()
    assert body["data_governance"]
    assert body["regulatory"]
    assert body["safety_rules"]
    assert body["kind_definitions"]["not_established"]["en"]
