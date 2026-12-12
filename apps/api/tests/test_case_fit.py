"""The solver must be able to say "none of these eight fit".

Before this existed, a presentation outside the knowledge base still returned a
ranked list of eight, and the top row looked identical to a confident answer.
That is the most dangerous output the solver could produce, and it is limitation
#9/#15 in the docs. These tests pin the fix.
"""

from __future__ import annotations

from app.integrations.case_solver import solve


def test_a_strong_case_is_a_plausible_fit() -> None:
    result = solve({
        "morphology": ["lichenified"], "distribution": ["flexural"],
        "history_en": "itch since childhood, asthma",
    })
    fit = result["fits_knowledge_base"]
    assert fit["assessment"] == "plausible_fit"
    assert fit["best_slug"] == "atopic-dermatitis"
    assert fit["channels_fired"] >= 2


def test_an_empty_case_returns_no_candidates_not_a_ranking() -> None:
    fit = solve({})["fits_knowledge_base"]
    assert fit["assessment"] == "no_candidates"
    assert fit["best_slug"] is None, "a zero-score tie must not name a best candidate"
    assert fit["best_score"] == 0


def test_a_presentation_outside_the_knowledge_base_is_flagged_poor_fit() -> None:
    """A nail-bed nodule is not one of the eight conditions; say so."""
    fit = solve({
        "morphology": ["nodular"], "distribution": ["acral"],
        "history_en": "hard painless nodule nail bed",
    })["fits_knowledge_base"]
    assert fit["assessment"] == "poor_fit"
    assert "least wrong" in fit["en"]
    assert "کم‌خطاتر" in fit["fa"]


def test_a_single_feature_is_not_treated_as_a_fit() -> None:
    fit = solve({"morphology": ["erythematous"]})["fits_knowledge_base"]
    assert fit["assessment"] in {"no_candidates", "poor_fit"}


def test_fit_assessment_is_bilingual_everywhere() -> None:
    for case in ({}, {"morphology": ["nodular"], "distribution": ["acral"]},
                 {"morphology": ["lichenified"], "distribution": ["flexural"]}):
        fit = solve(case)["fits_knowledge_base"]
        assert fit["en"] and fit["fa"]
        assert any("\u0600" <= ch <= "\u06FF" for ch in fit["fa"])


def test_fit_assessment_never_claims_a_diagnosis() -> None:
    fit = solve({
        "morphology": ["lichenified"], "distribution": ["flexural"],
        "history_en": "itch, asthma",
    })["fits_knowledge_base"]
    blob = (fit["en"] + fit["fa"]).lower()
    assert "diagnosis is" not in blob
    assert "confirmed" not in blob or "not" in blob


def test_benchmark_still_passes_with_the_new_field() -> None:
    from app.integrations import derm_benchmark
    result = derm_benchmark.run()
    assert result["failed"] == 0, result["failures"]
