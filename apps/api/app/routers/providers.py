"""The provider registry over HTTP.

Deliberately its own router rather than a corner of `/dermatology`: the registry
describes sources for *every* specialty, and burying it under a dermatology path
would repeat the mistake this whole change is meant to fix.

These endpoints are read-only and answer three different questions:

* ``/providers`` — what sources exist, what state each is in, and why;
* ``/providers/coverage`` — for each of the seven sections, which providers can
  actually answer it today, and which cannot;
* ``/providers/specialties`` — for a list of specialties, how much real coverage
  exists, so "all specialties" is a measured claim rather than a slogan.

Nothing here returns clinical content, and nothing here claims a provider works
because a human could open its website.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.integrations import provider_registry as registry

router = APIRouter(prefix="/providers", tags=["providers"])


@router.get("")
def list_providers(
    layer: str | None = Query(None, description="1–5, or a layer key such as research"),
    status: str | None = Query(None, description="One of the eight registry statuses"),
    section: str | None = Query(None, description="One of the seven dossier sections"),
    specialty: str | None = Query(None, description="A specialty id, e.g. cardiology"),
) -> dict[str, Any]:
    """The registry, filtered.

    An unknown *filter value* is a 422 rather than an empty list: a typo in
    `status=CONECTED` must not read as "no providers".
    """
    items = list(registry.providers())

    if layer is not None:
        key = layer.strip()
        if key not in registry.LAYERS and key not in {
            v["key"] for v in registry.LAYERS.values()
        }:
            raise HTTPException(422, f"unknown layer: {layer}")
        items = [p for p in items if p.layer == key or registry.LAYERS.get(p.layer, {}).get("key") == key]

    if status is not None:
        want = status.strip().upper()
        if not want.replace(" ", "_") in registry.STATUSES:
            raise HTTPException(422, f"unknown status: {status}")
        items = [p for p in items if p.status == want.replace(" ", "_")]

    if section is not None:
        if section not in registry.SECTION_KEYS:
            raise HTTPException(422, f"unknown section: {section}")
        items = [p for p in items if section in p.sections]

    if specialty is not None:
        items = [p for p in items if "*" in p.specialties or specialty in p.specialties]

    return {
        "count": len(items),
        "providers": [p.as_dict() for p in items],
        "summary": registry.summary(),
        "note_en": (
            "`CONNECTED` means an adapter exists in this codebase and a live request has "
            "succeeded from the production runtime. A provider a human can read in a "
            "browser is `WEB_ONLY`, which is a citation target, not a query target."
        ),
        "note_fa": (
            "«CONNECTED» یعنی آداپتر در این کد وجود دارد و یک درخواست زنده از محیط تولید "
            "موفق بوده است. منبعی که انسان می‌تواند در مرورگر بخواند «WEB_ONLY» است، یعنی "
            "هدف ارجاع، نه هدف پرس‌وجو."
        ),
    }


@router.get("/summary")
def provider_summary() -> dict[str, Any]:
    """Counts by status and by layer — the header numbers for a status page."""
    return registry.summary()


@router.get("/coverage")
def coverage() -> dict[str, Any]:
    """For each of the seven sections, which providers can actually answer it.

    This is the honest answer to "two resource levels". For each section it lists
    the providers by status, so a section served by one connected source is
    visibly thinner than one served by eight — instead of both looking covered.
    """
    matrix = registry.coverage_matrix()
    out: dict[str, Any] = {}
    for section in registry.SECTION_KEYS:
        by_status = matrix.get(section, {})
        connected = by_status.get("CONNECTED", [])
        out[section] = {
            "providers_by_status": by_status,
            "connected_count": len(connected),
            "usable_count": len(connected) + len(by_status.get("AVAILABLE", [])),
            # The strongest statement the data supports: a section with zero
            # connected providers is a stated gap.
            "verdict": (
                "sourced" if len(connected) >= 2
                else "partial" if connected
                else "not_available"
            ),
        }
    return {
        "sections": out,
        "section_order": list(registry.SECTION_KEYS),
        "note_en": (
            "`verdict` is derived from connected provider count, not from clinical "
            "completeness: two or more connected providers can answer the section, one "
            "can answer it thinly, none means the section is a stated gap."
        ),
        "note_fa": (
            "«verdict» از تعداد منابع متصل گرفته می‌شود، نه از کامل‌بودن بالینی: دو یا چند "
            "منبع متصل می‌توانند بخش را پاسخ دهند، یکی به‌طور ناقص، و هیچ‌کدام یعنی بخش "
            "یک شکاف اعلام‌شده است."
        ),
    }


@router.get("/specialties")
def specialties(
    specialties: str | None = Query(
        None,
        description="Comma-separated specialty ids. Defaults to the 30-specialty set.",
    )
) -> dict[str, Any]:
    """How much real coverage exists per specialty.

    The default list is the 30 specialties the system aims to serve. For each one
    the response says how many connected providers can serve it and which of the
    seven sections they cover — so a specialty with no connected provider is
    reported, not hidden behind a wildcard.
    """
    if specialties:
        wanted = [s.strip() for s in specialties.split(",") if s.strip()]
    else:
        wanted = list(SPECIALTY_SET)
    if not wanted:
        raise HTTPException(422, "no specialties given")
    return {
        "specialties": registry.specialty_coverage(wanted),
        "count": len(wanted),
        "note_en": (
            "A specialty served only by `*` providers is covered by general sources, not by "
            "a specialty-specific one. That distinction is kept because a dermatology "
            "question and a nephrology question are not equally served by a general index."
        ),
        "note_fa": (
            "تخصصی که فقط منابع «*» آن را پوشش می‌دهند، توسط منابع عمومی پوشش داده می‌شود، "
            "نه یک منبع مخصوص آن تخصص. این تفاوت نگه داشته می‌شود زیرا پرسش پوستی و پرسش "
            "کلیوی به‌یک‌اندازه با یک نمایهٔ عمومی پاسخ نمی‌گیرند."
        ),
    }


#: The specialties this system aims to serve. Kept here rather than inferred from
#: the dermatology seed, because the whole point is that dermatology is now one of
#: thirty rather than the only one.
SPECIALTY_SET = (
    "internal_medicine",
    "family_medicine",
    "cardiology",
    "pulmonology",
    "gastroenterology",
    "hepatology",
    "nephrology",
    "urology",
    "endocrinology",
    "neurology",
    "psychiatry",
    "rheumatology",
    "orthopaedics",
    "haematology",
    "oncology",
    "infectious_disease",
    "dermatology",
    "ophthalmology",
    "ent",
    "obstetrics",
    "gynaecology",
    "paediatrics",
    "neonatology",
    "geriatrics",
    "emergency_medicine",
    "anaesthesiology",
    "radiology",
    "pathology",
    "rehabilitation",
    "allergy",
)
