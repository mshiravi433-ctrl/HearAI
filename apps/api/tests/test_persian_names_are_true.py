"""Guard: a Persian disease name must name the disease the code names.

`data/seed/icd10-names-fa.json` was harvested from Wikidata labels. Eleven of
its 1,497 entries were wrong in a way that renders confidently in the chat:

* `C51` (vulva), `C52` (vagina), `C53` (cervix) all carried «گارداسیل» — a
  vaccine brand. A clinician asking about cervical cancer was shown the name of
  a vaccine.
* `C20` (rectum) and `C21` (anus) carried «سرطان روده بزرگ» — colon cancer.
* `C73` (thyroid) carried «نئوپلاسم غدد درون‌ریز» — "endocrine neoplasm", the
  name of the whole chapter, not the gland.
* `C56` (ovary) carried «دیس‌ژرمینوما», `C40`/`C41` carried «استئوسارکوما»,
  `C49` «همانژیوپریسیتوما», `C37` «کارسینوم تیموس» — each one histology or a
  subtype presented as the name of the whole code.

These are not typos to be fixed one by one. They are a class: a label attached
to a code without checking that the label describes that code. So the guard is
structural, and it runs over every entry rather than over a list of known-bad
codes.

What the guard can prove automatically:
1. No name is a drug or vaccine brand (that is checkable).
2. No name is a *narrower* entity than the title when the title is a broad
   "Malignant neoplasm of X" — checkable because the name then uses a histology
   word the title does not contain.

What it cannot prove is translation quality in general; a human still has to
read the 1,486. What it does guarantee is that the two failure modes that
actually reached production cannot come back silently.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[3]
_SEED = _REPO / "data" / "seed"


def _names() -> dict[str, str]:
    raw = json.loads((_SEED / "icd10-names-fa.json").read_text(encoding="utf-8"))
    return raw["names"]


def _catalogue() -> dict[str, dict]:
    raw = json.loads((_SEED / "icd10-catalog.json").read_text(encoding="utf-8"))
    return {c["code"].upper(): c for c in raw["codes"]}


#: Product names that are not diseases. A Persian name containing one is wrong
#: by construction, whatever the reason it got there.
#: Matched as *whole names* or as an explicit brand, never as a substring:
#: «سرماخوردگی» is the common cold (a real disease containing «سرم») and
#: «انسولینما» is an insulinoma (a real tumour containing «انسولین»).
_BRANDS = ("گارداسیل", "واکسن", "آمپول", "کپسول", "استامینوفن", "ایبوپروفن", "متفورمین")
_BRAND_EXACT = ("گارداسیل", "واکسن", "سرم", "قرص", "کپسول", "انسولین")

#: Words naming one histology. If the title is a broad "Malignant neoplasm of
#: <organ>" and the Persian says one of these, the Persian is naming a subtype.
_HISTOLOGY = (
    "کارسینوم", "سارکوم", "لوسمی", "لنفوم", "ملانوم", "دیس‌ژرمینوما",
    "همانژیوپریسیتوما", "استئو", "نوروبلاستوم", "رتینوبلاستوم", "ویلمز",
    "مزوتلیوما", "گلیوبلاستوم", "پاپیلوما",
)


def test_no_persian_name_is_a_drug_or_vaccine() -> None:
    bad = {
        c: n
        for c, n in _names().items()
        if any(b in n for b in _BRANDS) or n.strip() in _BRAND_EXACT
    }
    assert not bad, f"drug/vaccine names attached to codes: {bad}"


def test_no_broad_neoplasm_code_carries_a_subtype_name() -> None:
    """`C56` is ovarian cancer; a name for dysgerminoma is not the code's name."""
    cat = _catalogue()
    bad = {}
    for code, name in _names().items():
        entry = cat.get(code.upper().replace(".", ""))
        if entry is None:
            continue
        title = entry["title"]
        if not title.startswith(("Malignant neoplasm of ", "Malignant neoplasm: ")):
            continue
        # "Malignant neoplasm: Liver cell carcinoma" is already specific, so a
        # histology word in the Persian is correct there. Only broad titles are
        # checked, and the test is whether the title itself already names one.
        if any(h.lower() in title.lower() for h in _HISTOLOGY):
            continue
        if any(h in name for h in _HISTOLOGY):
            bad[code] = (title, name)
    assert not bad, f"subtype name on a broad code: {bad}"


def test_no_persian_name_names_a_different_organ_than_the_title() -> None:
    """The `C20`/`C21` failure: a colon label on a rectum and an anus code."""
    cat = _catalogue()
    organs = {
        "rectum": "رکتوم",
        "anus": "مقعد",
        "vulva": "فرج",
        "vagina": "واژن",
        "thyroid": "تیروئید",
        "ovary": "تخمدان",
        "colon": "روده بزرگ",
    }
    bad = {}
    for code, name in _names().items():
        entry = cat.get(code.upper().replace(".", ""))
        if entry is None:
            continue
        title = entry["title"].lower()
        for eng, fa in organs.items():
            if eng not in title:
                continue
            if fa in name:
                continue
            # A different organ's name present instead is the failure.
            others = [f for e, f in organs.items() if e != eng and f in name]
            if others:
                bad[code] = (entry["title"], name, f"names {others[0]}, title says {eng}")
    assert not bad, f"wrong organ: {bad}"


def test_every_rejected_label_records_why() -> None:
    """A removed name leaves a reason behind, so the next harvest does not re-add it."""
    raw = json.loads((_SEED / "icd10-names-fa.json").read_text(encoding="utf-8"))
    rejected = raw.get("rejected") or {}
    assert len(rejected) >= 11, rejected
    for code, why in rejected.items():
        assert why and len(why) > 20, (code, why)
        assert code not in raw["names"], f"{code} is both rejected and present"


def test_coverage_metadata_matches_the_file() -> None:
    """The advertised coverage must be the real count, or the number is a claim."""
    raw = json.loads((_SEED / "icd10-names-fa.json").read_text(encoding="utf-8"))
    assert raw["coverage"]["with_persian_title"] == len(raw["names"])
    expected = round(len(raw["names"]) / raw["coverage"]["catalogue_codes"], 4)
    assert abs(raw["coverage"]["fraction"] - expected) < 1e-4


# --------------------------------------------------------------------------- #
# A Persian name we already hold must reach the reader
# --------------------------------------------------------------------------- #
#
# The reviewed alias file carried «سرطان کبد» for C22 and «سرطان تیروئید» for
# C73, and the dossier answered a Persian question with the Latin title anyway:
# `profile_from_icd` read only the translation file. A name that exists but is
# not shown is the same failure as a name that does not exist.

@pytest.mark.parametrize(
    "code,expected",
    [
        ("C22", "سرطان کبد"),
        ("C73", "سرطان تیروئید"),
        ("C56", "سرطان تخمدان"),
        ("C50", "سرطان پستان"),
    ],
)
def test_a_reviewed_persian_name_reaches_the_profile(code: str, expected: str) -> None:
    from app.integrations import disease_dossier as dd

    p = dd.resolve(code)
    assert p is not None
    assert p.get("name_fa") == expected, p.get("name_fa")


def test_the_translation_file_wins_over_an_alias_term() -> None:
    """The translation file is keyed to the exact code, so it is the first choice."""
    from app.integrations import disease_dossier as dd

    fa = dd._icd_fa()
    named = next((c for c, n in fa.items() if n and dd._alias_fa(c)), None)
    if named is None:
        pytest.skip("no code carries both a translation-file name and an alias term")
    p = dd.resolve(named)
    assert p is not None
    assert p.get("name_fa") == fa[named]
