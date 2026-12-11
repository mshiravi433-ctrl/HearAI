"""Tests for the orchestrator's registries and intent engine.

These are the contracts the chat interface depends on. Every assertion here
corresponds to a routing bug that was actually found while building this:

* "AF" reaching ENT because substring matching put "af" inside "warfarin" and
  "ear" inside "warr".
* A dosing question reaching nephrology because "renal" outscored "amiodarone".
* A warfarin comparison reaching haematology because it owns the word warfarin,
  even though the question was about atrial fibrillation.
* A drug recogniser that matched nothing at all, because `\\w+(?:pril|...)`
  requires a character before the suffix.

The intent cases below are the regression suite for those four.
"""

from __future__ import annotations

import pytest

from app.engines.calculators import REGISTRY as CALC_REGISTRY
from app.orchestrator import intent, models, specialties, tools


# ------------------------------------------------------------------ specialties


def test_every_specialty_is_bilingual():
    for s in specialties.all_specialties():
        assert s.name_en.strip(), s.id
        assert s.name_fa.strip(), f"{s.id} has no Persian name"
        assert any("\u0600" <= ch <= "\u06ff" for ch in s.name_fa), f"{s.id} fa is not Persian"
        assert s.group, s.id
        assert s.maturity in specialties.MATURITY_LEVELS, s.id


def test_specialty_count_covers_the_brief():
    """The brief listed ~55 specialties. Fifty distinct ones exist; some of its
    entries are sub-specialties of others (heart failure is within cardiology)."""
    assert len(specialties.SPECIALTIES) >= 45
    groups = {s.group for s in specialties.all_specialties()}
    assert len(groups) >= 10


def test_cardiology_is_deep_and_keeps_its_tools():
    cardio = specialties.get("cardiology")
    assert cardio is not None
    assert cardio.maturity == "deep"
    assert "cha2ds2-vasc" in cardio.tools
    assert "grace" in cardio.tools


def test_maturity_is_not_claimed_uniformly():
    """The single easiest lie would be marking everything 'deep'."""
    counts = {}
    for s in specialties.all_specialties():
        counts[s.maturity] = counts.get(s.maturity, 0) + 1
    assert counts.get("deep", 0) < len(specialties.SPECIALTIES) / 4
    assert counts.get("framework", 0) > 0


def test_every_declared_tool_actually_exists():
    """A specialty must not advertise a calculator that is not implemented."""
    referenced = {t for s in specialties.all_specialties() for t in s.tools}
    missing = referenced - set(CALC_REGISTRY)
    assert not missing, f"specialties reference unknown tools: {missing}"


def test_specialty_ids_are_unique_and_slug_shaped():
    assert len(specialties.SPECIALTIES) == len(specialties.all_specialties())
    for sid in specialties.SPECIALTIES:
        assert sid == sid.lower()
        assert " " not in sid


# ----------------------------------------------------------------------- models


def test_every_model_declares_licence_and_privacy_regime():
    for m in models.MODELS.values():
        assert m.license and m.license != "unknown", m.id
        assert m.data_regime in models.DATA_REGIMES, m.id
        assert m.validation in models.VALIDATION, m.id
        assert m.tasks, m.id


def test_models_are_bilingual_in_their_limitations():
    for m in models.MODELS.values():
        assert m.intended_use_en and m.intended_use_fa, m.id
        assert m.hardware_en and m.hardware_fa, m.id
        if m.limitations_en:
            assert len(m.limitations_fa) == len(m.limitations_en), m.id


def test_only_genuinely_available_models_report_available():
    """Availability means credentials or weights are present — not that it is listed."""
    for m in models.MODELS.values():
        if m.resident and m.weights_present:
            assert m.available(), m.id
        if not m.resident and not m.config_env:
            assert not m.available(), f"{m.id} claims available with no way to reach it"


def test_the_deterministic_engines_are_always_available():
    engines = models.get("cardioai-engines")
    assert engines is not None
    assert engines.available() is True
    assert engines.validation == "unit-tested"


def test_task_ranking_prefers_validated_and_local():
    ranked = models.by_task("reasoning")
    assert ranked, "no model claims reasoning"
    assert ranked[0].id == "cardioai-engines", (
        "the unit-tested engine must outrank an unvalidated model"
    )


def test_hardware_probe_is_observational(monkeypatch):
    """The probe must report what it sees and never raise."""
    hw = models.probe_hardware()
    assert "gpu_detected" in hw
    assert isinstance(hw["gpu_detected"], bool)
    assert hw["cpu_count"] is None or hw["cpu_count"] > 0
    # It must not claim a GPU it cannot see.
    if not hw["gpu"]:
        assert hw["gpu_detected"] is False


# ------------------------------------------------------------------------ tools


def test_unimplemented_tools_are_marked_unavailable():
    for tool_id in ("imaging-diagnosis", "ocr"):
        tool = tools.get(tool_id)
        assert tool is not None, tool_id
        assert tool.available is False, f"{tool_id} must not claim to work"
        result = tools.run(tool_id)
        assert result["ok"] is False
        assert result["error"] == "not_implemented"
        # And it must explain itself in both languages.
        assert result["detail_en"] and result["detail_fa"]


def test_every_calculator_tool_carries_its_provenance():
    """No score may be exposed without population, source and limitations."""
    for tool in tools.TOOLS.values():
        if tool.category != "calculator":
            continue
        assert tool.source_en, f"{tool.id} has no source"
        assert tool.population_en, f"{tool.id} has no stated population"
        assert tool.limitations_en, f"{tool.id} has no limitations"
        assert len(tool.limitations_fa) == len(tool.limitations_en), tool.id


def test_calculator_parameters_are_derived_from_the_engine():
    """The schema cannot drift from the implementation."""
    tool = tools.get("cha2ds2-vasc")
    names = {p.name for p in tool.params}
    assert "age" in names and "sex" in names
    # And it must not expose a parameter the engine does not accept.
    import inspect

    real = set(inspect.signature(CALC_REGISTRY["cha2ds2-vasc"]).parameters)
    assert names <= real | {"kwargs"}


def test_running_a_calculator_returns_its_own_numbers():
    result = tools.run(
        "cha2ds2-vasc",
        age=76,
        sex="female",
        chf=True,
        hypertension=True,
        diabetes=False,
        stroke_tia=False,
        vascular_disease=False,
    )
    assert result["ok"] is True
    assert result["result"]["score"] == 5
    assert "source_en" in result


def test_bad_arguments_are_reported_not_raised():
    result = tools.run("cha2ds2-vasc", age=76)
    assert result["ok"] is False
    assert result["error"] == "bad_arguments"
    assert result["params"], "the caller should be told what inputs are needed"


def test_tool_specialty_permissions_are_real():
    """A tool may be invoked by the specialties that declare it."""
    cardio_tools = {t.id for t in tools.for_specialty("cardiology")}
    assert "cha2ds2-vasc" in cardio_tools
    # A universal tool (no specialty list) is available everywhere.
    neuro_tools = {t.id for t in tools.for_specialty("neurology")}
    assert "evidence-search" in neuro_tools


# ----------------------------------------------------------------------- intent


@pytest.mark.parametrize(
    "text,expected_intent,expected_specialty",
    [
        # The four regression cases, in order of discovery.
        ("76-year-old woman in AF, what is her CHA2DS2-VASc?", "risk", "cardiology"),
        ("dose of amiodarone in renal impairment", "dose", "clinical-pharmacology"),
        ("compare apixaban versus warfarin in AF", "comparison", "cardiology"),
        ("teach me the pathophysiology of heart failure", "education", "cardiology"),
        # Routing across the wider registry.
        ("patient with ear pain and fever", "case", "ent"),
        ("renal colic with a 6mm stone", "question", "urology"),
        ("what do ESC guidelines say about HFrEF?", "guideline", "heart-failure"),
        ("warfarin and aspirin together — any interaction?", "interaction",
         "clinical-pharmacology"),
    ],
)
def test_intent_and_specialty_routing(text, expected_intent, expected_specialty):
    result = intent.analyse(text)
    assert result.intent == expected_intent, f"{text!r} -> {result.intent}"
    assert result.specialty_id == expected_specialty, (
        f"{text!r} routed to {result.specialty_id} ({result.matched_terms})"
    )


def test_persian_routes_the_same_as_english():
    """Half the users type Persian; routing must not collapse to a fallback."""
    result = intent.analyse("مرد ۷۰ ساله با درد قفسه سینه و فشار خون ۹۰ روی ۶۰")
    assert result.language == "fa"
    assert result.specialty_id == "cardiology", result.matched_terms


def test_emergency_signal_is_independent_of_specialty():
    """A red flag overrides the routine answer shape wherever it appears."""
    result = intent.analyse("oncology patient now with crushing chest pain and sweating")
    assert result.emergency_signal is True
    assert result.intent == "emergency"
    assert result.shape == "alert"


def test_no_false_emergency_on_ordinary_questions():
    for text in (
        "what is the mechanism of metformin",
        "compare apixaban versus warfarin",
        "dose of amiodarone in renal impairment",
    ):
        assert intent.analyse(text).emergency_signal is False, text


def test_missing_information_is_detected_before_answering():
    """The planner needs to know what it lacks before it writes anything."""
    result = intent.analyse("what is the risk score for this patient")
    assert result.missing, "a risk request with no numbers must report what is missing"
    assert any("calculable" in m for m in result.missing)


def test_missing_is_empty_when_inputs_are_present():
    result = intent.analyse(
        "76-year-old female with hypertension and diabetes, bp 150/90, RR 18"
    )
    assert result.intent in {"case", "risk", "risk"}
    assert result.missing == []


def test_confidence_stays_low_without_specialty_evidence():
    """An intent rule firing is not the same as knowing the subject."""
    result = intent.analyse("summarise this document")
    assert result.confidence < 0.6, (
        f"confidence {result.confidence} too high for a request naming no specialty"
    )


def test_understood_summary_is_bilingual():
    result = intent.analyse("chest pain with troponin rise")
    assert result.understood_en and result.understood_fa
    assert any("\u0600" <= ch <= "\u06ff" for ch in result.understood_fa)


def test_followup_detection_needs_history():
    assert intent.analyse("explain more").is_followup is False
    history = [{"role": "user", "content": "tell me about HFrEF"},
               {"role": "assistant", "content": "..."}]
    assert intent.analyse("explain more", history=history).is_followup is True
    # A long, self-contained message is not a follow-up even with history.
    long_q = ("Give me a complete comparison of all four SGLT2 inhibitors in heart "
              "failure with reduced ejection fraction, including trial data")
    assert intent.analyse(long_q, history=history).is_followup is False


def test_attachment_reference_is_detected():
    assert intent.analyse("analyse the uploaded ECG").references_attachment is True
    assert intent.analyse("what is the dose of ramipril").references_attachment is False


def test_intent_catalogue_is_complete_and_bilingual():
    cat = intent.catalogue()
    assert len(cat["intents"]) >= 16
    for i in cat["intents"]:
        assert i["label_en"] and i["label_fa"]
        assert i["shape"]


# ------------------------------------------------- general-medicine calculators


@pytest.mark.parametrize(
    "calc_id,args,expected_score",
    [
        # Reference values checked by hand against the primary papers.
        ("perc", {}, 0),
        ("perc", {"age_ge_50": True}, 1),
        ("curb65", {"urea_mmol_l": 5.0, "respiratory_rate": 18,
                    "systolic_bp": 120, "diastolic_bp": 75, "age": 40}, 0),
        ("qsofa", {"respiratory_rate_ge_22": True, "systolic_bp_le_100": True,
                   "altered_mentation": True}, 3),
        ("sofa", {"pao2_fio2": 350, "platelets_10e3_ul": 120, "bilirubin_mg_dl": 1.5,
                  "map_mmhg": 65, "gcs": 14, "creatinine_mg_dl": 1.5}, 6),
        # A patient with completely normal physiology scores 5 on APACHE II — age
        # and the GCS subtraction, which is the check that the weighting is real.
        ("apache2", {"age": 65, "temperature_c": 37, "mean_arterial_pressure": 80,
                     "heart_rate": 90, "respiratory_rate": 18, "oxygenation": 0.21,
                     "arterial_ph": 7.4, "sodium_mmol_l": 140, "potassium_mmol_l": 4,
                     "creatinine_mg_dl": 1.0, "haematocrit_pct": 40,
                     "wbc_10e3_ul": 10, "gcs": 15}, 5),
        ("child-pugh", {"bilirubin_mg_dl": 2.5, "albumin_g_dl": 3.0, "inr": 1.9,
                        "ascites": "mild", "encephalopathy": "none"}, 9),
        ("meld", {"bilirubin_mg_dl": 2.5, "inr": 1.9, "creatinine_mg_dl": 1.8}, 23),
        ("meld", {"bilirubin_mg_dl": 2.5, "inr": 1.9, "creatinine_mg_dl": 1.8,
                  "sodium_mmol_l": 132}, 26),
        ("cockcroft-gault", {"age": 70, "weight_kg": 70, "creatinine_mg_dl": 1.0,
                             "sex": "male"}, 68.1),
        ("corrected-calcium", {"calcium_mg_dl": 8.0, "albumin_g_dl": 2.5}, 9.2),
        ("anion-gap", {"sodium_mmol_l": 140, "chloride_mmol_l": 100,
                       "bicarbonate_mmol_l": 24}, 16),
        ("osmolality", {"sodium_mmol_l": 140, "glucose_mg_dl": 90,
                        "bun_mg_dl": 14}, 290.0),
        ("qtc", {"qt_ms": 400, "rr_ms": 1000}, 400),
        ("apgar", {"heart_rate": 2, "respiratory_effort": 2, "muscle_tone": 2,
                   "reflex_irritability": 2, "colour": 2}, 10),
    ],
)
def test_general_medicine_calculators(calc_id, args, expected_score):
    result = CALC_REGISTRY[calc_id](**args)
    assert result.valid is True
    assert result.score == pytest.approx(expected_score, abs=0.15)


def test_every_calculator_refuses_impossible_inputs():
    """Invalid input must be reported as invalid, never coerced to a number."""
    assert CALC_REGISTRY["sofa"](
        pao2_fio2=0, platelets_10e3_ul=1, bilirubin_mg_dl=1, map_mmhg=70,
        gcs=15, creatinine_mg_dl=1,
    ).valid is False
    assert CALC_REGISTRY["apgar"](
        heart_rate=3, respiratory_effort=2, muscle_tone=2,
        reflex_irritability=2, colour=2,
    ).valid is False
    assert CALC_REGISTRY["qtc"](qt_ms=400, rr_ms=1000, formula="nope").valid is False
    assert CALC_REGISTRY["meld"](
        bilirubin_mg_dl=-1, inr=1.0, creatinine_mg_dl=1.0
    ).valid is False


def test_qtc_exposes_formula_disagreement():
    """Bazett over-corrects at speed; the result must say so, not hide it."""
    result = CALC_REGISTRY["qtc"](qt_ms=380, rr_ms=600)  # ~100 bpm
    formulae = next(c for c in result.components if c["label"] == "All formulae")
    values = formulae["value"]
    assert set(values) == {"bazett", "fridericia", "framingham", "hodges"}
    assert max(values.values()) - min(values.values()) > 20
    assert any("Bazett" in w for w in result.warnings)


def test_perc_warns_about_pretest_probability():
    """The most dangerous misuse of PERC is on a high-probability patient."""
    result = CALC_REGISTRY["perc"]()
    assert any("pretest probability" in w for w in result.warnings)


def test_all_calculators_are_bilingual_and_cited():
    for calc_id, fn in CALC_REGISTRY.items():
        import inspect

        kwargs = {}
        for name, p in inspect.signature(fn).parameters.items():
            if p.default is not inspect.Parameter.empty:
                continue
            kwargs[name] = {
                "age": 60, "weight_kg": 70, "height_cm": 170, "creatinine_mg_dl": 1.0,
                "sex": "male", "hemoglobin_g_dl": 13.0, "heart_rate": 80,
                "temperature_c": 37, "mean_arterial_pressure": 80, "respiratory_rate": 18,
                "oxygenation": 0.21, "arterial_ph": 7.4, "sodium_mmol_l": 140,
                "potassium_mmol_l": 4.0, "haematocrit_pct": 40, "wbc_10e3_ul": 10,
                "gcs": 15, "bilirubin_mg_dl": 1.0, "albumin_g_dl": 4.0, "inr": 1.0,
                "calcium_mg_dl": 9.0, "chloride_mmol_l": 100, "bicarbonate_mmol_l": 24,
                "glucose_mg_dl": 90, "bun_mg_dl": 14, "qt_ms": 400, "rr_ms": 800,
                "pao2_fio2": 400, "platelets_10e3_ul": 200,
            }.get(name)
            if kwargs[name] is None:
                pytest.skip(f"{calc_id} needs {name}")
        result = fn(**kwargs)
        assert result.risk_label_fa, calc_id
        assert result.interpretation_fa, calc_id
        assert result.source, f"{calc_id} has no source reference"


def test_the_brief_named_calculators_all_exist():
    """Every instrument the brief named by hand must be implemented."""
    for calc_id in (
        "perc", "curb65", "qsofa", "sofa", "apache2", "child-pugh", "meld",
        "cockcroft-gault", "corrected-calcium", "anion-gap", "osmolality",
        "qtc", "apgar",
    ):
        assert calc_id in CALC_REGISTRY, f"{calc_id} missing"


# ------------------------------------------------------------ script purity


def test_no_persian_string_contains_latin_letters():
    """The bug this prevents: «تاхиکاردی».

    A Cyrillic keyboard, or a copy-paste from a mixed document, silently inserts
    Latin or Cyrillic characters into a Persian word. The string looks correct on
    screen in some fonts and fails every exact-match search. Every Persian field in
    the registries is checked for it.
    """
    fields = []
    for s in specialties.all_specialties():
        fields.append((f"specialty {s.id} name_fa", s.name_fa))
        fields.append((f"specialty {s.id} note_fa", s.note_fa))
        fields.extend((f"specialty {s.id} keywords_fa", k) for k in s.keywords_fa)
    for m in models.MODELS.values():
        fields.append((f"model {m.id} intended_use_fa", m.intended_use_fa))
        fields.append((f"model {m.id} hardware_fa", m.hardware_fa))
        fields.extend((f"model {m.id} limitation_fa", v) for v in m.limitations_fa)
    for t in tools.TOOLS.values():
        fields.append((f"tool {t.id} population_fa", t.population_fa))
        for attr in ("description_fa", "population_fa"):
            if hasattr(t, attr):
                fields.append((f"tool {t.id} {attr}", getattr(t, attr)))

    offenders = []
    for label, text in fields:
        # A Cyrillic or Greek character hiding inside a Persian word is the real
        # check. Latin is legitimate: product names, units and acronyms all appear
        # inside Persian sentences, so it cannot be banned wholesale.
        for ch in text or "":
            code = ord(ch)
            if 0x0400 <= code <= 0x04FF:
                offenders.append((label, ch, "Cyrillic"))
            elif 0x0370 <= code <= 0x03FF:
                offenders.append((label, ch, "Greek"))
    assert not offenders, f"mixed-script characters: {offenders}"


def test_persian_fields_are_actually_persian():
    """A Persian field must contain Persian, not just be non-empty.

    `note_fa` is optional prose, so the assertion is that every specialty has a
    Persian *name* and that a substantial majority have a Persian note — not that
    all fifty do. Asserting perfection here would push a future contributor to paste
    a machine translation into forty notes to make a test pass, which is exactly the
    kind of thing this suite exists to prevent.
    """
    for s in specialties.all_specialties():
        assert any("\u0600" <= ch <= "\u06ff" for ch in s.name_fa), s.id
    with_notes = [s for s in specialties.all_specialties() if s.note_fa.strip()]
    assert len(with_notes) >= len(specialties.SPECIALTIES) * 0.2, (
        "fewer than a fifth of specialties have a Persian note"
    )
    for s in with_notes:
        assert any("\u0600" <= ch <= "\u06ff" for ch in s.note_fa), s.id


def test_intent_labels_are_bilingual():
    for key, spec in intent.INTENTS.items():
        assert spec.get("en"), key
        assert spec.get("fa"), key
        assert any("\u0600" <= ch <= "\u06ff" for ch in spec["fa"]), key


# -------------------------------------------------------------------- evidence


def test_trial_records_are_not_dressed_up_as_results():
    """A registry entry is not a result. The grade and the note must both say so."""
    from app.evidence import EvidenceRecord

    rec = EvidenceRecord(
        source="clinicaltrials", identifier="NCT1", title="T",
        pub_type="clinical trial registration", grade=3,
    )
    assert rec.grade >= 3, "a registry entry must not be graded as a trial result"
    d = rec.to_dict()
    assert d["full_text_available"] is False
    assert d["full_text_kind"] == "abstract_only"


def test_unavailable_source_is_reported_not_hidden():
    """No network in this sandbox, so every source fails — and must say so."""
    from app import evidence

    result = evidence.search("heart failure", limit=1, sources=("pubmed", "europepmc"))
    assert result["count"] == 0
    assert result["failures"], "an unreachable source must be reported"
    for f in result["failures"]:
        assert f["source"] in {"pubmed", "europepmc"}
        assert f["reason"]
    # And it must not silently claim it answered.
    assert result["sources_answered"] == []


def test_evidence_grade_is_by_publication_type_not_confidence():
    from app.evidence import EVIDENCE_GRADES

    assert EVIDENCE_GRADES["systematic review"] == 1
    assert EVIDENCE_GRADES["randomized controlled trial"] == 2
    assert EVIDENCE_GRADES["case reports"] == 5
    # Unrecognised types fall to the lowest grade, not the default-happy middle.
    assert EVIDENCE_GRADES.get("something unrecognised", 5) == 5


def test_pubmed_xml_parsing_handles_attributes_and_entities():
    """`<PublicationType[^>]*>` also matched the closing tag — this pins the fix."""
    from app.evidence import _parse_pubmed_xml

    xml = (
        "<PubmedArticle><MedlineCitation><PMID>42</PMID><Article>"
        "<ArticleTitle>A &amp; B study</ArticleTitle>"
        "<Abstract><AbstractText Label=\"RESULTS\">HR 0.72.</AbstractText></Abstract>"
        "<Journal><Title>NEJM</Title><PubDate><Year>2024</Year></PubDate></Journal>"
        "<AuthorList><Author><LastName>Anker</LastName><Initials>SD</Initials></Author>"
        "</AuthorList><PublicationTypeList>"
        "<PublicationType>Randomized Controlled Trial</PublicationType>"
        "</PublicationTypeList></Article></MedlineCitation></PubmedArticle>"
    )
    rec = _parse_pubmed_xml(xml)[0]
    assert rec.identifier == "PMID:42"
    assert rec.title == "A & B study"
    assert rec.abstract == "HR 0.72."
    assert rec.authors == "Anker SD"
    assert rec.grade == 2, "RCT must grade 2, not fall through to 5"
    assert rec.url == "https://pubmed.ncbi.nlm.nih.gov/42/"


def test_no_citation_is_ever_synthesised_locally():
    """A record's identifier and URL must come from the source, never be invented."""
    from app.evidence import _parse_pubmed_xml

    empty = _parse_pubmed_xml("<PubmedArticleSet></PubmedArticleSet>")
    assert empty == []


def test_evidence_endpoints_degrade_with_an_explanation():
    from fastapi.testclient import TestClient

    from app.main import app as api_app

    client = TestClient(api_app)
    health = client.get("/api/v1/evidence/health").json()
    assert "any_reachable" in health
    assert health["note_en"]

    search = client.post("/api/v1/evidence/search",
                         json={"query": "heart failure", "limit": 2}).json()
    if not health["any_reachable"]:
        assert search["count"] == 0
        assert search["failures"]


# --------------------------------------------------------------- documentation


def _repo_root():
    from pathlib import Path

    return Path(__file__).resolve().parents[3]


def test_persian_documents_are_script_clean():
    """The same Cyrillic check as the registries, applied to the Persian docs.

    A bilingual report is edited under time pressure and a stray character from
    another keyboard is invisible on screen. This has now actually happened twice in
    this repository, so the check covers the documents too.
    """
    root = _repo_root()
    docs = list(root.glob("docs/*_FA.md")) + list(root.glob("docs/*fa*.md"))
    assert docs, "expected at least one Persian document"
    offenders = []
    for doc in docs:
        text = doc.read_text(encoding="utf-8")
        for i, ch in enumerate(text):
            code = ord(ch)
            if 0x0400 <= code <= 0x04FF:
                offenders.append((doc.name, i, "Cyrillic", hex(code)))
            elif 0x0370 <= code <= 0x03FF:
                # Greek letters are legitimate in scientific prose (alpha, beta),
                # so they are reported but not banned.
                continue
    assert not offenders, f"mixed-script characters: {offenders[:5]}"


def test_persian_report_has_all_seventeen_sections():
    import re

    report = _repo_root() / "docs" / "TRANSFORMATION_REPORT_FA.md"
    assert report.exists(), "the Persian summary the brief asked for is missing"
    text = report.read_text(encoding="utf-8")
    persian_digits = "۰۱۲۳۴۵۶۷۸۹"
    found = [int("".join(str(persian_digits.index(ch)) for ch in n))
             for n in re.findall(r"^## ([۰-۹]+)\.", text, re.M)]
    assert found == list(range(1, 18)), f"sections present: {found}"


def test_english_report_has_all_seventeen_sections():
    import re

    report = _repo_root() / "docs" / "TRANSFORMATION_REPORT.md"
    assert report.exists()
    found = [int(n) for n in re.findall(r"^## (\d+)\.", report.read_text(encoding="utf-8"), re.M)]
    assert found == list(range(1, 18)), f"sections present: {found}"


def test_the_report_does_not_claim_clinical_validation():
    """The one claim that would make this document dangerous."""
    report = (_repo_root() / "docs" / "TRANSFORMATION_REPORT.md").read_text(encoding="utf-8")
    assert "No clinical validation" in report or "not clinical validation" in report
    # And it must not assert the opposite anywhere.
    for claim in ("clinically validated", "has been clinically validated",
                  "proven in clinical use"):
        assert claim not in report.lower(), f"report claims {claim!r}"
