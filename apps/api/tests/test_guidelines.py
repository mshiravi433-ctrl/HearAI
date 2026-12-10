"""Tests for guideline recommendation comparison.

The failure mode this guards against is not a crash. It is a comparison table
that shows two blanks and reads as agreement, or two different class systems
side by side and reads as disagreement. Both would mislead a clinician, and both
are easy to produce by accident.
"""

from __future__ import annotations

from app.core.guidelines import STATUS_LABELS, get_comparator


def test_comparator_data_is_internally_consistent() -> None:
    problems = get_comparator().validate()
    assert not problems, f"comparison data violates its own rules: {problems}"


def test_every_comparison_has_an_explicit_status() -> None:
    comparator = get_comparator()
    assert comparator.list(), "no comparisons registered"
    for comparison in comparator.list():
        assert comparison.effective_status in STATUS_LABELS, (
            f"{comparison.id} has status {comparison.effective_status!r} with no label"
        )


def test_status_is_derived_from_content_not_from_the_declared_alignment() -> None:
    """A row claiming alignment but holding no transcribed text is not a comparison.

    This is the specific lie a comparison table is most likely to tell.
    """
    comparator = get_comparator()
    for comparison in comparator.list():
        if comparison.effective_status in {"concordant", "partial", "divergent"}:
            assert comparison.esc.extracted and comparison.aha.extracted, (
                f"{comparison.id} is presented as a comparison but one side is absent"
            )
            assert comparison.difference.get("en"), (
                f"{comparison.id} claims a comparison but records no difference analysis"
            )
            assert comparison.esc.text_en and comparison.aha.text_en


def test_one_sided_comparisons_are_not_reported_as_agreement() -> None:
    comparator = get_comparator()
    one_sided = [
        c for c in comparator.list() if c.esc.extracted != c.aha.extracted
    ]
    assert one_sided, "the seed data should contain at least one one-sided comparison"
    for comparison in one_sided:
        assert comparison.effective_status == "not_extracted", (
            f"{comparison.id} has one side only but reports {comparison.effective_status}"
        )


def test_non_guideline_documents_are_labelled() -> None:
    """A position statement must never be compared as if it were a guideline."""
    comparator = get_comparator()
    takotsubo = comparator.get("cmp-takotsubo-guidance")
    assert takotsubo is not None
    assert takotsubo.effective_status == "not_applicable"
    assert takotsubo.blocked_reason.get("en")


def test_esh_hypertension_is_not_filed_as_esc() -> None:
    """The comparison set must not imply an ESC hypertension guideline exists."""
    comparator = get_comparator()
    entry = comparator.get("cmp-htn-vs-esc-absence")
    assert entry is not None
    assert entry.effective_status == "not_applicable"
    assert "ESH" in entry.blocked_reason.get("en", "")
    assert entry.esc.status == "not_a_guideline"


def test_summary_does_not_report_an_agreement_rate() -> None:
    """Coverage must be reported as counts, never as a percentage of agreement."""
    summary = get_comparator().summarise()
    assert "agreement_rate" not in summary
    assert summary["fully_compared"] <= summary["total"]
    assert summary["coverage_note_en"]
    assert summary["coverage_note_fa"]
    # Two concordant rows out of eight is not "25% agreement"; the note must say
    # how many were actually compared.
    assert str(summary["fully_compared"]) in summary["coverage_note_en"]


def test_every_extracted_recommendation_names_its_document() -> None:
    comparator = get_comparator()
    evidence = comparator.evidence
    for comparison in comparator.list():
        for side in (comparison.esc, comparison.aha):
            if side.extracted:
                assert side.source in evidence, (
                    f"{comparison.id}: extracted recommendation cites "
                    f"{side.source!r}, which is not a registered document"
                )


def test_comparison_endpoint_reports_coverage() -> None:
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)
    response = client.get("/api/v1/graph/guidelines/compare")
    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["total"] >= 8
    for row in body["comparisons"]:
        assert row["status_label"]["en"]
        assert row["status_label"]["fa"]

    single = client.get("/api/v1/graph/guidelines/compare/cmp-hfref-arni")
    assert single.status_code == 200
    assert single.json()["status"] == "concordant"
