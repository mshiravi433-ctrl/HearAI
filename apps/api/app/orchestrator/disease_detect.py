"""Find the disease a chat question is about, so the seven sections can be attached.

The chat already classifies *specialty* and routes to tools. This module answers a
different and narrower question: **which single disease is this turn about, and
what is its identifier** — enough to build a dossier for it, and nothing more.

Three rules, in order of importance
-----------------------------------
1. **No disease named, no dossier.** A question about how to take a blood pressure
   does not get seven clinical sections bolted onto it. The presence of a disease
   is detected, not assumed; a false positive here would clutter every turn.

2. **Longest match wins, and the match must be a real term.** ``"diabetes"``
   matches the catalogue entry "Type 2 diabetes mellitus" only through its own
   aliases, and ``"heart"`` never matches "Heart failure" — a partial organ name
   is not a disease, and attaching a heart-failure dossier to a question that
   merely mentions the heart is the failure mode this rule exists to stop.

3. **The catalogue is a fallback, not the authority.** The eight authored
   profiles are checked first because they carry curated content. The 12,246-code
   ICD-10 catalogue is searched second, and only by whole words.

The detector is deliberately cheap: it runs on every chat turn, so it does a dict
lookup and at most one pass over a keyword index that is built once per process.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve()
#: app/orchestrator/disease_detect.py → repo root is parents[4]
#: (app/orchestrator/ → app/ → api/ → apps/ → repo).
_REPO = _HERE.parents[4]
_SEED = _REPO / "data" / "seed"

#: Words that are never a disease on their own, even if a catalogue title
#: contains them. Without this, "pain", "fever" and "syndrome" match dozens of
#: titles and every turn gets a dossier.
_STOPWORDS = frozenset(
    """
    pain fever syndrome disease disorder acute chronic failure infection
    deficiency insufficiency stage type mild severe primary secondary
    unspecified other specified due with without and or the of in on
    patient patients child children adult adults woman women man men
    treatment dose drug medicine test lab diagnosis therapy
    """.split()
)

#: Minimum characters for a term to be considered. Below this, matches are noise:
#: "flu" is 3 and fine, "or" is 2 and not.
_MIN_TERM = 3

#: Single words that head an ICD title but are not the disease in question. These
#: are states, visits, symptoms or generic categories. Kept as an explicit list
#: rather than inferred, because the whole point is that a human decided each one.
_GENERIC_CATALOGUE_WORDS = frozenset(
    """
    pregnancy pregnant childbirth delivery examination encounter screening
    follow-up supervision convalescence vaccination immunisation immunization
    counselling counseling advice surveillance observation test testing
    procedure operation surgery therapy treatment rehabilitation
    normal abnormal suspected probable possible
    history family personal contact carrier exposure
    injury poisoning complication sequelae
    neoplasm tumour tumor carcinoma benign malignant
    """.split())


@dataclass(frozen=True)
class DiseaseMatch:
    """What the question is about, and how confidently."""

    identifier: str
    name_en: str
    name_fa: str | None
    icd10: str | None
    matched_term: str
    #: "authored" when a profile with curated content matched, "catalogue" when
    #: only an ICD code did. The distinction drives the honesty badge in the UI.
    source: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "identifier": self.identifier,
            "name_en": self.name_en,
            "name_fa": self.name_fa,
            "icd10": self.icd10,
            "matched_term": self.matched_term,
            "source": self.source,
        }


def _load(name: str) -> Any:
    try:
        return json.loads((_SEED / name).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


@lru_cache(maxsize=1)
def _profiles() -> list[dict[str, Any]]:
    return _load("dermatology.json") or []


@lru_cache(maxsize=1)
def _icd_catalog() -> list[dict[str, Any]]:
    raw = _load("icd10-catalog.json") or {}
    return raw.get("codes", [])


@lru_cache(maxsize=1)
def _aliases() -> list[dict[str, Any]]:
    raw = _load("disease-aliases.json") or {}
    return [a for a in (raw.get("aliases") or []) if a.get("code")]


@lru_cache(maxsize=1)
def _icd_fa() -> dict[str, str]:
    raw = _load("icd10-names-fa.json") or {}
    names = raw.get("names") if isinstance(raw, dict) else None
    return names if isinstance(names, dict) else {}


def _allowed_length(term: str) -> bool:
    """Is this term long enough to be a disease name rather than noise?

    Latin abbreviations of two characters ("mi", "ms", "ra", "pe", "af", "hf")
    were all tried and all removed: each is an ordinary word, an initial or a
    unit in some other context, and a bare two-letter match fires on them
    constantly. Two characters is allowed only for a non-Latin script, where
    «سل» (tuberculosis) and «تب» (fever) are whole words that cannot be confused
    with anything else.
    """
    if len(term) >= _MIN_TERM:
        return True
    return len(term) >= 2 and not term.isascii()


def _normalise(text: str) -> str:
    """Lower-case and collapse whitespace, keeping Persian ZWNJ intact.

    ZWNJ (U+200C) is meaningful in Persian — «بافت‌شناسی» is one word — so it is
    not stripped. Only whitespace is normalised.
    """
    return re.sub(r"\s+", " ", (text or "").strip().lower())


@lru_cache(maxsize=1)
def _keyword_index() -> list[tuple[str, dict[str, Any], str]]:
    """(term, target, source) triples, longest term first.

    Built once. Longest-first ordering is what makes "irritable bowel syndrome"
    win over "bowel" in the same question, without any scoring.
    """
    entries: list[tuple[str, dict[str, Any], str]] = []

    # Explicit aliases first. These are the reviewed bridge between what a
    # clinician types and a real code: ICD-10 has no bare "diabetes", so without
    # this list the word matches nothing and the chat cannot tell that the turn is
    # about diabetes at all.
    catalogue_by_flat = {str(c.get("code", "")).upper().replace(".", ""): c for c in _icd_catalog()}
    for alias in _aliases():
        entry = catalogue_by_flat.get(str(alias["code"]).upper().replace(".", ""))
        if entry is None:
            # A code that is not in the catalogue is a data defect, and skipping it
            # here keeps it from becoming an invisible false negative: the test
            # `test_every_alias_names_a_real_code` fails instead.
            continue
        target = {
            "identifier": str(entry["code"]),
            "name_en": entry.get("title"),
            "name_fa": _icd_fa().get(str(entry["code"])),
            "icd10": str(entry["code"]),
        }
        for term in list(alias.get("terms_en") or []) + list(alias.get("terms_fa") or []):
            norm = _normalise(term)
            if _allowed_length(norm):
                entries.append((norm, target, "alias"))

    # Authored profiles next. Their names are hand-written, so they are trusted
    # as whole terms rather than being split.
    for p in _profiles():
        target = {
            "identifier": p["slug"],
            "name_en": p.get("name_en"),
            "name_fa": p.get("name_fa"),
            "icd10": p.get("icd10"),
        }
        for term in _profile_terms(p):
            entries.append((term, target, "authored"))

    # Catalogue second. Titles are long clinical strings, so each is registered
    # under the full title *and* a shortened head, which is what a clinician
    # actually types.
    for code in _icd_catalog():
        title = str(code.get("title") or "")
        flat = str(code.get("code") or "")
        target = {
            "identifier": flat,
            "name_en": title,
            "name_fa": _icd_fa().get(flat),
            "icd10": flat,
        }
        for term in _catalogue_terms(title):
            entries.append((term, target, "catalogue"))

    # Longest first, so a specific phrase beats a general word. On a tie, an
    # authored profile beats an explicit alias, which beats a raw catalogue title:
    # «psoriasis» must reach the authored plaque-psoriasis profile (curated rows,
    # deep dive) rather than the bare L40 catalogue entry, and a reader should get
    # the richest content available for the same word.
    _RANK = {"authored": 0, "alias": 1, "catalogue": 2}
    # Terms are normalised *exactly* as the question will be. Without this,
    # "gastro-oesophageal reflux" is indexed with a hyphen and the question is
    # read with the hyphen turned into a space, so the two never meet and the
    # alias is dead weight that looks like coverage.
    normalised = [(_punctuation_to_space(term), target, src) for term, target, src in entries]
    normalised = [(t, g, s_) for t, g, s_ in normalised if _allowed_length(t)]
    normalised.sort(key=lambda e: (-len(e[0]), _RANK.get(e[2], 9)))
    return normalised


def _profile_terms(p: dict[str, Any]) -> list[str]:
    """Every phrase that should resolve to an authored profile."""
    terms: list[str] = []
    for raw in (p.get("name_en"), p.get("name_fa"), p.get("slug")):
        if not raw:
            continue
        text = _normalise(str(raw).replace("-", " "))
        terms.append(text)
        # "Atopic Dermatitis (Atopic Eczema)" → also index the parenthetical.
        for inner in re.findall(r"\(([^)]+)\)", str(raw)):
            terms.append(_normalise(inner))
        terms.append(_normalise(re.sub(r"\s*\([^)]*\)", "", str(raw))))
    from app.integrations.disease_dossier import _ALIASES

    for alias in _ALIASES.get(p.get("slug", ""), []):
        terms.append(_normalise(alias))
    return [t for t in dict.fromkeys(terms) if _allowed_length(t)]


def _catalogue_terms(title: str) -> list[str]:
    """Search terms for one ICD title.

    A title like "Type 2 diabetes mellitus without complications" is registered
    whole and as "type 2 diabetes mellitus"; the qualifier tail is dropped because
    nobody types it. Single generic words are dropped by the stopword filter.
    """
    full = _normalise(title)
    if not full:
        return []
    out = [full]
    head = _normalise(re.sub(r"\s*(,|;|:|\bwithout\b|\bwith\b|\bdue to\b|\bunspecified\b|\bstage\b).*$", "", title))
    if head and head != full and len(head) >= _MIN_TERM:
        out.append(head)

    # There is deliberately no "strip the leading type marker" variant here.
    # It was tried, and it turned "Encounter for pregnancy test" (Z32.0) into the
    # bare term "pregnancy", which then hijacked "asthma in pregnancy" — a
    # question about asthma — and produced a dossier for a pregnancy-related code.
    # A loose morphological rule over ICD titles generates exactly this class of
    # false positive, because ICD titles contain words that are not the disease.
    # The short forms clinicians type ("diabetes", "copd") come from the reviewed
    # alias file instead, where each one is checked against a real code.
    # A single generic word is not a disease. "Pregnancy", "Pain", "Fever" and
    # "Stroke" all appear as whole ICD titles or as the head of one, and indexing
    # them bare makes every question that mentions the word resolve to whichever
    # entry happened to sort first — which is how "asthma in pregnancy" produced a
    # dossier for Z32.0, "Encounter for pregnancy test". A single-word catalogue
    # term is therefore kept only when the word is clearly a named condition
    # (asthma, glaucoma, schizophrenia) and not a state, a symptom or a visit.
    kept: list[str] = []
    for t in out:
        words = t.split()
        if len(words) > 1:
            kept.append(t)
            continue
        if t in _STOPWORDS or t in _GENERIC_CATALOGUE_WORDS:
            continue
        kept.append(t)
    return kept


@lru_cache(maxsize=1)
def _by_icd() -> dict[str, dict[str, Any]]:
    return {str(c.get("code", "")).upper().replace(".", ""): c for c in _icd_catalog()}


def detect(question: str, *, lang: str = "en") -> DiseaseMatch | None:
    """Return the disease this question is about, or None.

    Deliberately returns at most one. A question naming two diseases ("is this
    psoriasis or eczema?") is a differential, which the case solver owns; forcing
    two dossiers into one turn would be noise rather than help, so the longest
    match wins and the rest is left to the existing tools.
    """
    text = _normalise(question)
    if not text or len(text) < 3:
        return None

    # An explicit ICD-10 code in the text is the strongest possible signal: the
    # user has already named the disease unambiguously.
    # `A-TV-Z` excluded U, which is where ICD-10 puts COVID (`U07.1`) and the
    # special-purpose codes. A patient chart with `U07.1` on it matched nothing,
    # so the one code most likely to appear in a 2020s chart was the one the
    # pattern could not read.
    for token in re.findall(r"\b([A-Z][0-9]{2}(?:\.[0-9]{1,2})?)\b", question.upper()):
        entry = _by_icd().get(token.replace(".", ""))
        if entry is not None:
            return DiseaseMatch(
                identifier=str(entry["code"]),
                name_en=str(entry.get("title")),
                name_fa=_icd_fa().get(str(entry["code"])),
                icd10=str(entry["code"]),
                matched_term=token,
                source="catalogue",
                )

    # Punctuation is turned into spaces *before* matching, so "atopic dermatitis?"
    # and "asthma," and "post-op" all reduce to space-delimited words and a phrase
    # can be found with a plain padded substring test. This is why the whole-word
    # check is done on `padded` and not on the raw question: the first version
    # compared space-delimited terms against the raw text and missed every
    # question that ended in a question mark.
    padded = f" {_punctuation_to_space(text)} "
    for term, target, source in _keyword_index():
        if f" {term} " in padded:
            return DiseaseMatch(
                identifier=target["identifier"],
                name_en=target["name_en"],
                name_fa=target.get("name_fa"),
                icd10=target.get("icd10"),
                matched_term=term,
                source=source,
            )
    return None


#: Anything that separates words but is not a word character. Hyphens are included
#: so "well-demarcated" splits, which is what makes "plaque psoriasis" findable.
_SEPARATORS = re.compile(r"[-_/\\.,;:!?()\[\]{}\"'\u00ab\u00bb\u060c\u061b\u061f\u2026\u2014\u2013]+")


def _punctuation_to_space(text: str) -> str:
    return re.sub(r"\s+", " ", _SEPARATORS.sub(" ", text)).strip()


def _contains_term(text: str, term: str) -> bool:
    """True when `term` appears in `text` as a whole phrase.

    Kept as a small public helper because it documents the matching rule: the term
    must be surrounded by separators, so "pain" does not match "painting" while
    "asthma" does match "asthma,". ``\\b`` is not used because it treats Persian
    ZWNJ as a word character, which would make «بافت‌شناسی» match «بافت».
    """
    return f" {term} " in f" {_punctuation_to_space(text)} "


def index_size() -> int:
    """How many terms the detector knows, for the health endpoint."""
    return len(_keyword_index())
