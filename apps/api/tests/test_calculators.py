"""Clinical calculator correctness tests.

The ASCVD test uses the canonical validation profile from the 2013 ACC/AHA
guideline (55-year-old white male, TC 213, HDL 50, untreated SBP 120,
non-smoker, no diabetes → ≈5.3% 10-year risk).
"""

from __future__ import annotations

import pytest

from app.engines import calculators


def test_cha2ds2_vasc_max_score():
    r = calculators.cha2ds2_vasc_calculator(
        age=80,
        sex="female",
        chf=True,
        hypertension=True,
        diabetes=True,
        stroke_tia=True,
        vascular_disease=True,
    )
    assert r.score == 9
    assert r.risk_label == "High"


def test_cha2ds2_vasc_female_alone_is_low():
    r = calculators.cha2ds2_vasc_calculator(age=60, sex="female")
    assert r.score == 1
    assert "not indicated" in r.interpretation.lower() or r.risk_label == "Low"


@pytest.mark.parametrize(
    "age,sex,expected",
    [(64, "male", 0), (66, "male", 1), (76, "male", 2)],
)
def test_cha2ds2_vasc_age_points(age, sex, expected):
    r = calculators.cha2ds2_vasc_calculator(age=age, sex=sex)
    assert r.score == expected


def test_has_bled_all_zero():
    r = calculators.has_bled_calculator()
    assert r.score == 0
    assert r.risk_label == "Low-moderate"


def test_heart_score_low():
    r = calculators.heart_score_calculator(history=0, ecg=0, age=1, risk_factors=1, troponin=0)
    assert r.score == 2
    assert r.risk_label == "Low risk"


def test_heart_score_rejects_bad_input():
    r = calculators.heart_score_calculator(history=3, ecg=0, age=0, risk_factors=0, troponin=0)
    assert r.valid is False


def test_h2fpef_high():
    r = calculators.h2fpef_calculator(
        bmi=34,
        atrial_fibrillation=True,
        age=72,
        n_antihypertensives=2,
        e_over_e_prime=12,
        pulmonary_artery_pressure=40,
    )
    assert r.score == 9
    assert r.risk_label == "High probability"


def test_ascvd_canonical_white_male():
    r = calculators.ascvd_calculator(
        age=55,
        sex="male",
        race="white",
        total_cholesterol=213,
        hdl=50,
        systolic_bp=120,
        treated_hypertension=False,
        smoker=False,
        diabetes=False,
    )
    assert r.score == pytest.approx(5.3, abs=0.3), r.display_score


def test_ascvd_canonical_white_female():
    r = calculators.ascvd_calculator(
        age=55,
        sex="female",
        race="white",
        total_cholesterol=213,
        hdl=50,
        systolic_bp=120,
        treated_hypertension=False,
        smoker=False,
        diabetes=False,
    )
    assert r.score == pytest.approx(2.1, abs=0.4), r.display_score


def test_ascvd_african_american_male():
    r = calculators.ascvd_calculator(
        age=55,
        sex="male",
        race="african_american",
        total_cholesterol=213,
        hdl=50,
        systolic_bp=120,
        treated_hypertension=False,
        smoker=False,
        diabetes=False,
    )
    assert r.score == pytest.approx(6.1, abs=0.6), r.display_score


def test_ascvd_out_of_range_warns():
    r = calculators.ascvd_calculator(
        age=35,
        sex="male",
        race="white",
        total_cholesterol=200,
        hdl=50,
        systolic_bp=120,
        treated_hypertension=False,
        smoker=False,
        diabetes=False,
    )
    assert r.warnings


def test_timi_flags_unvalidated():
    r = calculators.timi_nstemi_calculator(age_65_or_older=True, positive_marker=True)
    assert r.source_status == "demo-unvalidated"
    assert r.score >= 2


def test_grace_marks_demo():
    r = calculators.grace_calculator(age=70, heart_rate=90, systolic_bp=120, creatinine_mg_dl=1.1)
    assert r.source_status == "demo-unvalidated"


def test_wells_pe_cutoff():
    r = calculators.wells_pe_calculator(dvt_signs=True)
    assert r.score == pytest.approx(3.0)
    assert r.risk_label == "PE unlikely"
    r_mid = calculators.wells_pe_calculator(dvt_signs=True, tachycardia=True)
    assert r_mid.score == pytest.approx(4.5)
    assert r_mid.risk_label == "PE likely"
    r2 = calculators.wells_pe_calculator(dvt_signs=True, pe_most_likely=True)
    assert r2.risk_label == "PE likely"


def test_egfr_kidney_stages():
    r = calculators.egfr_ckd_epi_2021(creatinine_mg_dl=1.0, age=40, sex="male")
    assert r.score > 90
    r2 = calculators.egfr_ckd_epi_2021(creatinine_mg_dl=4.0, age=70, sex="male")
    assert r2.score < 30


def test_bmi():
    r = calculators.bmi_calculator(weight_kg=80, height_cm=180)
    assert r.score == pytest.approx(24.7, abs=0.1)


# ---------------------------------------------------------------------------
# Catalogue completeness.
#
# The engine and the published catalogue are two files that must agree, and they
# stopped agreeing: `GET /calculators` documented 11 instruments while the
# registry executed 24. Thirteen were callable over HTTP and invisible to anyone
# who read the catalogue to find out what the platform could do — which is the
# whole purpose of a catalogue.
#
# These tests are the contract. They cannot check that a score is clinically
# right; they check that nothing is hidden and that what is promised is real.
# ---------------------------------------------------------------------------

from app.core.knowledge import get_kb  # noqa: E402


def test_every_executable_calculator_is_documented():
    documented = {c["key"] for c in get_kb().calculators}
    executable = set(calculators.REGISTRY)
    assert executable - documented == set(), (
        "these calculators run but are absent from the catalogue: "
        f"{sorted(executable - documented)}"
    )


def test_every_documented_calculator_is_executable():
    documented = {c["key"] for c in get_kb().calculators}
    executable = set(calculators.REGISTRY)
    assert documented - executable == set(), (
        "the catalogue promises calculators with no engine: "
        f"{sorted(documented - executable)}"
    )


def test_documented_inputs_are_real_engine_parameters():
    """A catalogue that names an input the engine does not take is a 422 in waiting."""
    import inspect

    offenders = []
    for entry in get_kb().calculators:
        params = set(inspect.signature(calculators.REGISTRY[entry["key"]]).parameters)
        if "kwargs" in params:
            continue
        extra = set(entry["inputs"]) - params
        if extra:
            offenders.append((entry["key"], sorted(extra)))
    assert offenders == [], f"documented inputs with no parameter: {offenders}"


def test_every_catalogue_entry_states_its_limits():
    """Population and limitation are the fields that stop a score being over-trusted."""
    for entry in get_kb().calculators:
        for field in (
            "name_en",
            "name_fa",
            "purpose_en",
            "purpose_fa",
            "population_en",
            "population_fa",
            "limitation_en",
            "limitation_fa",
            "guideline",
            "source_status",
        ):
            assert entry.get(field), f"{entry.get('key')} has no {field}"
        assert entry["source_status"] in {"standard-of-care", "demo-unvalidated"}, (
            f"{entry['key']} has an unrecognised source_status {entry['source_status']!r}"
        )


def test_unvalidated_calculators_say_so():
    """
    Three instruments here are approximations of published nomograms. They are
    allowed to exist. They are not allowed to describe themselves as validated,
    because a clinician reading the catalogue cannot otherwise tell.
    """
    known_demos = {"grace", "timi-nstemi", "apache2"}
    demos = {
        c["key"] for c in get_kb().calculators if c["source_status"] == "demo-unvalidated"
    }
    assert known_demos <= demos, (
        "these are demo approximations but are marked validated: "
        f"{sorted(known_demos - demos)}"
    )
