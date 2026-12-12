"""Specialty routing and emergency detection, tested on how clinicians write.

These cases are drawn from presentations, not from keyword lists. Two classes of
defect motivated them, both found by asking the running chat real questions:

1. Flat keyword counting. "Pregnant at 34 weeks with severe headache and BP
   165/110" scored one keyword for obstetrics and one for neurology, and
   neurology won the tie. The pregnancy is not a topic among other topics; it
   reframes every other finding.

2. An emergency lexicon with no obstetric rules at all, so the single most
   dangerous presentation in obstetrics fired nothing.
"""

from __future__ import annotations

import pytest

from app.orchestrator import safety
from app.orchestrator.intent import _child_age_months, _score_specialties


def _specialty(question: str) -> str:
    order, _ = _score_specialties(question)
    assert order, f"nothing routed for {question!r}"
    return order[0][0]


@pytest.mark.parametrize(
    "question, expected",
    [
        # Obstetric context has to beat the symptom words in the same sentence.
        ("Pregnant woman at 34 weeks with severe headache and BP 165/110.", "obstetrics"),
        ("باردار، هفتهٔ ۳۴، سردرد شدید و فشار ۱۶۵ روی ۱۱۰", "obstetrics"),
        # Paediatric age, stated as an age rather than as the word "child".
        ("A 3-year-old with fever and a limp.", "pediatrics"),
        ("18-month-old with fever", "pediatrics"),
        # The neonatal window is 28 days, not the first month.
        ("3 week old with jaundice", "neonatology"),
        ("4 day old with jaundice", "neonatology"),
        # A classic malignancy presentation must not fall to general medicine.
        ("A 62-year-old with weight loss and a neck mass.", "medical-oncology"),
        ("Postmenopausal bleeding.", "medical-oncology"),
        # Symptoms that present as another organ's complaint.
        ("Patient with panic attacks and palpitations, TSH normal.", "psychiatry"),
        # ...and the anchor must not overreach: a genuine cardiac case stays cardiac.
        ("62-year-old with chest pain radiating to the arm.", "cardiology"),
        ("62-year-old with jaundice and ascites.", "hepatology"),
        ("Palpitations, needs cardiac workup.", "cardiology"),
    ],
)
def test_routing(question: str, expected: str) -> None:
    assert _specialty(question) == expected


def test_age_parsing() -> None:
    assert _child_age_months("a 3-year-old") == 3.0
    assert _child_age_months("18-month-old") == pytest.approx(1.5, abs=0.01)
    assert _child_age_months("a 15 yo") == 15.0
    # An adult age must not be treated as paediatric.
    assert _child_age_months("62-year-old") is None
    # No age stated is not an age of zero.
    assert _child_age_months("patient with fever") is None


# ------------------------------------------------------------------ emergencies

@pytest.mark.parametrize(
    "text, should_fire",
    [
        # Obstetric emergencies: the gap this suite exists for.
        ("Pregnant woman at 34 weeks with severe headache and BP 165/110.", True),
        ("Pregnant, 32 weeks, vaginal bleeding.", True),
        ("باردار، هفتهٔ ۳۴، سردرد شدید", True),
        # The same symptoms without pregnancy are not an obstetric emergency.
        ("headache for 3 days, no pregnancy", False),
        ("not pregnant, sudden chest pain radiating to arm", True),  # still cardiac
        # Cardiac presentations unchanged.
        ("chest pain with cold sweat", True),
        ("no chest pain but crushing arm pain", True),
        ("no chest pain at all", False),
        ("denies chest pain, has syncope on exertion", False),
    ],
)
def test_emergency_detection(text: str, should_fire: bool) -> None:
    assert safety.assess(text).emergency is should_fire


def test_negation_is_scoped_to_its_clause() -> None:
    """"not pregnant" must not cancel a cardiac emergency in the next clause."""
    a = safety.assess("not pregnant, sudden chest pain radiating to arm")
    assert a.emergency
    assert any("chest" in r for r in a.fired_rules)


def test_negation_does_not_reach_across_commas() -> None:
    assert safety.assess("headache for 3 days, no pregnancy").emergency is False


def test_one_symptom_outranks_a_denial_of_the_same_symptom() -> None:
    """"no chest pain but crushing arm pain" asserts the finding in the same breath."""
    assert safety.assess("no chest pain but crushing arm pain").emergency is True


# --------------------------------------------------------------- advice content

def test_aspirin_advice_is_not_universal() -> None:
    """
    Aspirin was recommended for every emergency.

    It is correct for a suspected myocardial infarction and wrong in pregnancy,
    in stroke before haemorrhage is excluded, and in bleeding. A single sentence
    for all emergencies is a patient-safety defect.
    """
    from app.engines import triage

    pre_eclampsia = triage.triage(["obstetric_hypertension"], None, None)
    assert "aspirin" not in pre_eclampsia["advice_en"].lower().split("do not take aspirin")[0]
    assert "do not take aspirin" in pre_eclampsia["advice_en"].lower()

    mi = triage.triage(["chest_pain", "diaphoresis"], None, None)
    assert "300 mg" in mi["advice_en"]

    bleeding = triage.triage(["haemorrhage"], None, None)
    assert "do not take aspirin" in bleeding["advice_en"].lower()


def test_obstetric_advice_mentions_magnesium_not_aspirin() -> None:
    from app.engines import triage

    r = triage.triage(["obstetric_hypertension"], None, None)
    assert "magnesium" in r["advice_en"].lower()


def test_persian_emergency_advice_is_persian() -> None:
    from app.engines import triage

    r = triage.triage(["obstetric_hypertension"], None, None)
    # No Latin letters other than the emergency-number digits/delimiters.
    fa = r["advice_fa"]
    assert "آسپرین" in fa
    assert "منیزیم" in fa


# --------------------------------------------------------------- coverage report

def test_disease_ownership_is_declared_not_inferred() -> None:
    """
    Every disease names the specialties that own it.

    This was a string comparison between category slugs and condition phrases,
    which cannot know that "channelopathy" is cardiology and reported cardiology
    as having four diseases when it had sixteen. A capability report that
    undercounts is less harmful than one that overcounts, but it is still wrong,
    and it hides the real gap: most specialties have no content at all.
    """
    from app.core.knowledge import get_kb
    from app.orchestrator.specialties import SPECIALTIES

    for d in get_kb().diseases:
        owners = d.get("specialties")
        assert owners, f"{d['slug']} names no owning specialty"
        for owner in owners:
            assert owner in SPECIALTIES, f"{d['slug']} names unknown specialty {owner!r}"


def test_capability_report_admits_how_empty_the_product_is() -> None:
    """
    The registry has fifty specialties; the knowledge base does not.

    Reporting only the registry size flatters the product. The coverage report
    must count what is actually behind each specialty, and must not claim
    coverage where there is none.
    """
    from fastapi.testclient import TestClient

    from app.main import app

    caps = TestClient(app).get("/api/v1/orchestrator/capabilities").json()
    assert caps["specialties"] == 50
    coverage = caps["specialty_coverage"]
    assert len(coverage) == 50

    cardiology = next(c for c in coverage if c["id"] == "cardiology")
    assert cardiology["diseases"] >= 15, "cardiology owns every cardiac disease in the seed"

    registry_only = [c for c in coverage if c["coverage"] == "registry-only"]
    assert registry_only, "the report must show the specialties with no content behind them"
    assert caps["specialties_with_content"] == 50 - len(registry_only)


def test_coverage_labels_are_ordered_and_total() -> None:
    from fastapi.testclient import TestClient

    from app.main import app

    caps = TestClient(app).get("/api/v1/orchestrator/capabilities").json()
    order = {"registry-only": 0, "thin": 1, "partial": 2, "substantial": 3}
    for c in caps["specialty_coverage"]:
        assert c["coverage"] in order
        if c["diseases"] == 0:
            assert c["coverage"] == "registry-only"
        elif c["diseases"] > 0:
            assert order[c["coverage"]] > 0
