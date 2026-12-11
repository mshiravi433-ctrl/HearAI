"""
Import Iranian trade names from a source file, refusing anything unattributable.

USAGE
    .venv/bin/python -m app.scripts.import_iran_brands --file source.json [--dry-run]

SOURCE FORMAT
    {
      "source": "irc.fda.gov.ir (read 2026-12-10)",
      "products": [
        {"brand_fa": "...", "brand_en": "...", "manufacturer": "...",
         "registration": "...", "form": "...", "otc": false,
         "generic": "metoprolol"}          // either a known slug…
        {"brand_fa": "...", ..., "generic_name": "Metoprolol succinate"} // …or a name to match
      ]
    }

WHY IT REFUSES INSTEAD OF SKIPPING
    A skipped row leaves a drug looking unregistered when it may be registered and
    merely unmatched. The importer therefore reports every refusal with its reason
    and exits non-zero, so an incomplete import cannot look like a successful one.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.iran_brands import validate_entry


def _load_kb_slugs() -> dict[str, str]:
    """slug -> generic_name, and lowercased generic_name -> slug, for matching."""
    path = Path(settings.data_dir) / "drugs.json"
    drugs = json.loads(path.read_text(encoding="utf-8"))
    by_slug = {d["slug"]: d["generic_name"] for d in drugs}
    return by_slug


def _resolve_generic(row: dict[str, Any], by_slug: dict[str, str]) -> str | None:
    slug = row.get("generic")
    if slug:
        return slug if slug in by_slug else None
    name = (row.get("generic_name") or "").strip().lower()
    if not name:
        return None
    for slug_, generic in by_slug.items():
        if generic.lower() == name or name in generic.lower():
            return slug_
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", required=True, help="source JSON as described in the docstring")
    ap.add_argument("--dry-run", action="store_true", help="report without writing")
    args = ap.parse_args(argv)

    raw = json.loads(Path(args.file).read_text(encoding="utf-8"))
    source = str(raw.get("source", "")).strip()
    products = raw.get("products") or []
    if not source:
        print("REFUSED: the source file does not name its source.", file=sys.stderr)
        return 2

    by_slug = _load_kb_slugs()
    out: dict[str, list[dict[str, Any]]] = {}
    refusals: list[str] = []

    for i, row in enumerate(products, start=1):
        # The source is the file's, unless a row overrides it — which lets one
        # import mix a regulator list with a manufacturer leaflet.
        row.setdefault("source", source)
        slug = _resolve_generic(row, by_slug)
        if slug is None:
            refusals.append(f"row {i}: no drug matches {row.get('generic') or row.get('generic_name')!r}")
            continue
        entry = {k: v for k, v in row.items() if k not in {"generic", "generic_name"}}
        try:
            validated = validate_entry(entry)
        except Exception as exc:
            refusals.append(f"row {i} ({slug}): {exc}")
            continue
        out.setdefault(slug, []).append(validated.model_dump(exclude_none=True))

    target = Path(settings.data_dir) / "iran-brands.json"
    existing = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
    merged = existing.get("drugs", {})
    for slug, entries in out.items():
        by_brand = {e["brand_fa"]: e for e in merged.get(slug, [])}
        for entry in entries:
            by_brand[entry["brand_fa"]] = entry
        merged[slug] = sorted(by_brand.values(), key=lambda e: e["brand_fa"])

    print(f"source: {source}")
    print(f"matched: {sum(len(v) for v in out.values())} products across {len(out)} drugs")
    if refusals:
        print(f"refused: {len(refusals)}", file=sys.stderr)
        for r in refusals:
            print(f"  {r}", file=sys.stderr)
    if args.dry_run:
        print("dry run: nothing written")
        return 1 if refusals else 0

    existing["drugs"] = merged
    existing["version"] = str(raw.get("version", existing.get("version", "1.0.0")))
    existing["last_updated"] = str(raw.get("last_updated", existing.get("last_updated", "")))
    existing["source_note_en"] = f"Iranian trade names imported from {source}."
    existing["source_note_fa"] = f"نام‌های تجاری ایرانی از {source} وارد شده است."
    target.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"written: {target}")
    return 1 if refusals else 0


if __name__ == "__main__":
    raise SystemExit(main())
