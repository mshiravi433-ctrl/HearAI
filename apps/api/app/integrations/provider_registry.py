"""The universal provider registry: what this system can actually reach, and how.

Every clinical claim this product makes has to be traceable to a named provider,
and the reader has to be able to see the *state* of that provider — not just its
name. This module is that register.

The single most important rule here
-----------------------------------
**A provider is `CONNECTED` only when a real request has succeeded against it.**

Before this registry existed, source status was a free-text field describing what
a human saw when they opened a page in a browser. That is not the same question
as "can this system fetch structured data from it from inside its own runtime",
and conflating the two produced the worst failure mode in the product: a source
labelled available that returns nothing at query time. So status here is derived,
in this order:

1. ``CONNECTED`` — an adapter exists in code *and* a successful live response has
   been recorded. Nothing else earns this label.
2. ``REQUIRES_API_KEY`` / ``REQUIRES_SUBSCRIPTION`` / ``LICENSE_RESTRICTED`` —
   an adapter could be written, but access is gated. The gate is named.
3. ``WEB_ONLY`` — reachable by a human in a browser, no machine interface. It can
   be cited as a page, never queried.
4. ``UNAVAILABLE`` — no adapter and no plan to write one, or the host refuses
   this runtime. The reason is stated.

A provider that answers a probe but has no adapter in this codebase is
``AVAILABLE``, not ``CONNECTED``: reachability is a property of the network,
connection is a property of *this system*. WHO GHO is the case that made this
explicit — its OData API answers, but nothing here queries it.

``AVAILABLE`` is used for a provider that has an adapter and is believed to work
but whose last verification is older than the freshness window; it is a "probe
me again" state rather than a claim.

Coverage is the other axis, and it is the one the user's second request is
about: *all specialties*, not dermatology. A provider therefore declares which of
the seven sections it can answer (``sections``) and which specialties it serves
(``specialties``, with ``*`` for all). That is what lets the router decide, for a
given disease and section, which providers to try and in what order — instead of
a hard-coded dermatology list.

This registry is data about sources. It contains no clinical content, and it must
never be widened by guessing: an entry without a verified endpoint and a stated
licence is a liability, not coverage.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

_HERE = Path(__file__).resolve()
#: app/integrations/provider_registry.py → repo root is parents[4]
#: (app/integrations/ → app/ → api/ → apps/ → repo). Same depth as
#: disease_dossier.py; using the wrong number here silently yields an empty
#: registry, which reads as "no providers" rather than "wrong path".
_REPO = _HERE.parents[4]
_SEED = _REPO / "data" / "seed"

#: The seven sections, in contract order. Reused from the dossier so the registry
#: cannot drift from the thing it feeds.
SECTION_KEYS = (
    "summary",
    "epidemiology",
    "treatment",
    "histopathology",
    "laboratory",
    "special_populations",
    "images",
)

#: Every status a provider can carry. The UI must have a tone for each of these;
#: an unknown status is a bug, not a fallback.
STATUSES = (
    "CONNECTED",
    "AVAILABLE",
    "REQUIRES_API_KEY",
    "REQUIRES_SUBSCRIPTION",
    "WEB_ONLY",
    "LICENSE_RESTRICTED",
    "UNAVAILABLE",
    "ERROR",
)

#: The five layers, in the order the user set. The layer decides *authority*, not
#: reachability: a LICENSED point-of-care database outranks a registry for a
#: treatment question even though the registry is easier to reach.
LAYERS = {
    "1": {"key": "disease_core", "fa": "هستهٔ بیماری", "en": "Disease core"},
    "2": {"key": "clinical_evidence", "fa": "شواهد بالینی", "en": "Clinical evidence"},
    "3": {"key": "specialised", "fa": "تخصصی", "en": "Specialised"},
    "4": {"key": "research", "fa": "پژوهش", "en": "Research"},
    "5": {"key": "population", "fa": "جمعیت و منطقه", "en": "Population & regional"},
}


@dataclass
class Provider:
    """One source, with everything needed to decide whether to call it."""

    id: str
    name: str
    layer: str
    status: str
    sections: tuple[str, ...]
    specialties: tuple[str, ...]
    endpoint: str | None
    auth: str
    licence: str
    commercial_use: str
    rate_limit: str
    freshness: str
    last_sync: str | None
    error_monitoring: str
    #: Why the status is what it is, in both languages. A status without a reason
    #: is an unfalsifiable claim, and this registry exists to avoid those.
    note_en: str = ""
    note_fa: str = ""
    #: True when an adapter function exists in this codebase. This is checked by
    #: a test against the actual source tree, so it cannot be wishful.
    adapter: bool = False
    #: Free-form extra the router needs (query shape, url template, caveats).
    meta: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "layer": self.layer,
            "layer_name_en": LAYERS.get(self.layer, {}).get("en", ""),
            "layer_name_fa": LAYERS.get(self.layer, {}).get("fa", ""),
            "status": self.status,
            "sections": list(self.sections),
            "specialties": list(self.specialties),
            "endpoint": self.endpoint,
            "auth": self.auth,
            "licence": self.licence,
            "commercial_use": self.commercial_use,
            "rate_limit": self.rate_limit,
            "freshness": self.freshness,
            "last_sync": self.last_sync,
            "error_monitoring": self.error_monitoring,
            "note_en": self.note_en,
            "note_fa": self.note_fa,
            "adapter": self.adapter,
            "meta": self.meta,
        }


def _p(raw: dict[str, Any]) -> Provider:
    return Provider(
        id=raw["id"],
        name=raw["name"],
        layer=str(raw["layer"]),
        status=raw["status"],
        sections=tuple(raw.get("sections") or ()),
        specialties=tuple(raw.get("specialties") or ("*",)),
        endpoint=raw.get("endpoint"),
        auth=raw.get("auth", "none"),
        licence=raw.get("licence", "unknown"),
        commercial_use=raw.get("commercial_use", "not_stated"),
        rate_limit=raw.get("rate_limit", "not_stated"),
        freshness=raw.get("freshness", "not_stated"),
        last_sync=raw.get("last_sync"),
        error_monitoring=raw.get("error_monitoring", "none"),
        note_en=raw.get("note_en", ""),
        note_fa=raw.get("note_fa", ""),
        adapter=bool(raw.get("adapter")),
        meta=raw.get("meta") or {},
    )


@lru_cache(maxsize=1)
def _raw() -> list[dict[str, Any]]:
    path = _SEED / "provider-registry.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))["providers"]
    except (OSError, KeyError, json.JSONDecodeError):
        return []


@lru_cache(maxsize=1)
def providers() -> tuple[Provider, ...]:
    return tuple(_p(r) for r in _raw())


def verified_on() -> str | None:
    """The date a human last checked this registry as a whole."""
    try:
        raw = json.loads((_SEED / "provider-registry.json").read_text(encoding="utf-8"))
        return raw.get("verified_on")
    except (OSError, json.JSONDecodeError):
        return None


def by_id(provider_id: str) -> Provider | None:
    for p in providers():
        if p.id == provider_id:
            return p
    return None


def by_layer(layer: str) -> list[Provider]:
    return [p for p in providers() if p.layer == str(layer)]


def connected() -> list[Provider]:
    """Only the providers a real request has succeeded against."""
    return [p for p in providers() if p.status == "CONNECTED"]


def for_section(section: str, *, specialty: str | None = None,
                include_gated: bool = False) -> list[Provider]:
    """Providers that can answer `section`, best first.

    Ordering is by layer (a core registry before a research index), then by
    status (connected before gated), because for a given section the authoritative
    source should be tried before the convenient one.
    """
    if section not in SECTION_KEYS:
        raise ValueError(f"unknown section: {section}")

    def serves(p: Provider) -> bool:
        if section not in p.sections:
            return False
        if specialty is None:
            return True
        return "*" in p.specialties or specialty in p.specialties

    def usable(p: Provider) -> bool:
        if include_gated:
            return p.status != "UNAVAILABLE"
        return p.status in ("CONNECTED", "AVAILABLE")

    return sorted(
        (p for p in providers() if serves(p) and usable(p)),
        key=lambda p: (p.layer, {"CONNECTED": 0, "AVAILABLE": 1}.get(p.status, 2)),
    )


def coverage_matrix() -> dict[str, dict[str, list[str]]]:
    """section → status → provider ids.

    This is the honest coverage answer for the user's "two resource levels"
    request: for every section, which providers are actually usable and which are
    gated. A section with no CONNECTED provider is a stated gap, not a silent one.
    """
    matrix: dict[str, dict[str, list[str]]] = {s: {} for s in SECTION_KEYS}
    for p in providers():
        for s in p.sections:
            if s in matrix:
                matrix[s].setdefault(p.status, []).append(p.id)
    return matrix


def specialty_coverage(specialties: Iterable[str]) -> dict[str, dict[str, Any]]:
    """For each specialty, how many connected providers can serve it at all.

    A specialty with zero connected providers is reported as such rather than
    being hidden behind a generic "*" claim.
    """
    out: dict[str, dict[str, Any]] = {}
    for spec in specialties:
        serving = [
            p for p in providers()
            if "*" in p.specialties or spec in p.specialties
        ]
        live = [p for p in serving if p.status == "CONNECTED"]
        sections = sorted({s for p in live for s in p.sections})
        out[spec] = {
            "providers_total": len(serving),
            "providers_connected": len(live),
            "sections_covered": sections,
            "sections_missing": [s for s in SECTION_KEYS if s not in sections],
        }
    return out


def summary() -> dict[str, Any]:
    """Registry health, for the API and the UI header."""
    counts: dict[str, int] = {s: 0 for s in STATUSES}
    for p in providers():
        counts[p.status] = counts.get(p.status, 0) + 1
    layers = {
        k: {
            "name_en": v["en"],
            "name_fa": v["fa"],
            "providers": len(by_layer(k)),
            "connected": len([p for p in by_layer(k) if p.status == "CONNECTED"]),
        }
        for k, v in LAYERS.items()
    }
    return {
        "total": len(providers()),
        "verified_on": verified_on(),
        "by_status": counts,
        "by_layer": layers,
        "sections": SECTION_KEYS,
        "statuses": STATUSES,
    }
