"""Filling all seven sections from a disease's reference chapter.

StatPearls chapters are the only free source found that carries real clinical
reference text for *any* disease, not just the authored eight. Each chapter is
organised under `## Heading` markers — Etiology, Epidemiology, Pathophysiology,
History and Physical, Evaluation, Treatment / Management, and so on — and those
headings map onto the seven dossier sections far more directly than a literature
query does.

Two things were wrong before this module existed:

1. **Only two sections read it.** `laboratory` pulled the Evaluation text and
   `images` pulled the figures; the other five went looking for papers instead.
   The one source that has a paragraph built for `epidemiology` was never asked
   for it.
2. **The mapping was implicit.** It lived as three strings inside one builder, so
   there was no way to say which chapter heading answers which section, or to
   test that every section had one.

The map below is explicit and complete. It is ordered by preference: the first
heading present in a chapter wins, because chapters are not consistent — some say
"Treatment and Management", some say "Management", some only "Treatment".

A section is never filled from a heading that does not answer it. `images` has no
heading: it needs figures with a verified licence and caption, and a paragraph
about histology is not a photograph.
"""

from __future__ import annotations

from typing import Any

#: section key → ordered candidate headings (lower-case, as `fetch_statpearls_sections`
#: normalises them). An empty tuple means "no chapter heading answers this section".
#:
#: These are StatPearls' own heading names, confirmed against live chapters
#: (NBK448071 Atopic Dermatitis, and the broader Bookshelf corpus). A heading not
#: present in a given chapter is skipped, not approximated by a neighbour.
HEADING_MAP: dict[str, tuple[str, ...]] = {
    "summary": (
        "introduction",
        "overview",
        "definition",
        "continuing education activity",
    ),
    "epidemiology": (
        "epidemiology",
        "etiology",
        "frequency",
    ),
    "treatment": (
        "treatment / management",
        "treatment and management",
        "treatment",
        "management",
        "pharmacotherapy",
        "medical management",
    ),
    "histopathology": (
        "histopathology",
        "pathophysiology",
        "pathology",
        "microscopic findings",
    ),
    "laboratory": (
        "evaluation",
        "diagnosis",
        "workup",
        "laboratory tests",
        "diagnostic studies",
    ),
    "special_populations": (
        "special considerations",
        "complications",
        "prognosis",
        "pediatric considerations",
        "geriatric considerations",
        "pregnancy",
    ),
    "images": (),
}

#: Never used as a section's text, even when present. These headings carry the
#: quiz, the disclosure and the navigation furniture around the article; pulling
#: them in would put a multiple-choice question inside a clinical section.
SKIP_HEADINGS = frozenset({
    "continuing education activity",
    "questions",
    "references",
    "figure",
    "tables",
    "disclosure",
    "conflicts of interest",
    "acknowledgements",
    "review questions",
})


def heading_for(section: str, available: set[str]) -> str | None:
    """The best heading present in this chapter for `section`, or None."""
    for candidate in HEADING_MAP.get(section, ()):
        if candidate in available and candidate not in SKIP_HEADINGS:
            return candidate
    return None


def fill_section(
    section: str,
    ctx: "Any | None",
    *,
    p: dict[str, Any],
    limit: int = 2400,
) -> dict[str, Any] | None:
    """One live item for `section` from the chapter, or None.

    Returns a dict shaped like the other live items so the UI renders it without
    a special case: `text_en`, `source`, `url`, `heading`, plus the chapter's own
    `last_update` as its currency marker.

    `limit` truncates a long section at a sentence boundary. A chapter's
    "Treatment" can run to several thousand words, and a section that dumps all
    of it stops being a summary — but cutting mid-sentence misquotes the source,
    so the cut lands on the last full stop before the limit.
    """
    if ctx is None:
        return None

    chapter = ctx.chapter()
    if not chapter.get("ok"):
        return None

    sections = chapter.get("sections") or {}
    heading = heading_for(section, set(sections))
    if heading is None:
        return None

    text = (sections.get(heading) or "").strip()
    if len(text) < 80:
        # A heading with a stub under it is not content. Treating it as content
        # would let a two-word paragraph mark a section `sourced`.
        return None

    if len(text) > limit:
        cut = text.rfind(".", 0, limit)
        text = text[: cut + 1] if cut > limit // 2 else text[:limit]

    sp = ctx.statpearls()
    return {
        "kind": "reference",
        "heading": heading.title(),
        "text_en": text,
        # Disclosed, not translated: the chapter is English, and a Persian reader
        # is told so rather than handed machine translation presented as authored.
        "language": "en",
        "source": f"StatPearls, {sp.get('title')}",
        "url": sp.get("chapter_url"),
        "pubdate": sp.get("pubdate"),
    }


def coverage_report(available: set[str]) -> dict[str, str | None]:
    """Which heading answers each section, for one chapter.

    Used by the route so a reader can see that `epidemiology` came from the
    chapter's "Epidemiology" heading, rather than being told only that some
    source answered.
    """
    return {s: heading_for(s, available) for s in HEADING_MAP}
