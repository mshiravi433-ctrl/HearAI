"""The seven-section dossier: fixed keys, honest gaps, no invented content.

The contract these tests pin is narrow and deliberate:

* every disease returns exactly the same seven sections, in the same order;
* a section with no content says *why*, in both languages;
* a live source that fails is reported as a failure, not silently replaced by
  seeded text that would then look current;
* the resolver never guesses — a query that matches nothing is a 404.

Network calls are never made here. `_fetch_json`/`_fetch_text` are monkeypatched
or the dossier is built with `live=False`, so the suite is hermetic and fast.
"""

from __future__ import annotations

import pytest

from app.integrations import disease_dossier as dd

SEVEN = [
    "summary",
    "epidemiology",
    "treatment",
    "histopathology",
    "laboratory",
    "special_populations",
    "images",
]


# --------------------------------------------------------------------------- #
# The contract
# --------------------------------------------------------------------------- #

def test_the_seven_sections_are_fixed_and_ordered() -> None:
    assert list(dd.SECTION_KEYS) == SEVEN
    assert [s["order"] for s in dd.SECTIONS] == ["1", "2", "3", "4", "5", "6", "7"]


def test_persian_titles_match_the_requested_wording() -> None:
    """The user named these headings; they are not paraphrased."""
    titles = {s["key"]: s["title_fa"] for s in dd.SECTIONS}
    assert titles["summary"] == "خلاصه بیماری"
    assert titles["epidemiology"] == "اپیدمیولوژی"
    assert titles["treatment"] == "پروتکل درمانی"
    assert titles["histopathology"] == "بافت‌شناسی"
    assert titles["laboratory"] == "آزمایشات بیماری"
    assert titles["special_populations"] == "گسترش در جمعیت خاص"
    assert titles["images"] == "عکس"


def test_section_index_exposes_the_contract_and_reasons() -> None:
    idx = dd.section_index()
    assert idx["count"] == 7
    assert [s["key"] for s in idx["sections"]] == SEVEN
    assert all(isinstance(s["order"], int) for s in idx["sections"])
    # Every code a caller can receive has a bilingual sentence behind it.
    for reason in idx["reasons"]:
        assert reason["en"] and reason["fa"]


# --------------------------------------------------------------------------- #
# Every authored disease returns all seven
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("slug", dd._ALIASES.keys())
def test_every_authored_disease_returns_all_seven_sections(slug: str) -> None:
    d = dd.build_dossier(slug, live=False)
    assert d is not None
    assert [s["key"] for s in d["sections"]] == SEVEN
    assert d["catalogue_only"] is False


@pytest.mark.parametrize("slug", dd._ALIASES.keys())
def test_every_section_is_either_filled_or_reasoned(slug: str) -> None:
    """The core invariant: no section is blank and no section is unexplained."""
    d = dd.build_dossier(slug, live=False)
    for s in d["sections"]:
        assert s["status"] in {"sourced", "partial", "not_available"}
        if s["status"] == "not_available":
            assert s.get("reason"), f"{slug}/{s['key']} is empty with no reason"
            assert s["reason"]["fa"] and s["reason"]["en"]
            assert s["item_count"] == 0
        else:
            assert s["item_count"] > 0, f"{slug}/{s['key']} claims content but has none"


def test_completeness_arithmetic_adds_up() -> None:
    d = dd.build_dossier("atopic-dermatitis", live=False)
    c = d["completeness"]
    assert c["sourced"] + c["partial"] + c["not_available"] == c["sections_total"] == 7
    assert 0 <= c["percent"] <= 100


def test_gaps_list_matches_the_unavailable_sections() -> None:
    d = dd.build_dossier("plaque-psoriasis", live=False)
    unavailable = [s["key"] for s in d["sections"] if s["status"] == "not_available"]
    assert [g["section"] for g in d["gaps"]] == unavailable


def test_offline_special_populations_says_it_is_live_only() -> None:
    """It is not 'we have no content' — it is 'this section needs the network'."""
    d = dd.build_dossier("atopic-dermatitis", live=False)
    sp = next(s for s in d["sections"] if s["key"] == "special_populations")
    assert sp["status"] == "not_available"
    assert sp["reason"]["code"] == "live_only"


# --------------------------------------------------------------------------- #
# Resolution never guesses
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize(
    "identifier,expected",
    [
        ("atopic-dermatitis", "atopic-dermatitis"),
        ("L20.9", "atopic-dermatitis"),
        ("l209", "atopic-dermatitis"),
        ("L40.0", "plaque-psoriasis"),
        ("l400", "plaque-psoriasis"),
        ("psoriasis", "plaque-psoriasis"),
        ("پسوریازیس", "plaque-psoriasis"),
        ("seborrheic", "seborrheic-dermatitis"),
        ("شوره", "seborrheic-dermatitis"),
        ("pompholyx", "dyshidrotic-eczema"),
        ("morbilliform", "drug-induced-dermatitis"),
    ],
)
def test_resolution_is_correct(identifier: str, expected: str) -> None:
    p = dd.resolve(identifier)
    assert p is not None, f"{identifier} resolved to nothing"
    assert p["slug"] == expected, f"{identifier} resolved to {p['slug']}"


@pytest.mark.parametrize("junk", ["zzz-not-a-disease", "", "   ", "L99.9", "Q0000"])
def test_unmatched_identifiers_return_none_not_a_guess(junk: str) -> None:
    """This is the bug that mattered: 'psoriasis' once resolved to atopic dermatitis."""
    assert dd.build_dossier(junk, live=False) is None


def test_a_long_icd_title_does_not_steal_the_match() -> None:
    """Catalogue titles are long; a short query must not substring-match them."""
    # "Tuberculosis of intestines..." contains no 'psoriasis', but a naive
    # substring scan over all titles would still find a first-match profile.
    assert dd.profile("psoriasis")["slug"] == "plaque-psoriasis"


# --------------------------------------------------------------------------- #
# The wide catalogue — any disease, not only the eight
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("code", ["J45", "E11.9", "I50.9", "N18.3", "C50.9"])
def test_any_catalogue_code_returns_all_seven_sections(code: str) -> None:
    d = dd.build_dossier(code, live=False)
    assert d is not None
    assert d["catalogue_only"] is True
    assert [s["key"] for s in d["sections"]] == SEVEN
    for s in d["sections"]:
        if s["status"] == "not_available":
            assert s["reason"]


def test_authored_profiles_win_over_the_catalogue() -> None:
    """L20.9 exists in the catalogue, but the authored profile is richer."""
    p = dd.resolve("L20.9")
    assert p["slug"] == "atopic-dermatitis"
    assert p.get("_catalogue") is None


def test_catalogue_only_dossier_is_labelled_as_such() -> None:
    d = dd.build_dossier("J45", live=False)
    assert d["catalogue_only"] is True, "a live-only dossier must not look authored"


def test_icd_title_is_reduced_for_literature_search() -> None:
    p = dd.profile_from_icd("N18.3")
    assert p["name_en"] == "Chronic kidney disease, stage 3"
    assert dd._query_name(p) == "Chronic kidney disease"


def test_plain_names_are_untouched_by_the_reducer() -> None:
    p = dd.profile("atopic-dermatitis")
    assert dd._query_name(p) == "Atopic Dermatitis"


# --------------------------------------------------------------------------- #
# Catalogue search, including Persian
# --------------------------------------------------------------------------- #

def test_english_catalogue_search_finds_psoriasis() -> None:
    hits = dd.catalogue_search("psoriasis")
    assert hits
    assert any(h["code"] == "L40.0" for h in hits)


def test_persian_catalogue_search_finds_the_translated_code() -> None:
    hits = dd.catalogue_search("پسوریازیس")
    assert hits, "the Persian index must reach psoriasis"
    assert all(h["title_fa"] for h in hits)


def test_persian_search_returns_nothing_when_the_title_is_missing() -> None:
    """A miss is reported as a miss; it must never fall back to English hits."""
    assert dd.catalogue_search("بیماری‌ای-که-ترجمه-ندارد-xyz") == []


def test_short_queries_do_not_scan_the_catalogue() -> None:
    assert dd.catalogue_search("a") == []


# --------------------------------------------------------------------------- #
# Live failure is a failure, not a silent fallback
# --------------------------------------------------------------------------- #

def test_a_failed_live_fetch_marks_the_section_unreachable(monkeypatch) -> None:
    """When the network is down, the section must not present seeded rows as current."""

    def dead(*_a, **_kw):
        return False, None, "httpx.ConnectError: no route", 1

    monkeypatch.setattr(dd, "_fetch_json", dead)
    monkeypatch.setattr(dd, "_fetch_text", lambda *a, **kw: (False, "", "no route", 1))

    d = dd.build_dossier("atopic-dermatitis", live=True)
    sp = next(s for s in d["sections"] if s["key"] == "special_populations")
    assert sp["status"] == "not_available"
    assert sp["reason"]["code"] == "source_unreachable"
    # The curated sections still render: one source failing must not blank the page.
    assert any(s["status"] == "sourced" for s in d["sections"])


def test_a_broken_builder_costs_one_section_not_the_dossier(monkeypatch) -> None:
    """A defect in one builder must not take the other six down with it."""

    def explode(*_a, **_kw):
        raise RuntimeError("boom")

    monkeypatch.setitem(dd._BUILDERS, "treatment", explode)
    d = dd.build_dossier("atopic-dermatitis", live=False)
    assert len(d["sections"]) == 7
    treatment = next(s for s in d["sections"] if s["key"] == "treatment")
    assert treatment["status"] == "not_available"
    assert "RuntimeError" in treatment["reason"]["en"]
    # Six sections survive; two are legitimately empty offline (the live-only
    # special-populations section and this broken treatment builder).
    others = [s for s in d["sections"] if s["key"] not in {"treatment", "special_populations"}]
    assert len(others) == 5
    assert all(s["status"] != "not_available" for s in others)


# --------------------------------------------------------------------------- #
# Parsers, against recorded payload shapes
# --------------------------------------------------------------------------- #

#: Trimmed from a real MedlinePlus Connect response for ICD-10 L20.9.
MPLUS_FIXTURE = {
    "feed": {
        "entry": [
            {
                "title": {"_value": "Eczema"},
                "link": [{"href": "https://medlineplus.gov/eczema.html"}],
                "summary": {"_value": "<p>Eczema is a term for several types of skin "
                                      "inflammation, or dermatitis.</p>"},
            },
            {
                "title": {"_value": "Atopic Dermatitis"},
                "link": [{"href": "https://medlineplus.gov/atopicdermatitis.html"}],
                "summary": {"_value": "Atopic dermatitis is a chronic skin condition."},
            },
        ]
    }
}


def test_medlineplus_parser_extracts_entries(monkeypatch) -> None:
    monkeypatch.setattr(dd, "_fetch_json", lambda *a, **kw: (True, MPLUS_FIXTURE, "", 5))
    out = dd.medlineplus_connect("L20.9")
    assert out["ok"] is True
    assert len(out["entries"]) == 2
    assert out["entries"][0]["title"] == "Eczema"
    assert "<p>" not in out["entries"][0]["text_en"], "markup must be stripped from the summary"
    assert out["entries"][0]["url"].startswith("https://")


def test_medlineplus_single_entry_response_is_not_dropped(monkeypatch) -> None:
    """The service returns a dict, not a list, when there is exactly one entry."""
    single = {"feed": {"entry": {"title": {"_value": "Eczema"},
                                 "link": [{"href": "https://x/1"}],
                                 "summary": {"_value": "text"}}}}
    monkeypatch.setattr(dd, "_fetch_json", lambda *a, **kw: (True, single, "", 5))
    out = dd.medlineplus_connect("L20.9")
    assert out["ok"] is True
    assert len(out["entries"]) == 1


def test_medlineplus_failure_returns_no_entries(monkeypatch) -> None:
    monkeypatch.setattr(dd, "_fetch_json", lambda *a, **kw: (False, None, "HTTP 503", 9))
    out = dd.medlineplus_connect("L20.9")
    assert out["ok"] is False
    assert out["entries"] == []


#: Trimmed from a real Europe PMC `resultType=lite` response.
EPMC_FIXTURE = {
    "hitCount": 70,
    "resultList": {
        "result": [
            {
                "pmid": "42732559",
                "doi": "10.1111/jdv.70738",
                "title": "Adverse pregnancy outcomes in women with atopic dermatitis.",
                "authorString": "Liu WY, Chen E, Tai CC, Chi CC.",
                "journalTitle": "J Eur Acad Dermatol Venereol",
                "pubYear": "2026",
                "pubType": "review; journal article",
                "isOpenAccess": "N",
            }
        ]
    },
}


def test_europe_pmc_parser_keeps_the_total_not_the_page(monkeypatch) -> None:
    """`hit_count` is the index's total; a caller must not read 1 as 'one paper exists'."""
    monkeypatch.setattr(dd, "_fetch_json", lambda *a, **kw: (True, EPMC_FIXTURE, "", 40))
    out = dd.search_literature("anything")
    assert out["ok"] is True
    assert out["hit_count"] == 70
    assert len(out["papers"]) == 1
    assert out["papers"][0]["url"].startswith("https://pubmed.ncbi.nlm.nih.gov/")


def test_europe_pmc_paper_is_labelled_as_unappraised(monkeypatch) -> None:
    monkeypatch.setattr(dd, "_fetch_json", lambda *a, **kw: (True, EPMC_FIXTURE, "", 40))
    paper = dd.search_literature("anything")["papers"][0]
    assert "not appraised" in paper["evidence_note_en"]
    assert paper["evidence_note_fa"]


def test_veterinary_literature_is_excluded_from_every_query() -> None:
    """A canine guideline is not a human guideline, and the index returns them."""
    assert "Vet Dermatol" in dd._VET_EXCLUDE
    assert "canine" in dd._VET_EXCLUDE


#: Trimmed from the real Atopic Dermatitis StatPearls chapter markup.
STATPEARLS_HTML = """
<html><body>
<div>Last Update: March 4, 2026</div>
<h2>Etiology</h2><p>Filaggrin loss-of-function mutations impair the skin barrier and
allow allergen penetration, which drives the Th2 inflammatory cascade seen in
atopic dermatitis.</p>
<h2>Epidemiology</h2><p>Atopic dermatitis affects approximately 15 to 20 percent of children
worldwide and 1 to 3 percent of adults, with considerable regional variation in
reported prevalence.</p>
<h2>Histopathology</h2><p>Acute lesions show spongiosis with a perivascular lymphocytic
infiltrate; chronic lesions show acanthosis, hyperkeratosis and a persistent
dermal infiltrate.</p>
<img src="/books/NBK448071/bin/ad1.jpg" alt="Contributed by L Kolb, MD">
<h2>Evaluation</h2><p>Diagnosis is clinical. Laboratory testing is not required for
typical disease and is reserved for atypical presentations or suspected
comorbidity.</p>
</body></html>
"""


def test_statpearls_parser_splits_by_heading(monkeypatch) -> None:
    monkeypatch.setattr(dd, "_fetch_text", lambda *a, **kw: (True, STATPEARLS_HTML, "", 30))
    out = dd.fetch_statpearls_sections("NBK448071")
    assert out["ok"] is True
    assert out["last_update"] == "March 4, 2026"
    assert "epidemiology" in out["sections"]
    assert "histopathology" in out["sections"]
    assert "spongiosis" in out["sections"]["histopathology"].lower()


def test_statpearls_figures_keep_their_attribution(monkeypatch) -> None:
    monkeypatch.setattr(dd, "_fetch_text", lambda *a, **kw: (True, STATPEARLS_HTML, "", 30))
    out = dd.fetch_statpearls_sections("NBK448071")
    assert out["figures"], "the figure in the fixture must be found"
    fig = out["figures"][0]
    assert "Contributed by" in fig["caption_en"]
    assert fig["url"].startswith("https://www.ncbi.nlm.nih.gov"), "relative srcs must be absolutised"


def test_statpearls_failure_is_reported(monkeypatch) -> None:
    monkeypatch.setattr(dd, "_fetch_text", lambda *a, **kw: (False, "", "HTTP 403", 10))
    out = dd.fetch_statpearls_sections("NBK448071")
    assert out["ok"] is False
    assert out["error"]


def test_statpearls_without_an_accession_does_not_call_the_network(monkeypatch) -> None:
    called = {"n": 0}

    def spy(*_a, **_kw):
        called["n"] += 1
        return True, "", "", 1

    monkeypatch.setattr(dd, "_fetch_text", spy)
    assert dd.fetch_statpearls_sections("")["ok"] is False
    assert called["n"] == 0


# --------------------------------------------------------------------------- #
# Image honesty
# --------------------------------------------------------------------------- #

def test_images_carry_licence_and_attribution() -> None:
    d = dd.build_dossier("atopic-dermatitis", live=False)
    images = next(s for s in d["sections"] if s["key"] == "images")
    assert images["status"] == "sourced"
    for img in images["curated"]:
        assert img.get("licence"), "an image without a licence must not be shown"
        assert img.get("caption_en")
        assert img.get("artist") or img.get("attribution")


def test_a_disease_without_licensed_images_says_so() -> None:
    d = dd.build_dossier("dyshidrotic-eczema", live=False)
    images = next(s for s in d["sections"] if s["key"] == "images")
    assert images["status"] == "not_available"
    assert images["reason"]["code"] == "no_images_licensed"


def test_isic_is_never_used_to_illustrate_a_diagnosis() -> None:
    """Its filters are ignored server-side, so an ISIC image would be arbitrary."""
    registry = {s["id"]: s for s in dd._registry().get("sources", [])}
    isic = registry.get("isic_archive")
    assert isic is not None
    assert isic["status"] == "search_only", "ISIC is reachable but unfilterable"
    assert "UNFILTERED" in isic["caveats_en"]


# --------------------------------------------------------------------------- #
# Bilingual completeness of the contract itself
# --------------------------------------------------------------------------- #

def test_every_reason_has_both_languages() -> None:
    for code, (en, fa) in dd.REASONS.items():
        assert en.strip(), f"{code} has no English text"
        assert fa.strip(), f"{code} has no Persian text"


def test_every_section_title_has_both_languages() -> None:
    for s in dd.SECTIONS:
        assert s["title_en"] and s["title_fa"]


def test_dossier_policy_is_stated_in_both_languages() -> None:
    d = dd.build_dossier("atopic-dermatitis", live=False)
    for key in ("policy_en", "policy_fa", "disclaimer_en", "disclaimer_fa"):
        assert d[key]
    assert "ناموجود" in d["policy_fa"]


# --------------------------------------------------------------------------- #
# The registry's section map
# --------------------------------------------------------------------------- #

def test_the_registry_maps_all_seven_sections_to_sources() -> None:
    """The registry must say which source answers which section — it did not before."""
    sections = dd._registry().get("dossier_sections", [])
    assert len(sections) == 7
    assert [s["key"] for s in sections] == SEVEN
    for s in sections:
        assert s["primary"], f"{s['key']} has no primary source"
        assert s["title_fa"] and s["purpose_fa"]


def test_every_mapped_source_exists_in_the_registry() -> None:
    known = {s["id"] for s in dd._registry().get("sources", [])}
    for sec in dd._registry().get("dossier_sections", []):
        for sid in list(sec["primary"]) + list(sec.get("live", [])):
            if sid in {"curated_dossier", "curated_images"}:
                continue  # internal, not a registry entry
            assert sid in known, f"{sec['key']} points at unknown source {sid}"


def test_newly_audited_sources_are_registered() -> None:
    known = {s["id"] for s in dd._registry().get("sources", [])}
    for sid in ("medlineplus_connect", "ncbi_eutils", "europepmc", "dermnet",
                "merck_manual", "who_gho", "pathologyoutlines", "arupconsult"):
        assert sid in known, f"{sid} was audited but is not in the registry"


def test_who_gho_is_recorded_as_reachable_but_empty() -> None:
    """Reachable is not useful; the absence must be a recorded finding."""
    registry = {s["id"]: s for s in dd._registry().get("sources", [])}
    gho = registry["who_gho"]
    assert gho["status"] == "api_reachable"
    assert "no dermatology indicators" in gho["gives_en"]


# --------------------------------------------------------------------------- #
# Concurrency — the fix that made live mode work in production
# --------------------------------------------------------------------------- #

def test_live_mode_fans_out_and_keeps_the_section_order(monkeypatch) -> None:
    """Seven sections are built concurrently but returned in the fixed order.

    This is the regression test for the production defect: sequentially, Europe
    PMC alone measured 8.2 s per query from a Vercel lambda, so a dossier that
    issued a dozen queued calls came back with every live section empty. Threads
    do not have an order, so the ordering has to be restored explicitly — and it
    is asserted here rather than assumed.
    """
    import time as _time

    def slow_json(url, params=None, *, timeout=20.0):
        _time.sleep(0.05)
        if "esearch" in url:
            return True, {"esearchresult": {"idlist": ["4439720"]}}, "", 50
        if "esummary" in url:
            return True, {"result": {"4439720": {
                "accessionid": "NBK448071", "title": "Atopic Dermatitis",
                "pubdate": "2026", "authors": [{"name": "Kolb L"}]}}}, "", 50
        return True, {"hitCount": 1, "resultList": {"result": [
            {"pmid": "1", "title": "A paper", "pubYear": "2026",
             "authorString": "X Y", "journalTitle": "J"}]}}, "", 50

    def slow_text(url, *, timeout=12.0):
        _time.sleep(0.05)
        return True, (
            '<h2>Evaluation</h2><p>Diagnosis is clinical and laboratory testing '
            'is not required for typical disease.</p>'
            '<img src="/x/y.jpg" alt="Contributed by Someone, MD">'
        ), "", 50

    monkeypatch.setattr(dd, "_fetch_json", slow_json)
    monkeypatch.setattr(dd, "_fetch_text", slow_text)

    d = dd.build_dossier("atopic-dermatitis", live=True)
    assert [s["key"] for s in d["sections"]] == SEVEN, "concurrent build reordered the contract"


#: Answers both the `esearch` and `esummary` shapes, because one mock stands in
#: for both calls: a fixture keyed only by `esearchresult` makes `esummary` fail,
#: and then `chapter()` short-circuits before fetching anything and the test
#: silently measures nothing.
_ESUMMARY_OK = {
    "esearchresult": {"idlist": ["4439720"]},
    "result": {"4439720": {
        "accessionid": "NBK448071", "title": "Atopic Dermatitis",
        "pubdate": "2026", "authors": [{"name": "Kolb L"}]}},
}


def test_the_statpearls_chapter_is_fetched_once_per_request(monkeypatch) -> None:
    """Two sections want the chapter; it must be paid for once, not twice."""
    fetched: list[str] = []

    def counting_text(url, *, timeout=12.0):
        fetched.append(url)
        return True, (
            '<h2>Evaluation</h2><p>Diagnosis is clinical and no laboratory '
            'testing is required for typical disease at all.</p>'
            '<img src="/x/y.jpg" alt="Contributed by Someone, MD">'
        ), "", 20

    monkeypatch.setattr(dd, "_fetch_json", lambda *a, **kw: (True, _ESUMMARY_OK, "", 10))
    monkeypatch.setattr(dd, "_fetch_text", counting_text)

    ctx = dd.LiveContext("Atopic Dermatitis")
    # Ask twice, as `laboratory` and `images` would.
    ctx.chapter()
    ctx.chapter()
    assert len(fetched) == 1, f"chapter fetched {len(fetched)} times, expected 1"


def test_the_statpearls_chapter_is_not_cached_across_requests(monkeypatch) -> None:
    """A warm container must not pin a chapter that upstream has updated."""
    fetched: list[int] = []

    def counting_text(url, *, timeout=12.0):
        fetched.append(1)
        return True, '<h2>Evaluation</h2><p>' + ("text " * 20) + '</p>', "", 10

    monkeypatch.setattr(dd, "_fetch_json", lambda *a, **kw: (True, _ESUMMARY_OK, "", 10))
    monkeypatch.setattr(dd, "_fetch_text", counting_text)

    dd.LiveContext("X").chapter()
    dd.LiveContext("X").chapter()
    assert len(fetched) == 2, "the cache outlived its request"


def test_a_failed_query_keeps_its_place_in_the_fan_out(monkeypatch) -> None:
    """A query that fails is reported, not dropped from the result map."""
    def half_dead(query, *, page_size=5):
        if "pregnancy" in query:
            return {"source": "europepmc", "ok": False, "papers": [],
                    "error": "ReadTimeout", "fetched_at": "x"}
        return {"source": "europepmc", "ok": True, "hit_count": 1, "papers": [
            {"title": "T", "url": "https://x/1", "year": "2026"}]}

    monkeypatch.setattr(dd, "_lit", half_dead)
    p = dd.profile("atopic-dermatitis")
    sec = dd.build_special_populations(p, {}, live=True, ctx=None)
    # Pregnancy failed, but children/lactation answered, so the section is partial
    # and the note names what is missing rather than the section vanishing.
    assert sec.status == "partial"
    assert "pregnancy" in sec.note_en

def test_a_section_that_times_out_does_not_block_the_others(monkeypatch) -> None:
    """One slow source must cost its own section, not the whole response."""
    import time as _time

    def slow_json(url, params=None, *, timeout=20.0):
        q = (params or {}).get("query", "")
        if "pregnancy" in q:
            _time.sleep(0.4)          # the slow one
        else:
            _time.sleep(0.01)
        return True, {"hitCount": 1, "resultList": {"result": [
            {"pmid": "1", "title": "A", "pubYear": "2026"}]}}, "", 400

    monkeypatch.setattr(dd, "_fetch_json", slow_json)
    monkeypatch.setattr(dd, "_fetch_text", lambda *a, **kw: (False, "", "no", 1))

    d = dd.build_dossier("atopic-dermatitis", live=True)
    assert len(d["sections"]) == 7
    assert sum(1 for s in d["sections"] if s["status"] != "not_available") >= 5


# --------------------------------------------------------------------------- #
# Cache headers — a live dossier must not be served from the CDN
# --------------------------------------------------------------------------- #

def test_a_live_dossier_is_not_cached_and_a_curated_one_is() -> None:
    """`retrieved_at` is the point of the feature, so it cannot come from a cache.

    Found in production: two calls ten minutes apart returned byte-identical
    bodies whose `retrieved_at` predated a redeploy. The content was stale and
    the timestamp claimed otherwise, which is worse than no timestamp.
    """
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    base = "/api/v1/dermatology/dossier/atopic-dermatitis"

    live = client.get(f"{base}?live=true&section=summary")
    assert live.status_code == 200
    assert "no-store" in live.headers.get("cache-control", ""), \
        "a live dossier must not be cached by the CDN"

    curated = client.get(f"{base}?live=false")
    assert curated.status_code == 200
    assert "max-age" in curated.headers.get("cache-control", ""), \
        "the deterministic curated variant may be cached briefly"


# --------------------------------------------------------------------------- #
# Beyond dermatology
# --------------------------------------------------------------------------- #
#
# The seven sections are a contract about *diseases*, not about a specialty. The
# builders were written against the eight authored dermatology profiles, so the
# tests here pin the property that they are driven by the catalogue entry and by
# the live sources, and a disease with no authored profile at all still produces
# the same seven sections in the same order.

def _stub_literature(monkeypatch) -> None:
    """Answer every Europe PMC query with one paper, offline."""
    def fake_lit(query, *, page_size=5):
        return {
            "source": "europepmc",
            "ok": True,
            "hit_count": 1,
            "papers": [{
                "title": f"Study for {query[:40]}",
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


@pytest.mark.parametrize(
    "identifier",
    [
        "E11",      # type 2 diabetes — endocrinology
        "I50",      # heart failure — cardiology
        "J45",      # asthma — pulmonology
        "N18",      # chronic kidney disease — nephrology
        "G40",      # epilepsy — neurology
        "F32",      # depression — psychiatry
        "C50",      # breast cancer — oncology
        "M05",      # rheumatoid arthritis — rheumatology
    ],
)
def test_a_disease_outside_dermatology_gets_the_same_seven_sections(
    identifier: str, monkeypatch
) -> None:
    """Any catalogue disease yields the contract; no specialty gate exists."""
    _stub_literature(monkeypatch)
    monkeypatch.setattr(dd, "_fetch_json", lambda *a, **kw: (False, {}, "offline", 1))
    monkeypatch.setattr(dd, "_fetch_text", lambda *a, **kw: (False, "", "offline", 1))

    d = dd.build_dossier(identifier, live=True)
    assert d is not None, f"{identifier} did not resolve"
    assert [s["key"] for s in d["sections"]] == SEVEN
    assert [s["order"] for s in d["sections"]] == [1, 2, 3, 4, 5, 6, 7]
    assert d["catalogue_only"] is True

    # With literature answering, the sections that read literature carry content.
    # `summary` is the exception by design: it is never filled from a paper
    # title. A catalogue disease gets the classification row instead — its place
    # in the WHO hierarchy — which is true of the code but is not a summary, so
    # the section is `partial` and says so.
    by_key = {s["key"]: s for s in d["sections"]}
    assert by_key["summary"]["status"] == "partial"
    assert by_key["summary"]["curated"][0]["provenance"] == "classification"
    for key in ("epidemiology", "treatment", "histopathology", "laboratory"):
        assert by_key[key]["status"] != "not_available", f"{key} stayed empty for {identifier}"
    assert d["completeness"]["percent"] > 0


def test_a_non_dermatology_query_name_is_cleaned_for_the_index() -> None:
    """The literature query for a catalogue code is a readable phrase, not the code."""
    p = dd.resolve("E11")
    name = dd._query_name(p)
    assert "E11" not in name
    assert name.lower().startswith("type 2 diabetes")
    assert len(name) < 60
