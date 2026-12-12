from __future__ import annotations

from app.core.knowledge import get_kb
from app.engines.differential import diagnose
from app.engines.ecg import analyse_ecg
from app.engines.interactions import check_interactions
from app.engines.triage import triage


def test_kb_loads_expected_counts():
    kb = get_kb()
    stats = kb.stats()
    assert stats["diseases"] >= 15
    assert stats["drugs"] >= 30
    assert stats["interactions"] >= 50


def test_deprecated_interactions_filtered():
    kb = get_kb()
    assert all(not i.get("deprecated") for i in kb.interactions)


def test_interaction_warning_pair():
    kb = get_kb()
    r = check_interactions(kb, ["warfarin", "amiodarone"])
    assert r["counts"]["major"] >= 1
    assert r["max_severity"] == "major"


def test_interaction_contraindicated_pair():
    kb = get_kb()
    r = check_interactions(kb, ["apixaban", "rivaroxaban"])
    assert r["max_severity"] == "contraindicated"


def test_interaction_unknown_slug_reported():
    kb = get_kb()
    r = check_interactions(kb, ["warfarin", "not-a-drug"])
    assert r["unknown_slugs"] == ["not-a-drug"]


def test_interaction_no_pairs_is_not_safety_proof():
    kb = get_kb()
    r = check_interactions(kb, ["amlodipine"])
    assert r["summary_en"].startswith("No known")
    assert "does not prove safety" in r["coverage_note"]


def test_triage_emergency():
    r = triage(["chest_pain", "radiating_pain", "diaphoresis"], age=60)
    assert r["level"] == "emergency"
    assert any(x["severity"] == "emergency" for x in r["fired_rules"])
    assert "112" in r["advice_en"] or "911" in r["advice_en"]


def test_triage_prompt_not_falsely_reassuring():
    r = triage(["chest_pain"], age=50)
    assert r["level"] in {"prompt", "urgent", "emergency"}
    assert "does not exclude" in r["advice_en"].lower() or "does not exclude" in " ".join(
        [r["advice_en"].lower()]
    )


def test_triage_routine():
    r = triage(["fatigue"], age=30)
    assert r["level"] == "routine"


def test_differential_acs_case():
    kb = get_kb()
    r = diagnose(
        kb,
        ["chest_pain", "diaphoresis", "dyspnoea"],
        age=62,
        sex="male",
        risk_factors=["hypertension", "smoking"],
    )
    slugs = [d["slug"] for d in r["differential"]]
    assert slugs, r
    assert any(s in {"stemi", "nstemi"} for s in slugs[:3])
    assert r["engine"] == "rules+weighted-evidence"


def test_differential_evidence_structure():
    kb = get_kb()
    r = diagnose(kb, ["palpitations", "irregular"], age=70)
    top = r["differential"][0]
    for key in (
        "supporting_evidence",
        "conflicting_evidence",
        "missing_data",
        "heuristic_confidence",
        "confidence_type",
    ):
        assert key in top


def test_ecg_qt_prolongation():
    r = analyse_ecg({"heart_rate": 60, "qt_ms": 500, "sex": "female", "qrs_ms": 90, "pr_ms": 160})
    codes = [f["code"] for f in r["findings"]]
    assert "long-qt" in codes
    assert r["intervals"]["qtc_bazett_ms"] == 500.0


def test_ecg_st_elevation_is_emergency():
    r = analyse_ecg({"heart_rate": 90, "st_deviation_mm": 2.0, "quality": 0.9})
    assert r["status"] == "emergency-flag"


def test_ecg_raw_waveform_refused():
    r = analyse_ecg({"waveform": "raw..."})
    assert r["status"] == "raw_waveform_unsupported"
    assert r["confidence"] == 0.0


def test_ecg_poor_quality_lowers_confidence():
    r = analyse_ecg({"heart_rate": 80, "quality": 0.2})
    assert r["confidence"] <= 0.35


def test_differential_uses_canonical_symptom_keys():
    """Matching must be exact over canonical keys, not loose English tokens."""
    kb = get_kb()
    r = diagnose(kb, ["chest_pain", "diaphoresis"], age=60, sex="male")
    slugs = [d["slug"] for d in r["differential"]]
    assert slugs[0] in {"stemi", "nstemi"}, slugs
    # HFrEF should not outrank ACS when only chest pain + sweating are given.
    assert "hfref" not in slugs[:2]


def test_differential_missing_data_reported():
    kb = get_kb()
    r = diagnose(kb, ["dyspnoea", "orthopnoea"], age=74)
    top = r["differential"][0]
    assert top["slug"] in {"hfref", "hfpef"}, top["slug"]
    assert len(top["missing_data"]) > 0


def test_differential_single_symptom_still_uncertain():
    kb = get_kb()
    r = diagnose(kb, ["fatigue"])
    assert all(d["heuristic_confidence"] < 40 for d in r["differential"])
