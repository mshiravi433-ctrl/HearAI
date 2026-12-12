"""Every disease, every category: the seven sections, or a stated reason.

The request was «برای همه بیماری‌های همه کتگوری‌ها این ۷ بخش باشد». That is a
universal claim, so it cannot be tested by sampling the pleasant cases — the
eight authored dermatology profiles and a handful of catalogue codes. This file
runs the whole catalogue.

Two different universalities are being pinned, and they are easy to confuse:

* **Structural** — every one of the 12,246 ICD-10 codes resolves, gets all seven
  sections in contract order, carries a Persian title, and never raises. This is
  testable offline and it is tested exhaustively here.
* **Content** — a section is `sourced` rather than `not_available`. That depends
  on a live source answering, which this suite must not do (no network in CI) and
  which no design can promise: NCBI being down is not a defect in this code. So
  content tests stub the sources and assert the *routing* — that a disease with no
  authored profile still reaches every builder that can fill it.

The distinction matters because the product's honesty contract says an empty
section must say *why*. A catalogue disease whose literature is unreachable is a
`source_unreachable` fact, not a hole — and that is exactly what the offline run
proves: all seven sections answer, most of them with a reason.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.integrations import disease_dossier as dd
from app.integrations import disease_router

_SEED = Path(__file__).resolve().parents[3] / "data" / "seed"
_CATALOGUE = json.loads((_SEED / "icd10-catalog.json").read_text(encoding="utf-8"))["codes"]
_CODES = [str(c["code"]) for c in _CATALOGUE]

SEVEN = [
    "summary",
    "epidemiology",
    "treatment",
    "histopathology",
    "laboratory",
    "special_populations",
    "images",
]

#: The 22 ICD-10 chapters. A universal promise has to hold in every one of them,
#: so the per-chapter test below is parametrised on these rather than on a sample.
CHAPTERS = sorted({str(c.get("chapter", "")) for c in _CATALOGUE if c.get("chapter")})


# --------------------------------------------------------------------------- #
# Exhaustive: all 12,246 codes
# --------------------------------------------------------------------------- #

def test_the_catalogue_is_every_code_we_claim() -> None:
    assert len(_CODES) == 12246, f"catalogue shrank to {len(_CODES)}"
    assert len(set(_CODES)) == len(_CODES), "duplicate codes in the catalogue"


def test_every_code_in_every_chapter_resolves_to_a_named_disease() -> None:
    """All 12,246, not a sample.

    Runs in well under a second because resolution is a dict lookup over a file
    loaded once, which is the reason it can be exhaustive at all.
    """
    failures: list[str] = []
    for entry in _CATALOGUE:
        code = str(entry["code"])
        p = dd.resolve(code)
        if p is None:
            failures.append(f"{code}: did not resolve")
            continue
        if not p.get("name_en"):
            failures.append(f"{code}: no name_en")
        name = dd._query_name(p)
        if not name or len(name) < 4:
            failures.append(f"{code}: unusable query name {name!r}")
    assert failures == [], f"{len(failures)} failures: {failures[:10]}"


def test_every_code_produces_all_seven_sections_in_order_offline() -> None:
    """The structural promise, across the whole catalogue.

    Offline mode reads only local seed files, so this is the one exhaustive run
    that is both fast and hermetic. Every section must be present; none may be
    missing; the order is the contract.
    """
    for entry in _CATALOGUE:
        code = str(entry["code"])
        d = dd.build_dossier(code, live=False)
        assert d is not None, f"{code} produced no dossier"
        keys = [s["key"] for s in d["sections"]]
        assert keys == SEVEN, f"{code} returned {keys}"
        assert [s["order"] for s in d["sections"]] == [1, 2, 3, 4, 5, 6, 7], code
        for s in d["sections"]:
            assert s["status"] in ("sourced", "partial", "not_available"), (code, s["key"])
            if s["status"] == "not_available":
                assert s.get("reason") and s["reason"].get("code"), (
                    f"{code}/{s['key']} is empty and does not say why"
                )


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_all_seven_sections_exist_in_every_icd_chapter(chapter: str) -> None:
    """One test per chapter, so a regression names the chapter it broke.

    A single exhaustive test that fails reads as "the catalogue is broken"; a
    per-chapter failure reads as "chapter XIII is broken", which is the version
    that gets fixed.
    """
    codes = [str(c["code"]) for c in _CATALOGUE if str(c.get("chapter", "")) == chapter]
    assert codes, f"chapter {chapter} has no codes"
    for code in codes:
        d = dd.build_dossier(code, live=False)
        assert d is not None, code
        assert [s["key"] for s in d["sections"]] == SEVEN, code


def test_no_code_raises_through_the_router() -> None:
    """The router adds two steps that can throw: specialty inference and the
    source cross-check. Run all 12,246 through it, offline."""
    for entry in _CATALOGUE:
        code = str(entry["code"])
        result = disease_router.build_routed(code, live=False)
        assert result is not None, code
        assert [s["key"] for s in result.dossier["sections"]] == SEVEN, code
        # The twelve-step pipeline must always report twelve steps.
        assert [s.n for s in result.steps] == list(range(1, 13)), code


# --------------------------------------------------------------------------- #
# Content: every builder is reachable for a disease with no authored profile
# --------------------------------------------------------------------------- #

def _stub_sources(monkeypatch) -> None:
    """Answer every live call with one plausible item, offline.

    The point is not the content. It is that a catalogue disease — one with no
    curated rows anywhere — still reaches *every* builder that could fill a
    section. If a builder is secretly gated on an authored profile, this fails.
    """
    def fake_lit(query, *, page_size=5):
        return {
            "source": "europepmc",
            "ok": True,
            "hit_count": 1,
            "papers": [{
                "title": f"Study matching {query[:40]}",
                "url": "https://europepmc.org/article/MED/1",
                "year": "2026",
                "source": "europepmc",
            }],
            "fetched_at": "2026-12-11T00:00:00Z",
        }

    monkeypatch.setattr(dd, "_lit", fake_lit)
    monkeypatch.setattr(dd, "_lit_many", lambda queries, *, page_size=4: {
        k: fake_lit(k, page_size=page_size) for k in queries
    })
    monkeypatch.setattr(dd, "_fetch_json", lambda *a, **kw: (False, {}, "offline", 1))
    monkeypatch.setattr(dd, "_fetch_text", lambda *a, **kw: (False, "", "offline", 1))


@pytest.mark.parametrize("code", ["A00", "E11", "I50", "J45", "N18", "F32", "C50", "O80", "P07", "U07.1"])
def test_a_disease_with_no_authored_profile_fills_the_literature_sections(
    code: str, monkeypatch
) -> None:
    """Ten chapters, none dermatology, none authored.

    The five literature-driven sections must carry content. `summary` is the
    deliberate exception — it is authored prose, and a paper title is not a
    summary, so it says `no_curated_content` rather than filling itself.
    """
    _stub_sources(monkeypatch)
    d = dd.build_dossier(code, live=True)
    assert d is not None
    by_key = {s["key"]: s for s in d["sections"]}

    asserting = [
        "epidemiology", "treatment", "histopathology",
        "laboratory", "special_populations",
    ]
    empty = [k for k in asserting if by_key[k]["status"] == "not_available"]
    assert empty == [], f"{code}: these sections stayed empty despite live sources: {empty}"

    # `summary` is `partial`, not `not_available`: with no authored prose it
    # falls back to the classification row, which is true of the code but is not
    # a summary. It must never claim `sourced` on that basis alone.
    assert by_key["summary"]["status"] == "partial", by_key["summary"]["status"]
    assert by_key["summary"]["curated"][0]["provenance"] == "classification"


def test_the_persian_title_is_never_invented() -> None:
    """A Persian name is attached only where the translation file actually has one.

    Generating a Persian title would be the cheapest possible way to look like a
    bilingual product, and it is exactly what the contract forbids.
    """
    fa = dd._icd_fa()
    missing = 0
    for entry in _CATALOGUE[:4000]:
        code = str(entry["code"])
        p = dd.resolve(code)
        assert p is not None
        # Two reviewed sources can supply a Persian name: the translation file,
        # keyed to the exact code, and the alias file, where each term was
        # written against a specific code. A name from either is a name we hold.
        # Anything else — a generated string, a transliteration, a label
        # borrowed from a neighbouring code — is invention.
        expected = (
            fa.get(code)
            or fa.get(code.replace(".", ""))
            or dd._alias_fa(code)
        )
        if expected:
            assert p.get("name_fa") == expected, code
        else:
            assert not p.get("name_fa"), f"{code} has an invented Persian title"
            missing += 1
    assert missing > 0, "the fixture makes no claim if every code has a Persian title"


def test_a_section_that_is_empty_always_carries_a_reason_code() -> None:
    """Across the whole catalogue, offline — the honesty invariant."""
    allowed = {
        "no_curated_content", "source_unreachable", "not_indexed",
        "no_images_licensed", "no_matching_literature", "outside_scope", "live_only",
    }
    bad: list[str] = []
    for entry in _CATALOGUE[::37]:  # every 37th code: broad, still ~330 diseases
        code = str(entry["code"])
        d = dd.build_dossier(code, live=False)
        assert d is not None
        for s in d["sections"]:
            if s["status"] == "not_available":
                reason = (s.get("reason") or {}).get("code")
                if reason not in allowed:
                    bad.append(f"{code}/{s['key']}: {reason}")
                if not (s.get("reason") or {}).get("fa"):
                    bad.append(f"{code}/{s['key']}: no Persian reason")
    assert bad == [], bad[:10]


# --------------------------------------------------------------------------- #
# The reference chapter: what actually fills a section for an unauthored disease
# --------------------------------------------------------------------------- #
#
# Before this existed, only `laboratory` and `images` read the chapter, so a
# catalogue disease with a perfectly good StatPearls article beside it returned
# `no_curated_content` for summary and went paper-hunting for the rest.

from app.integrations import reference_sections as ref  # noqa: E402

#: A chapter as StatPearls actually writes one, reduced to headings + text.
_CHAPTER = (
    "<h2>Introduction</h2><p>" + "Diabetes mellitus is a chronic metabolic disorder. " * 6 + "</p>"
    "<h2>Epidemiology</h2><p>" + "Type 2 diabetes affects over 500 million adults globally. " * 6 + "</p>"
    "<h2>Pathophysiology</h2><p>" + "Beta-cell dysfunction and insulin resistance. " * 6 + "</p>"
    "<h2>Evaluation</h2><p>" + "Fasting plasma glucose of 126 or higher confirms. " * 6 + "</p>"
    "<h2>Treatment / Management</h2><p>" + "Metformin is first line unless contraindicated. " * 6 + "</p>"
    "<h2>Complications</h2><p>" + "Retinopathy, nephropathy, neuropathy. " * 6 + "</p>"
)


def _fake_chapter(monkeypatch) -> None:
    def fake_json(url, params=None, *, timeout=10.0):
        if "esearch" in url:
            return True, {"esearchresult": {"idlist": ["1"]}}, "", 5
        return True, {"result": {"1": {
            "accessionid": "NBK1", "title": "Type 2 Diabetes", "pubdate": "2026",
            "authors": [{"name": "A B"}]}}}, "", 5

    monkeypatch.setattr(dd, "_fetch_json", fake_json)
    monkeypatch.setattr(dd, "_fetch_text", lambda *a, **kw: (True, _CHAPTER, "", 9))
    monkeypatch.setattr(dd, "_lit", lambda q, page_size=5: {
        "source": "europepmc", "ok": False, "papers": [], "error": "offline"})
    monkeypatch.setattr(dd, "_lit_many", lambda qs, page_size=4: {
        k: {"source": "europepmc", "ok": False, "papers": [], "error": "offline"} for k in qs})


def test_every_section_has_a_heading_map_entry() -> None:
    """The map is the contract between a chapter and the seven sections."""
    assert set(ref.HEADING_MAP) == set(SEVEN)
    # images is deliberately unmapped: a heading is not a licensed photograph.
    assert ref.HEADING_MAP["images"] == ()
    for key, headings in ref.HEADING_MAP.items():
        if key != "images":
            assert headings, f"{key} has no candidate headings"


def test_a_real_chapter_fills_six_of_the_seven_sections(monkeypatch) -> None:
    """The number that matters: one fetch, six sections.

    `images` is the exception on purpose — it needs figures with a verified
    licence, and a paragraph about pathophysiology is not a photograph.
    """
    _fake_chapter(monkeypatch)
    d = dd.build_dossier("E11", live=True)
    assert d is not None
    filled = [s["key"] for s in d["sections"] if s["status"] != "not_available"]
    assert len(filled) == 6, f"only {filled} filled"
    assert "images" not in filled
    assert d["completeness"]["percent"] >= 71


def test_an_unauthored_disease_gains_content_from_its_chapter(monkeypatch) -> None:
    """The complaint this fixes: 0% for every disease outside the authored eight."""
    _fake_chapter(monkeypatch)
    for code in ("E11", "I50", "J45", "N18"):
        d = dd.build_dossier(code, live=True)
        assert d is not None
        assert d["completeness"]["percent"] > 0, f"{code} still has no content"


def test_a_chapter_heading_never_fills_the_wrong_section(monkeypatch) -> None:
    """`histopathology` must not be filled from a Treatment heading.

    The mapping is by name, not by position, and a chapter without the heading
    reports the section empty rather than borrowing a neighbour's text.
    """
    chapter = ("<h2>Introduction</h2><p>" + "Overview text here. " * 10 + "</p>"
               "<h2>Treatment / Management</h2><p>" + "Give the drug. " * 10 + "</p>")
    monkeypatch.setattr(dd, "_fetch_json", lambda *a, **kw: (True, {
        "esearchresult": {"idlist": ["1"]},
        "result": {"1": {"accessionid": "NBK1", "title": "X", "pubdate": "2026"}},
    }, "", 5))
    monkeypatch.setattr(dd, "_fetch_text", lambda *a, **kw: (True, chapter, "", 9))
    monkeypatch.setattr(dd, "_lit", lambda q, page_size=5: {
        "source": "europepmc", "ok": False, "papers": [], "error": "offline"})
    monkeypatch.setattr(dd, "_lit_many", lambda qs, page_size=4: {
        k: {"source": "europepmc", "ok": False, "papers": [], "error": "offline"} for k in qs})

    d = dd.build_dossier("E11", live=True)
    by_key = {s["key"]: s for s in d["sections"]}
    assert by_key["summary"]["status"] != "not_available"
    assert by_key["treatment"]["status"] != "not_available"
    assert by_key["histopathology"]["status"] == "not_available"
    assert by_key["epidemiology"]["status"] == "not_available"


def test_a_stub_heading_is_not_treated_as_content() -> None:
    """A two-word paragraph under a heading must not mark a section sourced."""
    class FakeCtx:
        def chapter(self):
            return {"ok": True, "sections": {"epidemiology": "Rare."}}
        def statpearls(self):
            return {"ok": True, "title": "X", "chapter_url": "u", "pubdate": "2026"}

    assert ref.fill_section("epidemiology", FakeCtx(), p={}) is None


def test_text_is_cut_at_a_sentence_boundary_not_mid_word() -> None:
    """A section that dumps a whole chapter stops being a summary, but cutting
    mid-sentence misquotes the source."""
    long_text = ("This is a complete sentence. " * 200).strip()

    class FakeCtx:
        def chapter(self):
            return {"ok": True, "sections": {"treatment": long_text}}
        def statpearls(self):
            return {"ok": True, "title": "X", "chapter_url": "u", "pubdate": "2026"}

    item = ref.fill_section("treatment", FakeCtx(), p={}, limit=500)
    assert item is not None
    assert len(item["text_en"]) <= 500
    assert item["text_en"].endswith("."), "cut mid-sentence"


def test_english_reference_text_is_disclosed_as_english() -> None:
    """The chapter is English. A Persian reader is told so, not handed machine
    translation dressed as authored Persian."""
    class FakeCtx:
        def chapter(self):
            return {"ok": True, "sections": {"introduction": "Clinical text. " * 20}}
        def statpearls(self):
            return {"ok": True, "title": "X", "chapter_url": "u", "pubdate": "2026"}

    item = ref.fill_section("summary", FakeCtx(), p={})
    assert item is not None
    assert item["language"] == "en"


# --------------------------------------------------------------------------- #
# The search term: a wrong query looks exactly like no evidence
# --------------------------------------------------------------------------- #
#
# A `no_matching_literature` result is indistinguishable in the UI from "the
# literature genuinely has nothing". When the query itself is malformed, the
# product reports a fact about the world that is really a fact about our string.
# That is why this is an exhaustive test rather than a spot check.

_BAD_QUALIFIERS = (
    " without ", " with ", ", unspecified", " due to ",
    " not elsewhere classified", " in diseases classified elsewhere",
)


def test_no_query_name_carries_a_qualifier_an_index_cannot_match() -> None:
    """All 12,246 titles, after cleaning.

    "Type 2 diabetes mellitus without complications" used to go to Europe PMC
    verbatim and match nothing — 1,352 titles carried a `with`/`without` tail.
    """
    offenders: list[str] = []
    for entry in _CATALOGUE:
        code = str(entry["code"])
        name = dd._query_name(dd.resolve(code))
        low = f" {name.lower()} "
        for bad in _BAD_QUALIFIERS:
            if bad in low:
                offenders.append(f"{code}: {name!r} contains {bad!r}")
    assert offenders == [], f"{len(offenders)} unclean query names: {offenders[:8]}"


def test_every_query_name_is_long_enough_to_search() -> None:
    short = [
        (str(c["code"]), dd._query_name(dd.resolve(str(c["code"]))))
        for c in _CATALOGUE
        if len(dd._query_name(dd.resolve(str(c["code"])))) < 4
    ]
    assert short == [], short[:10]


def test_a_subtype_collapses_to_its_parent_disease() -> None:
    """`A00.0` and `A00.1` are two cholera biovars; both must search "Cholera"."""
    assert dd._query_name(dd.resolve("A00.0")) == "Cholera"
    assert dd._query_name(dd.resolve("A00.1")) == "Cholera"
    assert dd._query_name(dd.resolve("E11.9")) == "Type 2 diabetes mellitus"


def test_query_cleaning_never_invents_a_word() -> None:
    """Every word in the cleaned name came from the title.

    Cleaning may drop a qualifier and turn a colon into a space; it may not
    reorder or add. A query name that reads better but says something the title
    did not is a fabricated clinical statement.
    """
    for entry in _CATALOGUE[::53]:
        code = str(entry["code"])
        title = str(entry["title"])
        cleaned = dd._query_name(dd.resolve(code))
        # `Open wound of finger(s)` cleans to `Open wound of finger`. Dropping
        # the plural marker is a normalisation, not an invented word, so both
        # sides are compared with a trailing plural stripped. The first version
        # stripped it from the title only, which made "fevers" and "infections"
        # look invented when they were the title's own words.
        def norm(word: str) -> str:
            return word.lower().strip(" ,;:()").removesuffix("s")

        title_words = {norm(w) for w in title.replace("(s)", "s").split()}
        for word in cleaned.split():
            assert norm(word) in title_words, (
                f"{code}: {word!r} is not in the title {title!r}"
            )


# --------------------------------------------------------------------------- #
# The classification floor
# --------------------------------------------------------------------------- #
#
# When no live source answers, a catalogue disease used to show seven empty
# sections. Every one of them correctly stated a reason, and the page still read
# as broken. The classification row gives the reader something true to orient by
# — and, crucially, it is a fact about the *code*, not a claim about the disease.

def test_every_code_can_state_its_place_in_the_classification() -> None:
    """All 12,246. This is the only statement true of every code."""
    missing: list[str] = []
    for entry in _CATALOGUE:
        code = str(entry["code"])
        row = dd.classification_row(dd.resolve(code))
        if row is None:
            missing.append(code)
            continue
        assert row["provenance"] == "classification", code
        assert row["source"], code
        assert row["text_en"], code
    assert missing == [], f"{len(missing)} codes have no classification row: {missing[:10]}"


def test_the_classification_row_is_composed_only_of_catalogue_strings() -> None:
    """The guard against the obvious temptation.

    It would be easy to let this row drift into a summary — add a symptom, a
    prognosis, a treatment. Then 12,246 diseases would appear to have authored
    content and the product would be lying at scale.

    Checking the finished text for clinical vocabulary does not work: the WHO's
    own block titles contain "symptomatic", "drug-induced" and "without
    complication", and a guard that fires on the source's words would have to be
    weakened until it guarded nothing. So the check is structural instead —
    every fragment of the row must come from the catalogue verbatim. If a later
    change adds a sentence about symptoms, it cannot survive this.
    """
    raw = json.loads((_SEED / "icd10-catalog.json").read_text(encoding="utf-8"))
    # Titles and codes both, because the row quotes the block range (`E10-E14`)
    # as well as its title, and both are catalogue strings rather than prose.
    catalogue_text = " ".join(
        [str(c.get("title", "")) for c in _CATALOGUE]
        + [str(c.get("block", "")) for c in _CATALOGUE]
        + [str(c.get("code", "")) for c in raw.get("blocks", [])]
        + [str(c.get("title", "")) for c in raw.get("blocks", [])]
        + [str(c.get("title", "")) for c in raw.get("chapters", [])]
        # The roman numeral is the chapter's own identifier, quoted as-is.
        + [str(c.get("roman", "")) for c in raw.get("chapters", [])]
    ).lower()

    for entry in _CATALOGUE[::29]:
        code = str(entry["code"])
        row = dd.classification_row(dd.resolve(code))
        assert row is not None

        # Drop the structural scaffolding the builder supplies — the code, the
        # labels "Chapter"/"block", and the separators — and every remaining
        # fragment must be a catalogue string.
        text = row["text_en"]
        fragments = (
            text.replace("Chapter ", "|").replace("block ", "|")
            .replace(" — ", "|").replace("; ", "|").replace(" · ", "|")
            .split("|")
        )
        for frag in fragments:
            frag = frag.strip().lower()
            if not frag or frag == code.lower():
                continue
            assert frag in catalogue_text, (
                f"{code}: the classification row contains text that is not in the "
                f"catalogue: {frag!r}"
            )


def test_the_classification_row_names_the_official_hierarchy() -> None:
    """The row must match the catalogue, not a paraphrase of it."""
    row = dd.classification_row(dd.resolve("E11"))
    assert row is not None
    assert "Chapter IV" in row["text_en"]
    assert "E10-E14" in row["text_en"]
    assert "Diabetes mellitus" in row["text_en"]


def test_an_offline_catalogue_disease_is_no_longer_entirely_empty() -> None:
    """The regression this fixes: 99.8% of sections were empty offline."""
    filled = 0
    for entry in _CATALOGUE[::61]:
        code = str(entry["code"])
        d = dd.build_dossier(code, live=False)
        assert d is not None
        if any(s["status"] != "not_available" for s in d["sections"]):
            filled += 1
    total = len(_CATALOGUE[::61])
    assert filled == total, f"only {filled}/{total} have any content offline"


def test_the_offline_summary_is_marked_partial_not_sourced() -> None:
    """One classification row is not a summary, so the section says `partial`."""
    d = dd.build_dossier("E11", live=False)
    by_key = {s["key"]: s for s in d["sections"]}
    assert by_key["summary"]["status"] == "partial"
    assert by_key["summary"]["curated"][0]["provenance"] == "classification"
    # And it must explain itself, because a reader would otherwise take it for
    # an authored summary.
    assert by_key["summary"]["note_fa"]
    assert by_key["summary"]["note_en"]


def test_the_persian_row_does_not_machine_translate_official_titles() -> None:
    """The Persian classification row says what it is, and no more.

    It assembles the code, the translated disease name, and the *structure*
    ("فصل IV، بلوک E10-E14"). The WHO's chapter and block titles are not
    translated in this repository, so the row labels them "(انگلیسی)" and quotes
    them as-is. Inventing Persian for them would be a fabricated clinical
    statement at catalogue scale.
    """
    row = dd.classification_row(dd.resolve("E11"))
    assert row is not None
    fa = row["text_fa"]
    assert "دیابت نوع ۲" in fa, "the translated disease name is missing"
    assert "فصل IV" in fa and "بلوک E10-E14" in fa, "the structure is missing"
    assert "عنوان رسمی (انگلیسی)" in fa, "the English disclosure is missing"
    # The official title appears verbatim, not translated.
    assert "Diabetes mellitus" in fa


def test_a_code_without_a_persian_name_gets_no_fabricated_persian_row() -> None:
    """An empty Persian field is honest; a made-up one is not."""
    fa_map = dd._icd_fa()
    untranslated = [
        str(c["code"]) for c in _CATALOGUE if not fa_map.get(str(c["code"]))
    ]
    assert untranslated, "fixture assumption broken: every code has a Persian title"
    code = untranslated[0]
    row = dd.classification_row(dd.resolve(code))
    assert row is not None
    assert row["text_fa"] == ""
    assert row["text_en"], "the English row must still be present"


def test_the_persian_row_never_contains_an_english_sentence_unlabelled() -> None:
    """Every Latin-script run in the Persian row must sit after the label."""
    import re

    row = dd.classification_row(dd.resolve("C50"))
    assert row is not None
    fa = row["text_fa"]
    marker = "عنوان رسمی (انگلیسی)"
    assert marker in fa
    before, _sep, after = fa.partition(marker)
    # Before the label: only the code, the Persian name, and the acronym "ICD-10"
    # itself. Any other Latin run would be English prose a Persian reader was
    # not warned about.
    latin_before = [w for w in re.findall(r"[A-Za-z]{3,}", before) if w not in ("ICD",)]
    assert latin_before == [], (
        f"unlabelled English before the disclosure marker: {latin_before}"
    )
