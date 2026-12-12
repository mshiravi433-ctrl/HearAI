"""Which disease is this chat turn about?

The detector decides whether seven clinical sections appear under an answer, so
both directions of error are expensive:

* a **false positive** bolts a dossier onto a question that is not about a
  disease — a drug-dose question, a procedure question, a general query;
* a **false negative** leaves the physician without the sections they asked for.

The tests below are mostly false-positive tests, because that is the direction
that damages the product rather than merely disappointing it.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.orchestrator import disease_detect as dd

_SEED = Path(__file__).resolve().parents[3] / "data" / "seed"


# --------------------------------------------------------------------------- #
# The core contract
# --------------------------------------------------------------------------- #

def test_a_named_disease_is_detected_in_english() -> None:
    m = dd.detect("What is first-line treatment for atopic dermatitis?")
    assert m is not None
    assert m.identifier == "atopic-dermatitis"
    assert m.source == "authored"


def test_a_named_disease_is_detected_in_persian() -> None:
    m = dd.detect("درمان پسوریازیس چیست؟")
    assert m is not None
    assert m.identifier == "plaque-psoriasis"


def test_an_explicit_icd_code_wins_over_every_name() -> None:
    """A typed code is unambiguous, so it is not second-guessed by a name match."""
    m = dd.detect("patient with L40.0 — what now?")
    assert m is not None
    assert m.icd10 == "L40.0"
    assert m.source == "catalogue"


def test_a_disease_outside_dermatology_is_detected() -> None:
    """The detector is not a dermatology detector."""
    for question, expected in [
        ("how do I manage type 2 diabetes?", "E11"),
        ("copd exacerbation protocol", "J44"),
        ("breast cancer screening interval", "C50"),
        ("سردرد مزمن", "R51"),
        ("my patient has hypertension", "I10"),
    ]:
        m = dd.detect(question)
        assert m is not None, question
        assert m.identifier == expected, (question, m.identifier)


# --------------------------------------------------------------------------- #
# False positives — the expensive direction
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize(
    "question",
    [
        "What is the dose of amoxicillin?",
        "how to measure blood pressure correctly",
        "how do I insert a cannula",
        "what is the normal range for creatinine",
        "please summarise this discharge letter",
        "follow up visit",
        "pregnancy test",
        "",
        "   ",
        "painting the clinic walls",
    ],
)
def test_a_question_without_a_disease_gets_no_dossier(question: str) -> None:
    assert dd.detect(question) is None, f"false positive on {question!r}"


def test_a_word_that_heads_an_icd_title_but_is_not_a_disease_is_ignored() -> None:
    """`pregnancy` heads Z32.0 and must not hijack a question about asthma.

    This was a real defect: a morphology rule stripped "type 2" from titles and
    turned "Encounter for pregnancy test" into the bare term "pregnancy", which
    then matched "asthma in pregnancy" and produced a dossier for a pregnancy
    code instead of for asthma.
    """
    m = dd.detect("asthma in pregnancy")
    assert m is not None
    assert m.identifier == "J45", f"resolved to {m.identifier} ({m.matched_term})"


def test_a_longer_disease_name_beats_a_shorter_one() -> None:
    """Longest match wins, so a specific phrase is not shadowed by a general word."""
    m = dd.detect("chronic kidney disease stage 3 management")
    assert m is not None
    assert "kidney" in m.name_en.lower()


# --------------------------------------------------------------------------- #
# Precedence
# --------------------------------------------------------------------------- #

def test_an_authored_profile_beats_a_catalogue_alias_for_the_same_word() -> None:
    """Curated content must win: the reader should get the richest dossier."""
    m = dd.detect("psoriasis management")
    assert m is not None
    assert m.identifier == "plaque-psoriasis"
    assert m.source == "authored"


def test_the_same_disease_resolves_the_same_way_whatever_the_punctuation() -> None:
    a = dd.detect("atopic dermatitis")
    b = dd.detect("atopic dermatitis?")
    c = dd.detect("Atopic Dermatitis.")
    assert a and b and c
    assert a.identifier == b.identifier == c.identifier


# --------------------------------------------------------------------------- #
# The alias file is data, and data can be wrong
# --------------------------------------------------------------------------- #

def test_every_alias_names_a_real_code() -> None:
    """A typo in the alias file would be an invisible false negative.

    `A90` was written for dengue and does not exist in this catalogue; the real
    code is `A97`. The detector skips an unknown code so it cannot crash, which
    would have hidden the mistake — so the mistake is pinned here instead.
    """
    catalogue = {
        str(c["code"]).upper().replace(".", "")
        for c in json.loads((_SEED / "icd10-catalog.json").read_text(encoding="utf-8"))["codes"]
    }
    aliases = json.loads((_SEED / "disease-aliases.json").read_text(encoding="utf-8"))["aliases"]
    unknown = [a["code"] for a in aliases if a["code"].upper().replace(".", "") not in catalogue]
    assert unknown == [], f"alias file names codes that do not exist: {unknown}"


def test_the_alias_file_covers_many_specialties() -> None:
    """The point of the file is reach beyond dermatology, so breadth is the test."""
    aliases = json.loads((_SEED / "disease-aliases.json").read_text(encoding="utf-8"))["aliases"]
    specialties = {a["specialty"] for a in aliases}
    assert len(specialties) >= 15, f"only {len(specialties)} specialties covered"
    for required in ("cardiology", "endocrinology", "neurology", "oncology", "psychiatry", "dermatology"):
        assert required in specialties


def test_every_alias_term_actually_resolves() -> None:
    """A term that the index cannot match is dead weight that looks like coverage."""
    aliases = json.loads((_SEED / "disease-aliases.json").read_text(encoding="utf-8"))["aliases"]
    misses: list[str] = []
    for alias in aliases:
        for term in list(alias.get("terms_en") or []) + list(alias.get("terms_fa") or []):
            m = dd.detect(f"management of {term}")
            if m is None:
                misses.append(f"{term} -> nothing")
            elif m.icd10 and alias["code"].upper().replace(".", "") != m.icd10.upper().replace(".", ""):
                # A different code is acceptable only when a richer authored
                # profile answered first, which is the intended precedence.
                if m.source != "authored":
                    misses.append(f"{term} -> {m.identifier}, expected {alias['code']}")
    assert misses == [], misses


def test_the_index_is_built_once(monkeypatch) -> None:
    """Detection runs on every chat turn, so it must not rebuild the index."""
    dd._keyword_index.cache_clear()
    first = dd.index_size()
    second = dd.index_size()
    assert first == second
    assert first > 1000


# --------------------------------------------------------------------------- #
# Shape
# --------------------------------------------------------------------------- #

def test_the_match_serialises_for_the_api() -> None:
    m = dd.detect("atopic dermatitis")
    assert m is not None
    d = m.as_dict()
    assert set(d) == {"identifier", "name_en", "name_fa", "icd10", "matched_term", "source"}
    assert d["name_fa"], "a matched disease must carry its Persian name when one exists"


# --------------------------------------------------------------------------- #
# The spoken name of a coded neoplasm
# --------------------------------------------------------------------------- #
#
# ICD-10 codes cancers as "Malignant neoplasm of X". Nobody says that. Eleven
# common cancers matched nothing because the catalogue held the coding form
# only, and a patient chart saying "thyroid cancer" produced no dossier at all.

@pytest.mark.parametrize(
    "question,expected",
    [
        ("thyroid cancer", "C73"),
        ("stomach cancer", "C16"),
        ("liver cancer", "C22"),
        ("kidney cancer", "C64"),
        ("bladder cancer", "C67"),
        ("ovarian cancer", "C56"),
        ("pancreatic cancer", "C25"),
        ("skin cancer", "C44"),
        ("cervical cancer", "C53"),
        ("oral cancer", "C06"),
        ("bone cancer", "C40"),
        ("brain tumour", "C71"),
        ("anal cancer", "C21"),
    ],
)
def test_the_spoken_form_of_a_cancer_resolves(question: str, expected: str) -> None:
    m = dd.detect(question)
    assert m is not None, question
    assert m.identifier.upper().startswith(expected), (question, m.identifier)


def test_a_bare_category_is_not_a_disease() -> None:
    """ "Carcinoma in situ" and "malignant neoplasm" are containers, not diseases.

    Indexing either made every `in situ` question resolve to whichever code
    sorted first — "carcinoma in situ of cervix" produced D00.0, the lip. The
    head of a colon-qualified title names a category, so it is never a term.
    """
    for question in ("cancer", "malignant neoplasm", "carcinoma in situ", "benign neoplasm"):
        assert dd.detect(question) is None, question


def test_a_cervical_carcinoma_in_situ_is_not_an_oral_one() -> None:
    """The defect that made the category check necessary."""
    m = dd.detect("carcinoma in situ of cervix")
    assert m is not None
    assert m.identifier.upper().startswith("D06"), (
        f"resolved to {m.identifier} ({m.name_en}) — the lip, not the cervix"
    )


def test_the_reversal_does_not_invent_phrases_for_multi_site_titles() -> None:
    """A title listing several sites is not reversed into a phrase nobody writes."""
    terms = dd._catalogue_terms("Malignant neoplasm of liver and intrahepatic bile ducts")
    assert "liver cancer" in terms
    for term in terms:
        assert "bile ducts cancer" not in term


def test_a_question_about_cancer_in_general_still_gets_no_dossier() -> None:
    for question in (
        "cancer screening guidelines",
        "my patient is worried about cancer",
        "how to measure blood pressure",
        "what is the dose of amoxicillin",
    ):
        assert dd.detect(question) is None, question


def test_a_two_character_persian_disease_name_resolves() -> None:
    """«سل» is tuberculosis. The three-character floor was a Latin rule.

    It was applied to every script, so the Persian word for one of the most
    common diseases in the world matched nothing while an English spelling of
    the same disease worked.
    """
    m = dd.detect("سل")
    assert m is not None
    assert m.identifier.upper().startswith("A15"), m.identifier


def test_the_latin_two_letter_rule_still_holds() -> None:
    """The floor stays for Latin, where "mi", "ms" and "pe" are ordinary words."""
    for question in ("mi", "ms", "pe", "af"):
        assert dd.detect(question) is None, question


def test_a_detected_cancer_carries_its_persian_name() -> None:
    """A name held in the reviewed alias file must reach the match, not just the row."""
    for question, expected in (("سرطان تیروئید", "C73"), ("سرطان کبد", "C22")):
        m = dd.detect(question)
        assert m is not None, question
        assert m.identifier.upper().startswith(expected), m.identifier
        assert m.name_fa, f"{question} matched {m.identifier} with no Persian name"
