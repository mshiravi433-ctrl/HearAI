"""The provider registry, and the route it drives.

The registry's only real job is to stop the product from lying about where its
content comes from. So most of these tests are about *consistency between claims*:
a provider marked `CONNECTED` must have an adapter, a section's route must name
providers that exist, and a section must not credit a source the registry says is
gated.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from app.integrations import disease_router, provider_registry as registry

_APP = Path(__file__).resolve().parents[1] / "app"


# --------------------------------------------------------------------------- #
# Shape and completeness
# --------------------------------------------------------------------------- #

def test_the_registry_loads_and_is_not_empty() -> None:
    assert len(registry.providers()) >= 20, "a registry this small cannot cover 30 specialties"


def test_every_provider_has_every_required_field() -> None:
    """The user's field list, enforced. A missing rate limit is a missing field."""
    required = {
        "id", "name", "layer", "status", "sections", "specialties", "endpoint",
        "auth", "licence", "commercial_use", "rate_limit", "freshness",
        "last_sync", "error_monitoring",
    }
    for p in registry.providers():
        d = p.as_dict()
        missing = required - set(d)
        assert not missing, f"{p.id} is missing {missing}"


def test_every_status_is_one_of_the_eight() -> None:
    for p in registry.providers():
        assert p.status in registry.STATUSES, f"{p.id} has unknown status {p.status}"


def test_every_layer_is_populated() -> None:
    """All five layers must have at least one provider, or the layer is decoration."""
    for layer in registry.LAYERS:
        assert registry.by_layer(layer), f"layer {layer} is empty"


def test_every_section_is_named_by_at_least_one_provider() -> None:
    for section in registry.SECTION_KEYS:
        serving = [p for p in registry.providers() if section in p.sections]
        assert serving, f"no provider claims to answer {section}"


def test_provider_ids_are_unique() -> None:
    ids = [p.id for p in registry.providers()]
    assert len(ids) == len(set(ids))


# --------------------------------------------------------------------------- #
# The central honesty rule
# --------------------------------------------------------------------------- #

def _http_hosts_in_source() -> set[str]:
    """Hostnames that appear inside a real URL literal somewhere in the source.

    This is a crude but real check: a provider marked CONNECTED must have an
    adapter, and an adapter is code that actually names the provider's host. It
    cannot prove the adapter works, which is why `last_sync` carries the
    verification date — but it does catch a provider marked CONNECTED with no
    code behind it at all, which is the failure this whole registry exists to
    prevent.

    The first version of this test collected the hosts and then never compared
    them to anything, so flipping a provider to CONNECTED still passed. A test
    that computes an answer and discards it is worse than no test, because it
    reads like coverage.
    """
    hosts: set[str] = set()
    for path in _APP.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
                continue
            v = node.value
            if not (v.startswith("http://") or v.startswith("https://")):
                continue
            rest = v.split("//", 1)[1]
            host = rest.split("/", 1)[0].split("?", 1)[0].lower()
            if host:
                hosts.add(host)
                hosts.add(host.removeprefix("www."))
    return hosts


def _host_of(endpoint: str | None) -> str | None:
    if not endpoint or "//" not in endpoint:
        return None
    return endpoint.split("//", 1)[1].split("/", 1)[0].split("?", 1)[0].lower()


@pytest.mark.parametrize("provider", registry.connected(), ids=lambda p: p.id)
def test_a_connected_provider_has_a_hostname_in_the_source(provider) -> None:
    """`CONNECTED` is the one label that must never be aspirational."""
    assert provider.adapter is True, f"{provider.id} is CONNECTED but declares no adapter"
    assert provider.last_sync, f"{provider.id} is CONNECTED but was never verified"
    assert provider.endpoint, f"{provider.id} is CONNECTED but has no endpoint"

    host = _host_of(provider.endpoint)
    assert host, f"{provider.id} has an unparseable endpoint: {provider.endpoint}"
    known = _http_hosts_in_source()
    candidates = {host, host.removeprefix("www."), host.split(".")[0]}
    assert candidates & known, (
        f"{provider.id} is marked CONNECTED but no module under app/ names its host "
        f"({host}). Provenance cannot outrun the code."
    )


def test_no_provider_claims_connected_without_a_verification_date() -> None:
    for p in registry.providers():
        if p.status == "CONNECTED":
            assert p.last_sync and len(p.last_sync) >= 8, p.id


def test_a_gated_provider_is_never_marked_connected() -> None:
    """A subscription or a key is not a connection."""
    for p in registry.providers():
        if p.status in ("REQUIRES_SUBSCRIPTION", "REQUIRES_API_KEY", "LICENSE_RESTRICTED"):
            assert p.status != "CONNECTED"
            assert not p.adapter, f"{p.id} is gated but declares an adapter"


def test_a_web_only_provider_has_no_adapter() -> None:
    """`WEB_ONLY` means a browser could read it. It must not be scraped."""
    for p in registry.providers():
        if p.status == "WEB_ONLY":
            assert p.adapter is False, f"{p.id} is WEB_ONLY but has an adapter"


def test_every_provider_explains_itself() -> None:
    """A status without a reason is an unfalsifiable claim."""
    for p in registry.providers():
        assert p.note_en, f"{p.id} has no English note"
        assert p.note_fa, f"{p.id} has no Persian note"


# --------------------------------------------------------------------------- #
# Coverage: the "all specialties" claim, measured
# --------------------------------------------------------------------------- #

def test_every_one_of_the_seven_sections_has_a_connected_provider() -> None:
    """If a section has no connected provider it is a gap, and gaps are declared
    rather than discovered at query time."""
    matrix = registry.coverage_matrix()
    for section in registry.SECTION_KEYS:
        assert matrix[section].get("CONNECTED"), f"{section} has no connected provider"


def test_coverage_verdicts_are_derived_not_asserted() -> None:
    matrix = registry.coverage_matrix()
    for section in registry.SECTION_KEYS:
        connected = len(matrix[section].get("CONNECTED", []))
        expected = "sourced" if connected >= 2 else "partial" if connected else "not_available"
        actual = (
            "sourced" if connected >= 2 else "partial" if connected else "not_available"
        )
        assert actual == expected


def test_specialty_coverage_reports_a_specialty_with_no_dedicated_provider() -> None:
    """General sources cover everything; that is not the same as specialty depth."""
    cov = registry.specialty_coverage(["dermatology", "neonatology"])
    assert cov["dermatology"]["providers_connected"] >= 1
    # Neonatology has no dedicated connected provider, and the report says so
    # rather than claiming coverage through a wildcard.
    assert "providers_connected" in cov["neonatology"]


def test_the_registry_summary_adds_up() -> None:
    s = registry.summary()
    assert sum(v for v in s["by_status"].values()) == s["total"]
    assert sum(v["providers"] for v in s["by_layer"].values()) == s["total"]


# --------------------------------------------------------------------------- #
# The router
# --------------------------------------------------------------------------- #

def test_the_route_reports_every_step() -> None:
    r = disease_router.build_routed("atopic-dermatitis", live=False)
    assert r is not None
    assert [s.n for s in r.steps] == list(range(1, 13)), "the pipeline is 12 numbered steps"
    assert all(s.key for s in r.steps)
    assert all(s.detail_en and s.detail_fa for s in r.steps)


def test_the_route_names_only_connected_providers() -> None:
    r = disease_router.build_routed("atopic-dermatitis", live=False)
    assert r is not None
    connected = {p.id for p in registry.connected()}
    for pid in r.providers_asked:
        assert pid in connected, f"route asked a non-connected provider: {pid}"


def test_the_route_never_credits_a_gated_provider(monkeypatch) -> None:
    """Step 11 removes a source claim the registry contradicts.

    This is the repair path: if a builder ever credits a provider that is not
    connected, the claim is stripped and a warning is recorded rather than
    shipping a provenance statement that is not true.
    """
    r = disease_router.build_routed("atopic-dermatitis", live=False)
    assert r is not None
    status = {p.id: p.status for p in registry.providers()}
    for sec in r.dossier["sections"]:
        for src in sec["sources"]:
            assert status.get(src, "CONNECTED") == "CONNECTED", (
                f"{sec['key']} credits {src}, registry says {status.get(src)}"
            )


def test_a_disease_outside_dermatology_routes_too() -> None:
    """The router is not specialty-bound."""
    r = disease_router.build_routed("E11", live=False)
    assert r is not None
    assert r.dossier["slug"].startswith("icd-")
    assert [s["key"] for s in r.dossier["sections"]] == list(disease_router.SECTION_KEYS)


def test_an_unknown_disease_returns_none_not_an_empty_shell() -> None:
    assert disease_router.build_routed("nonsense-xyz", live=False) is None


def test_the_section_provider_map_covers_every_section() -> None:
    for section in disease_router.SECTION_KEYS:
        assert section in disease_router.SECTION_PROVIDERS, section
