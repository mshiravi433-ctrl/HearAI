#!/usr/bin/env python
"""
Import Persian ICD-10 titles from Wikidata.

WHY THIS EXISTS AND WHY THE SEED IS NOT FULL
Persian clinicians search in Persian. The catalogue is English because WHO
publishes ICD-10 in English and there is no official Persian edition available
under an open licence. Wikidata is the only openly licensed source (CC0) that
carries Persian labels keyed to ICD-10 codes, via property P494.

Measured on 2026-12-12:

    codes in the catalogue that have a Persian label   1,807 of 12,246  (14.8%)
    of those, well-formed code + clean label           1,807
    codes that are chapter ranges or Template: pages   ~2,900 (excluded)

So this importer can at best make 15% of the catalogue searchable in Persian.
That is worth having and it is not "all of medicine in Persian", and the seed it
writes records both numbers so no caller can mistake one for the other.

THE QUERY IS RUN OUTSIDE THIS PROCESS
The endpoint (query.wikidata.org) is not reachable from the build sandbox that
produced this feature; only the page fetcher could reach it. The SPARQL text is
therefore kept here verbatim, so the import can be reproduced exactly wherever
network policy allows it, and `--from-json` accepts a saved response so the
parsing and validation below are exercised without network access at all.

Usage:
    python -m app.scripts.import_wikidata_names_fa --from-json sparql.json
    python -m app.scripts.import_wikidata_names_fa            # does the query

Exit codes: 0 imported, 1 nothing usable, 2 wrote nothing because the result set
looked wrong (a silent half-import is worse than a loud failure).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.config import settings  # noqa: E402

SPARQL = """
SELECT ?code ?fa WHERE {
  ?item wdt:P494 ?code .
  ?item rdfs:label ?fa FILTER(lang(?fa) = "fa")
  FILTER(REGEX(?code, "^[A-Z][0-9]{2}(\\\\.[0-9A-Z]{1,2})?$"))
  FILTER(!CONTAINS(?fa, ":"))
}
ORDER BY ASC(?code)
"""

SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"

# A Persian title that is really a wiki artefact. Wikidata labels are edited by
# volunteers and some of the Persian ones are template names or disambiguators.
ARTEFACT_MARKERS = ("الگو:", "رده:", "پرونده:", "(ابهام‌زدایی)")

CODE_RE = re.compile(r"^[A-Z]\d{2}(\.\d{1,2})?$")

SOURCE = {
    "title": "Wikidata ICD-10 labels (property P494)",
    "licence": "CC0-1.0",
    "via": "query.wikidata.org",
    "queried": "2026-12-12",
}


def _is_usable(code: str, label: str) -> bool:
    """Both halves must be clean. A bad label is worse than no label."""
    if not CODE_RE.match(code):
        return False
    text = label.strip()
    if len(text) < 2 or len(text) > 120:
        return False
    if any(marker in text for marker in ARTEFACT_MARKERS):
        return False
    # A label of only digits or punctuation is a data error, not a name.
    if not any("\u0600" <= ch <= "\u06ff" or ch.isalpha() for ch in text):
        return False
    return True


def parse_bindings(payload: dict[str, Any]) -> tuple[dict[str, str], int, int]:
    """
    Turn a SPARQL result into {CODE: Persian title}.

    Returns (names, usable, rejected). When one code carries several Persian
    labels, the shortest wins: Wikidata labels a concept, and the shortest label
    is usually the concept itself rather than one of its presentations.
    """
    names: dict[str, str] = {}
    usable = rejected = 0
    for binding in payload.get("results", {}).get("bindings", []):
        code = binding.get("code", {}).get("value", "")
        label = binding.get("fa", {}).get("value", "")
        if not _is_usable(code, label):
            rejected += 1
            continue
        usable += 1
        current = names.get(code)
        if current is None or len(label) < len(current):
            names[code] = label.strip()
    return names, usable, rejected


def keep_only_catalogue_codes(names: dict[str, str], catalogue_codes: set[str]) -> dict[str, str]:
    """
    Drop titles for codes this app does not index.

    A name for a code nobody can look up is dead weight in the seed file, and
    shipping it would inflate the "Persian coverage" number with entries that
    resolve to a 404.
    """
    return {code: title for code, title in names.items() if code in catalogue_codes}


def fetch_sparql() -> dict[str, Any]:
    url = SPARQL_ENDPOINT + "?" + urllib.parse.urlencode({"format": "json", "query": SPARQL})
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/sparql-results+json",
            "User-Agent": "HearAI/1.0 (medical catalogue import)",
        },
    )
    with urllib.request.urlopen(request, timeout=180) as response:  # noqa: S310
        return json.loads(response.read())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-json", type=Path, help="use a saved SPARQL response")
    parser.add_argument("--out", type=Path, default=None, help="output seed path")
    args = parser.parse_args(argv)

    out = args.out or Path(settings.data_dir) / "icd10-names-fa.json"
    out.parent.mkdir(parents=True, exist_ok=True)

    payload = json.loads(args.from_json.read_text(encoding="utf-8")) if args.from_json else fetch_sparql()

    names, usable, rejected = parse_bindings(payload)
    if usable == 0:
        print("no usable labels in the result set; refusing to write a seed", file=sys.stderr)
        return 1

    from app.core.catalogue import get_icd_catalogue

    codes = {row["code"] for row in get_icd_catalogue().codes}
    kept = keep_only_catalogue_codes(names, codes)

    # A result set where almost nothing maps onto the catalogue means the query
    # drifted (wrong property, wrong language code), not that the data is sparse.
    if usable and len(kept) < usable * 0.5:
        print(
            f"{usable - len(kept)} of {usable} labels matched no catalogue code — "
            "the query and the catalogue have diverged; not writing",
            file=sys.stderr,
        )
        return 2

    document = {
        "version": SOURCE["queried"],
        "source": SOURCE,
        "coverage": {
            "catalogue_codes": len(codes),
            "with_persian_title": len(kept),
            "fraction": round(len(kept) / len(codes), 4),
            "rejected_labels": rejected,
        },
        "names": dict(sorted(kept.items())),
    }
    out.write_text(json.dumps(document, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(f"wrote {out}")
    print(f"  {len(kept):,} Persian titles for {len(codes):,} catalogue codes ({len(kept)/len(codes):.1%})")
    print(f"  {rejected:,} labels rejected as artefacts or malformed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
