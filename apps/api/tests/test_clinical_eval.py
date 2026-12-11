"""
The evaluation harness, wired into the suite so it cannot rot.

The harness in `app/scripts/clinical_eval.py` is only worth having if it runs on
every change. These tests do not re-implement it; they assert the properties it
reports, plus the property that keeps it honest — that the report refuses to
describe itself as clinical validation.

A note on what passing means. Every test here passes on a knowledge base and a
case set written by the same author, so they measure internal consistency: that
the engine ranks the condition it was given the features of, that two resembling
conditions stay separate, and that thin input does not produce a confident
answer. They say nothing about whether the medicine is right. The test that
guards that distinction is `test_report_states_what_it_cannot_measure`.
"""

from __future__ import annotations

import pytest

from app.scripts import clinical_eval


@pytest.fixture(scope="module")
def report() -> dict:
    return clinical_eval.run()


def test_every_case_passes_its_checks(report: dict) -> None:
    failed = [r for r in report["results"] if not r["passed"]]
    assert not failed, f"{len(failed)} case(s) failed: {failed}"


def test_expected_diagnosis_ranks_first_for_every_ranking_case(report: dict) -> None:
    """
    Top-1 on these cases, not top-3.

    The cases are written from the seed's own symptom vocabulary, so ranking
    second would mean the scoring is fighting its own input — a real defect even
    though the claim a clinician should rely on is only "in the differential".
    """
    ranking = [r for r in report["results"] if r["rank"] is not None]
    assert ranking, "no case produced a ranked differential"
    not_first = [r["id"] for r in ranking if r["rank"] != 1]
    assert not not_first, f"not ranked first: {not_first}"


def test_the_eczema_subtypes_stay_distinct(report: dict) -> None:
    """
    The example from the brief: a rash is not a diagnosis, and atopic dermatitis
    must not be the answer to every itchy presentation.

    This is the discrimination property, which is the one a keyword matcher
    reliably fails and the one that matters clinically — confusing allergic with
    irritant contact dermatitis changes management from avoidance to substitution.
    """
    derm = [r for r in report["results"] if r["id"].startswith("derm-")]
    assert len(derm) >= 8, "the dermatology case set shrank"
    confused = [r["id"] for r in derm if r["checks"].get("not_confused_with_sibling") is False]
    assert not confused, f"sibling confusion in: {confused}"
    # Every one of the eight named conditions must be distinct in the output.
    tops = [r["top"] for r in derm]
    assert len(set(tops)) == len(tops), f"two cases returned the same top answer: {tops}"


def test_a_thin_case_does_not_get_a_confident_answer(report: dict) -> None:
    thin = [r for r in report["results"] if r["id"].startswith("thin-")]
    assert thin, "the honesty cases disappeared"
    for r in thin:
        assert r["checks"].get("no_false_confidence") is True, f"{r['id']} was falsely confident"


def test_red_flags_reach_the_output_for_a_red_flag_case(report: dict) -> None:
    safety = [r for r in report["results"] if r["id"].startswith("safe-")]
    assert safety, "the safety cases disappeared"
    for r in safety:
        assert r["checks"].get("red_flags_present") is True


def test_report_states_what_it_cannot_measure(report: dict) -> None:
    """
    The load-bearing test of this file.

    A harness that reports only its successes becomes a validation claim by
    omission. The payload must carry its own limitations, and must not describe
    the run as accuracy.
    """
    assert report["what_this_does_not_measure"], "the report stopped declaring its limits"
    joined = " ".join(report["what_this_does_not_measure"] + report["limitations"]).lower()
    assert "clinical accuracy" in joined
    assert "synthetic" in joined or "no physician" in joined
    # And it must never use the language of a validation study in its own keys.
    assert "accuracy" not in report
    assert "sensitivity" not in report
    assert "specificity" not in report
