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
