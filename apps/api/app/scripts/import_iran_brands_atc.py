#!/usr/bin/env python
"""
Import Iranian trade names from a pharmaceutical database into the ATC-keyed book.

WHAT THIS DOES AND WHY IT IS A SCRIPT AND NOT A TRANSCRIPTION
The Iranian source is a 51,490-row spreadsheet of products, keyed by English
generic name, Persian generic name, Persian trade name, maker, form and IRC
registration number. None of that is derivable from a molecule, and none of it
may be written from memory — so the whole pipeline lives here, is re-runnable,
and refuses rather than guesses.

THE JOIN IS THE ONLY INTERESTING PART
A brand reaches an ATC5 code through its generic name, and the generic names in
the source are written the way Iranian pharmacy writes them: `Cefalexin` (not
cephalexin), `Acyclovir` (not aciclovir), `Amoxicillin + Clavulanic Acid` for a
combination WHO lists as "amoxicillin and beta-lactamase inhibitor". So matching
is: normalise, apply a fixed table of spelling equivalences, then look up in a
union index built from WHO ATC and FDA NDC.

Exact only. An earlier draft used edit-distance matching and proposed
`Cloxacillin ~ dicloxacillin` and `Norfloxacin ~ ofloxacin` — two different
drugs, one of them a fluoroquinolone the other a different one. A brand attached
to the wrong molecule is a dispensing error with a Persian name on it, so fuzzy
matching is not used here at all.

WHAT IT REFUSES
Half the source generics do not map to any ATC5. Those rows are dropped and the
count is written into the output file, because a caller that sees "1,585 brands"
must also see that 962 generic names could not be placed.

Usage:
    python -m app.scripts.import_iran_brands_atc --xlsx iran_drug_database.xlsx
    python -m app.scripts.import_iran_brands_atc --rows rows.json   # pre-parsed

Exit codes: 0 wrote, 1 nothing usable, 2 refused because the match rate collapsed.
"""

from __future__ import annotations

import argparse
import collections
from collections import Counter
import html
import json
import re

import sys
import zipfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.config import settings  # noqa: E402

SOURCE = {
    "title": "Iranian pharmaceutical drug database (brand names, manufacturers, IRC codes)",
    "via": "github.com/arminaminii/iranian-pharmaceutical-drug-database",
    "licence": "not stated by the repository — attributed, not relicensed",
    "file": "iran_drug_database.xlsx",
}

# Orthographic equivalences between Iranian pharmacy spelling and the WHO/NDC
# spelling. Every entry is a spelling of the same molecule, never a different
# one: `rifampin` and `rifampicin` are the US and INN names of one drug.
SPELLING = {
    "acyclovir": "aciclovir",
    "valacyclovir": "valaciclovir",
    "rifampin": "rifampicin",
    "cephalexin": "cefalexin",
    "cephradine": "cefradine",
    "cefaclor": "cefaclor",
    "cefadroxil": "cefadroxil",
    "aluminum": "aluminium",
    "estradiol": "oestradiol",
    "estriol": "oestriol",
    "l-thyroxine": "levothyroxine",
    "sodium fusidate": "fusidic acid",
    # A synonym, not a spelling: the WHO index names the molecule by its
    # chemical name while every Persian box says Aspirin.
    "aspirin": "acetylsalicylic acid",
    "asa": "acetylsalicylic acid",
    "nitroglycerin": "glyceryl trinitrate",
    "nitroglycerine": "glyceryl trinitrate",
    "penicillin v": "phenoxymethylpenicillin",
    "penicillin g": "benzylpenicillin",
    "vitamin b1": "thiamine",
    "vitamin b2": "riboflavin",
    "vitamin b6": "pyridoxine",
    "vitamin c": "ascorbic acid",
    "vitamin d3": "colecalciferol",
    "vitamin a": "retinol",
    "vitamin e": "tocopherol",
    "vitamin k1": "phytomenadione",
    "folic acid": "folic acid",
    "paracetamol": "paracetamol",
    "acetaminophen": "paracetamol",
    "salbutamol": "salbutamol",
    "albuterol": "salbutamol",
    "frusemide": "furosemide",
    # Verified INN/USAN pairs, checked one at a time. Deliberately absent:
    # folinic acid (leucovorin) vs folic acid, and vitamin b12 (cyanocobalamin)
    # vs thiamine — those are different drugs that a similarity score confuses,
    # and the cost of that confusion is a wrong box on the counter.
    "mesalamine": "mesalazine",
    "chlorpheniramine": "chlorphenamine",
    "chlorphenamine maleate": "chlorphenamine",
    "indomethacin": "indometacin",
    "phytonadione": "phytomenadione",
    "thiothixene": "tiotixene",
    "chorionic gonadotropin": "chorionic gonadotrophin",
    "human menopausal gonadotropin": "human menopausal gonadotrophin",
    "immunoglobulin": "immunoglobulins",
    "n-acetylcysteine": "acetylcysteine",
    "5-fluorouracil": "fluorouracil",
    "6-mercaptopurine": "mercaptopurine",
    "tisotomab vedotin": "tisotumab vedotin",
    "cromolyn sodium": "cromoglicic acid",
    "dicyclomine": "dicycloverine",
    "oxybutynin chloride": "oxybutynin",
}

SALT = re.compile(
    r"\b(hydrochloride|hcl|sodium|potassium|sulfate|sulphate|tartrate|maleate|"
    r"mesylate|fumarate|succinate|citrate|acetate|phosphate|dihydrate|monohydrate|"
    r"besylate|hydrate|nitrate|calcium|isethionate|fosamil|silver|topical)\b"
)


def normalise(text: str) -> str:
    s = (text or "").lower()
    s = re.sub(r"\s*\(.*?\)\s*", " ", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def canonical(text: str) -> str:
    """
    Reduce a drug name to the molecule, dropping the salt form.

    Returns "" when nothing is left, and callers MUST treat "" as "unknown"
    rather than as a name. That is not a style choice: `calcium citrate` loses
    both words (citrate is a salt suffix, calcium a salt prefix), so it used to
    canonicalise to "", and every such drug shared one key in the index. One
    Iranian brand whose generic was a salt then inherited 19 unrelated ATC codes
    — which is how searching «وبا» surfaced calcium citrate as «نیترات نقره».

    A name that is *only* a salt word (`calcium`, `silver nitrate`) is kept whole,
    because stripping it would leave "" and that molecule is what the brand is.
    """
    raw = normalise(text)
    stripped = SALT.sub(" ", raw)
    stripped = re.sub(r"\s+", " ", stripped).strip()
    # Nothing but salt words: keep the original, it is a real substance.
    s = stripped or raw
    for wrong, right in SPELLING.items():
        s = s.replace(wrong, right)
    return s.strip()


def build_index() -> dict[str, set[str]]:
    """
    canonical name -> ATC5 codes, from both sources already in the repository.

    Combining the two matters: WHO lists `amoxicillin and beta-lactamase
    inhibitor` but not the pair as a plain name; NDC lists the pair. A generic
    that only one of them spells is still reachable.
    """
    index: dict[str, set[str]] = collections.defaultdict(set)

    drug_path = Path(settings.data_dir) / "drug-catalog.json"
    for drug in json.loads(drug_path.read_text(encoding="utf-8"))["drugs"]:
        for name in drug.get("names", []):
            key = canonical(name)
            if not key:
                continue
            index[key].add(drug["atc5"])
            # WHO writes combinations as "a and b, c"; the first component alone
            # is still a true statement about that component's code.
            first = canonical(name.split(" and ")[0].split(",")[0])
            if first:
                index[first].add(drug["atc5"])
    return index


def read_xlsx(path: Path) -> list[dict[str, str]]:
    """
    Parse the sheet without a spreadsheet library.

    The file carries no sharedStrings part, so every cell is either inline text
    or a raw value — which makes a 51,490-row sheet readable with one pass and
    no third-party dependency on a build machine that has none.
    """
    with zipfile.ZipFile(path) as z:
        sheet = z.read("xl/worksheets/sheet1.xml").decode("utf-8", "replace")

    cell = re.compile(
        r'<c r="([A-Z]+)(\d+)"[^>]*?(?:/>|>(?:<is><t[^>]*>(.*?)</t></is>|<v>(.*?)</v>)?</c>)',
        re.S,
    )
    rows: dict[int, dict[str, str]] = {}
    for match in cell.finditer(sheet):
        col, row_no, inline, value = match.groups()
        text = html.unescape(inline or value or "").strip()
        if not text:
            continue
        rows.setdefault(int(row_no), {})[col] = text

    header_row = rows.pop(1, {})
    header = {col: name for col, name in header_row.items()}
    return [{header[c]: v for c, v in row.items() if c in header} for _, row in sorted(rows.items())]


def match_generic(generic: str, index: dict[str, set[str]]) -> list[str] | None:
    """
    Resolve one generic name to ATC5 codes, or None.

    Three shapes occur, and only these three are allowed:
      1. the whole name is in the index              -> its codes
      2. a combination written "a + b" where both components are known
                                                     -> the codes common to both,
                                                        which is the combination's
                                                        own ATC5 (J01CR02 etc.)
      3. anything else                               -> None, and the row is dropped

    A combination's two components share their combination code because WHO
    assigns one ATC5 to the pair; intersecting them finds it without a table.
    """
    whole = index.get(canonical(generic))
    if whole:
        return sorted(whole)

    parts = [canonical(x) for x in re.split(r"\+|/", generic) if canonical(x)]
    if len(parts) > 1 and all(p in index for p in parts):
        common = set.intersection(*(index[p] for p in parts))
        if common:
            return sorted(common)
    return None


def build(rows: list[dict[str, str]]) -> dict[str, Any]:
    index = build_index()

    generic_col = "نام ژنریک (انگلیسی)"
    fa_col = "نام ژنریک (فارسی)"
    brand_col = "نام تجاری"
    maker_col = "شرکت سازنده"
    irc_col = "کد IRC"
    form_col = "فرم دارویی"

    matched: dict[str, list[str]] = {}
    unmatched: set[str] = set()
    for row in rows:
        generic = row.get(generic_col, "")
        if generic and generic not in matched and generic not in unmatched:
            hit = match_generic(generic, index)
            if hit:
                matched[generic] = hit
            else:
                unmatched.add(generic)

    brands: dict[str, dict[str, Any]] = {}
    # code -> Persian name -> how many source rows used that pair.
    #
    # The first version of this did `fa_generic.setdefault(code, persian)`, which
    # attaches whichever Persian name arrived first to *every* code of that row's
    # generic. One brand called نقره‌نیکس carries a combination of Calcium and
    # Silver nitrate, so a single setdefault gave 19 unrelated ATC codes the name
    # «نیترات نقره» — calcium citrate was labelled silver nitrate in search. A
    # code now takes the name that the most rows actually agree on.
    fa_votes: dict[str, Counter[str]] = {}
    for row in rows:
        generic = row.get(generic_col, "")
        brand = row.get(brand_col, "")
        codes = matched.get(generic)
        if not brand or not codes:
            continue
        entry = brands.setdefault(
            brand,
            {"atc5": set(), "generic": set(), "products": 0, "irc": [], "forms": set(), "companies": set()},
        )
        entry["atc5"].update(codes)
        entry["generic"].add(generic)
        entry["products"] += 1
        irc = row.get(irc_col)
        if irc and len(entry["irc"]) < 3:
            entry["irc"].append(irc)
        if row.get(form_col):
            entry["forms"].add(row[form_col])
        if row.get(maker_col):
            entry["companies"].add(row[maker_col])
        persian = (row.get(fa_col) or "").strip()
        if persian:
            for code in codes:
                fa_votes.setdefault(code, Counter())[persian] += 1

    fa_generic: dict[str, str] = {
        code: votes.most_common(1)[0][0] for code, votes in fa_votes.items()
    }

    return {
        "version": "2026-12-12",
        "source": {**SOURCE, "rows": len(rows), "queried": "2026-12-12"},
        "coverage": {
            "brands": len(brands),
            "atc5_reached": len({c for b in brands.values() for c in b["atc5"]}),
            "generics_in_source": len(matched) + len(unmatched),
            "generics_mapped_to_atc": len(matched),
            "note_en": (
                f"Every brand here maps to at least one WHO ATC5 code through its English "
                f"generic name. {len(unmatched)} generic names in the source could not be "
                f"mapped to an ATC5 and are NOT included."
            ),
            "note_fa": (
                f"همهٔ برندهای اینجا از راه نام ژنریک انگلیسی به حداقل یک کد ATC5 وصل شده‌اند. "
                f"{len(unmatched)} نام ژنریک به هیچ کد ATC5 وصل نشد و وارد نشده است."
            ),
        },
        "atc5_fa": fa_generic,
        "brands": {
            name: {
                "atc5": sorted(entry["atc5"]),
                "generic": sorted(entry["generic"]),
                "products": entry["products"],
                "irc": entry["irc"],
                "forms": sorted(entry["forms"])[:4],
                "companies": sorted(entry["companies"])[:2],
            }
            for name, entry in sorted(brands.items())
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xlsx", type=Path, help="the downloaded iran_drug_database.xlsx")
    parser.add_argument("--rows", type=Path, help="rows already parsed to JSON")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    out = args.out or Path(settings.data_dir) / "iran-brands-atc.json"

    if args.rows:
        rows = json.loads(args.rows.read_text(encoding="utf-8"))
        rows = [{k: v for k, v in r.items() if isinstance(v, str)} for r in rows]
        # --rows uses positional letters; translate to the header names the
        # builder expects so both entry points share one code path.
        letter_map = {
            "B": "نام ژنریک (انگلیسی)",
            "C": "نام ژنریک (فارسی)",
            "D": "نام تجاری",
            "E": "فرم دارویی",
            "H": "شرکت سازنده",
            "L": "کد IRC",
        }
        rows = [
            {letter_map.get(k, k): v for k, v in r.items()}
            for r in rows
        ]
    elif args.xlsx:
        rows = read_xlsx(args.xlsx)
    else:
        parser.error("one of --xlsx or --rows is required")

    doc = build(rows)
    cov = doc["coverage"]

    if cov["brands"] == 0:
        print("no brand reached an ATC code; refusing to write", file=sys.stderr)
        return 1
    if cov["generics_mapped_to_atc"] < cov["generics_in_source"] * 0.2:
        print(
            f"only {cov['generics_mapped_to_atc']} of {cov['generics_in_source']} generics "
            "matched — the catalogue or the spelling table has drifted; not writing",
            file=sys.stderr,
        )
        return 2

    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    print(f"  {cov['brands']:,} brands reaching {cov['atc5_reached']:,} ATC5 codes")
    print(
        f"  {cov['generics_mapped_to_atc']:,} of {cov['generics_in_source']:,} generics mapped "
        f"({cov['generics_mapped_to_atc']/cov['generics_in_source']:.1%})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
