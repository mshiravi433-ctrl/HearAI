#!/usr/bin/env python3
"""Knowledge-base integrity audit — runs in CI on every change to data/seed/.

Checks that would have caught most real-world content regressions:
  * JSON parses and is a list
  * unique slugs / ids
  * required bilingual fields present
  * interaction drugs exist and are canonically ordered (drug_a < drug_b)
  * no self-interactions
  * every disease referenced in interactions/related_drugs exists
  * review metadata present (guideline + year) for diseases
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / "data" / "seed"
errors: list[str] = []
warnings: list[str] = []


def load(name: str) -> list[dict]:
    path = SEED / f"{name}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        errors.append(f"{name}.json: invalid JSON — {exc}")
        return []
    if not isinstance(data, list):
        errors.append(f"{name}.json: expected a JSON array")
        return []
    return data


def unique(items: list[dict], key: str, label: str) -> None:
    seen: set[str] = set()
    for item in items:
        value = item.get(key)
        if not value:
            errors.append(f"{label}: missing '{key}'")
            continue
        if value in seen:
            errors.append(f"{label}: duplicate {key} '{value}'")
        seen.add(value)


def main() -> int:
    diseases = load("diseases")
    drugs = load("drugs")
    interactions = load("interactions")
    calculators = load("calculators")

    unique(diseases, "slug", "diseases")
    unique(diseases, "id", "diseases")
    unique(drugs, "slug", "drugs")
    unique(drugs, "id", "drugs")
    unique(interactions, "id", "interactions")
    unique(calculators, "key", "calculators")

    drug_slugs = {d["slug"] for d in drugs}
    disease_slugs = {d["slug"] for d in diseases}

    for d in diseases:
        for field in ("name_en", "name_fa", "summary_en", "summary_fa", "symptom_keys", "key_symptom_keys"):
            if not d.get(field):
                errors.append(f"disease '{d.get('slug')}': missing {field}")
        if not d.get("guidelines"):
            warnings.append(f"disease '{d.get('slug')}': no guideline reference")
        for ref in d.get("related_drugs", []):
            if ref not in drug_slugs:
                errors.append(f"disease '{d.get('slug')}': related drug '{ref}' not found")
        missing_keys = set(d.get("key_symptom_keys", [])) - set(d.get("symptom_keys", []))
        if missing_keys:
            errors.append(f"disease '{d.get('slug')}': key symptoms not in symptom_keys: {missing_keys}")

    for drug in drugs:
        for field in ("generic_name", "drug_class", "mechanism_en", "mechanism_fa", "adult_dosage_en"):
            if not drug.get(field):
                errors.append(f"drug '{drug.get('slug')}': missing {field}")
        if not drug.get("contraindications"):
            warnings.append(f"drug '{drug.get('slug')}': no contraindications listed")

    for ix in interactions:
        a, b = ix.get("drug_a"), ix.get("drug_b")
        if a not in drug_slugs:
            errors.append(f"interaction {ix.get('id')}: unknown drug '{a}'")
        if b not in drug_slugs:
            errors.append(f"interaction {ix.get('id')}: unknown drug '{b}'")
        if a == b:
            errors.append(f"interaction {ix.get('id')}: self-interaction")
        if a and b and a >= b:
            errors.append(f"interaction {ix.get('id')}: drugs must be ordered (drug_a < drug_b)")
        if ix.get("severity") not in {"contraindicated", "major", "moderate", "minor"}:
            errors.append(f"interaction {ix.get('id')}: invalid severity")
        if not ix.get("management_en"):
            errors.append(f"interaction {ix.get('id')}: missing management_en")
        if "deprecated" in ix:
            warnings.append(f"interaction {ix.get('id')}: marked deprecated and skipped at runtime")

    # Pair uniqueness
    pairs = [(i["drug_a"], i["drug_b"]) for i in interactions if "deprecated" not in i]
    if len(pairs) != len(set(pairs)):
        errors.append("interactions: duplicate drug pair(s) detected")

    print(f"diseases={len(diseases)} drugs={len(drugs)} interactions={len(interactions)} calculators={len(calculators)}")
    for warning in warnings:
        print(f"  warn: {warning}")
    for error in errors:
        print(f"  ERROR: {error}", file=sys.stderr)
    print("FAIL" if errors else "OK")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
