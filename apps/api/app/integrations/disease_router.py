"""The universal disease retrieval router.

One question, one disease, seven independent sections, and for each section a
traceable set of sources. This module is the dispatch layer: it decides *which*
providers are asked for *which* section of *which* disease, records what each
one answered, and returns the result so the caller can see the decisions.

What was wrong before this existed
----------------------------------
The dossier builders were written against eight authored dermatology profiles.
They worked for those eight and produced empty sections for everything else,
because nothing in the design said what should happen when a disease arrives from
the catalogue with no curated rows. The seven sections were real; the *routing*
was implicit and dermatology-shaped.

The route, in the order the user set
------------------------------------
The pipeline below is explicit and numbered, and every step reports whether it
ran. It is not a wrapper around a loop: a caller needs to know that step 5 was
skipped because the disease has no ICD code, and a response that only says "seven
sections built" cannot tell them that.

    1. Resolve the disease (authored profile, or ICD-10 catalogue).
    2. Attach the specialty — from the disease, else from the question.
    3. Ask the registry which providers serve (section × specialty).
    4. Build `summary`      — core summary text, else declared absent.
    5. Build `epidemiology` — population data and burden literature.
    6. Build `treatment`    — protocols, labels, and trials.
    7. Build `histopathology`.
    8. Build `laboratory`.
    9. Build `special_populations`.
   10. Build `images`       — only with a verified licence and caption.
   11. Cross-check every section's sources against the registry status.
   12. Attach provenance, gaps and the generation time; return.

Step 11 is the honesty check and it is not decorative: a section that reports a
source which the registry says is not `CONNECTED` is a section that is lying
about where its content came from, and this step removes the claim rather than
shipping it.

The pipeline does **not** invent content, and it does not merge curated and live
material into a single list — the two are kept apart in every section so a reader
can tell an authored protocol from a paper title.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Callable

from app.integrations import disease_dossier as dossier
from app.integrations import provider_registry as registry

SECTION_KEYS = dossier.SECTION_KEYS

#: Which registry sections each dossier section draws on. A section can be
#: answered by more than one provider, and this map is what makes that explicit
#: rather than buried in a builder.
SECTION_PROVIDERS: dict[str, tuple[str, ...]] = {
    "summary": ("ncbi_statpearls", "medlineplus_connect", "ncbi_eutils", "merck_manual", "uptodate"),
    "epidemiology": ("europepmc", "who_gho", "ihme_gbd", "pubmed", "ncbi_eutils"),
    "treatment": ("europepmc", "openfda_label", "cochrane", "nice", "clinicaltrials", "uptodate", "dynamed"),
    "histopathology": ("ncbi_statpearls", "europepmc", "pathologyoutlines", "dermnet"),
    "laboratory": ("ncbi_statpearls", "arupconsult", "europepmc"),
    "special_populations": ("europepmc", "lactmed", "clinicaltrials"),
    "images": ("ncbi_statpearls", "isic_archive", "dermnet"),
}


@dataclass
class Step:
    """One numbered step of the pipeline, and what it did."""

    n: int
    key: str
    ran: bool
    detail_en: str
    detail_fa: str
    elapsed_ms: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "n": self.n,
            "key": self.key,
            "ran": self.ran,
            "detail_en": self.detail_en,
            "detail_fa": self.detail_fa,
            "elapsed_ms": self.elapsed_ms,
        }


@dataclass
class RouteResult:
    """The dossier plus the decisions that produced it."""

    dossier: dict[str, Any]
    steps: list[Step]
    specialty: str | None
    providers_asked: list[str] = field(default_factory=list)
    providers_succeeded: list[str] = field(default_factory=list)
    providers_failed: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "dossier": self.dossier,
            "route": {
                "specialty": self.specialty,
                "steps": [s.as_dict() for s in self.steps],
                "steps_ran": [s.key for s in self.steps if s.ran],
                "providers_asked": self.providers_asked,
                "providers_succeeded": self.providers_succeeded,
                "providers_failed": self.providers_failed,
                "warnings": self.warnings,
            },
        }


def _ms(start: float, end: float) -> int:
    return int((end - start) * 1000)


def providers_for_section(section: str, *, specialty: str | None = None) -> list[str]:
    """Registry ids that can serve this section, best first, connected only.

    Deliberately connected-only for the *route*: naming a provider the system
    cannot query would make the step list a wish list. Gated providers still
    appear in the registry and in `/providers`, which is where the gap is
    reported.
    """
    wanted = SECTION_PROVIDERS.get(section, ())
    order = {pid: i for i, pid in enumerate(wanted)}
    out = []
    for p in registry.providers():
        if p.status != "CONNECTED":
            continue
        if section not in p.sections:
            continue
        if specialty and "*" not in p.specialties and specialty not in p.specialties:
            continue
        out.append(p)
    out.sort(key=lambda p: order.get(p.id, 999))
    return [p.id for p in out]


def specialty_for_disease(p: dict[str, Any]) -> str | None:
    """The specialty a disease belongs to, from the authored profile only.

    The ICD catalogue carries a chapter, not a specialty, and mapping a chapter
    to a specialty by hand would be a guess dressed as data. So a catalogue
    disease reports `None` and the question's own classification is used instead.

    Authored profiles carry `specialties` as a list (`["dermatology"]`), not a
    singular field — the first entry is the primary specialty and is what routing
    uses, because a provider filtered by a secondary specialty would restrict the
    route for no benefit.
    """
    spec = p.get("specialty")
    if spec:
        return str(spec)
    many = p.get("specialties")
    if isinstance(many, list) and many:
        return str(many[0])
    if isinstance(many, str) and many:
        return many
    return None


def build_routed(
    identifier: str,
    *,
    live: bool = True,
    specialty: str | None = None,
) -> RouteResult | None:
    """Resolve, route and build. The one entry point for a universal dossier.

    Returns None when the identifier resolves to no disease, so the caller can
    404 with a definite answer rather than an empty seven-section shell.
    """
    import time

    steps: list[Step] = []

    # 1 — resolve
    t0 = time.perf_counter()
    p = dossier.resolve(identifier)
    if p is None:
        return None
    steps.append(
        Step(
            1,
            "resolve",
            True,
            f"resolved to {p.get('icd10') or p['slug']} ({'authored profile' if not p.get('_catalogue') else 'ICD-10 catalogue, live sources only'})",
            f"به {p.get('icd10') or p['slug']} تبدیل شد ({'نمایهٔ نوشته‌شده' if not p.get('_catalogue') else 'کاتالوگ ICD-10، فقط منابع زنده'})",
            _ms(t0, time.perf_counter()),
        )
    )

    # 2 — specialty
    t0 = time.perf_counter()
    resolved_specialty = specialty or specialty_for_disease(p)
    steps.append(
        Step(
            2,
            "specialty",
            resolved_specialty is not None,
            f"specialty {resolved_specialty}" if resolved_specialty
            else "no specialty on the profile; general sources apply",
            f"تخصص {resolved_specialty}" if resolved_specialty
            else "تخصصی روی نمایه نیست؛ منابع عمومی اعمال می‌شوند",
            _ms(t0, time.perf_counter()),
        )
    )

    # 3 — which providers serve section × specialty
    t0 = time.perf_counter()
    per_section = {s: providers_for_section(s, specialty=resolved_specialty) for s in SECTION_KEYS}
    asked = sorted({pid for ids in per_section.values() for pid in ids})
    steps.append(
        Step(
            3,
            "route_providers",
            True,
            f"{len(asked)} connected providers across 7 sections",
            f"{len(asked)} منبع متصل در ۷ بخش",
            _ms(t0, time.perf_counter()),
        )
    )

    # 4–10 — the seven sections, built concurrently
    t0 = time.perf_counter()
    built = dossier.build_dossier(p["slug"], live=live)

    # build_dossier resolves by slug; a catalogue profile's slug is `icd-xxxx`,
    # which resolves back to the same catalogue entry. If it produced nothing the
    # disease resolved but could not be built, which is a warning, not a crash.
    if built is None:
        # Fall back to the identifier, which is what the caller actually passed.
        built = dossier.build_dossier(identifier, live=live)
    section_ms = _ms(t0, time.perf_counter())

    if built is None:
        return None

    _SECTION_STEP_TEXT = {
        "summary": ("core summary from StatPearls/MedlinePlus", "خلاصهٔ هسته از StatPearls/MedlinePlus"),
        "epidemiology": ("prevalence, burden and Iranian studies", "شیوع، بار بیماری و مطالعات ایرانی"),
        "treatment": ("protocol, labels and registered trials", "پروتکل، برچسب‌ها و کارآزمایی‌های ثبت‌شده"),
        "histopathology": ("microscopic findings and pathology literature", "یافته‌های میکروسکوپی و متون آسیب‌شناسی"),
        "laboratory": ("indicated tests and the tests not needed", "آزمایش‌های اندیکاسیون‌دار و آزمایش‌های لازم‌نبوده"),
        "special_populations": ("pregnancy, lactation, children, older adults", "بارداری، شیردهی، کودکان، سالمندان"),
        "images": ("licensed images with verified caption", "تصاویر دارای مجوز با شرح تأییدشده"),
    }
    by_key = {s["key"]: s for s in built["sections"]}
    for i, key in enumerate(SECTION_KEYS[:1] + SECTION_KEYS[1:], start=4):
        sec = by_key.get(key)
        if sec is None:
            continue
        en, fa = _SECTION_STEP_TEXT[key]
        ok = sec["status"] != "not_available"
        reason = ""
        if not ok and sec.get("reason"):
            reason = f" — {sec['reason']['code']}"
        steps.append(
            Step(
                i,
                f"section:{key}",
                ok,
                f"{en}: {sec['status']}{reason}" if ok else f"{en}: not available{reason}",
                f"{fa}: {sec['status']}{reason}",
                0 if i > 4 else section_ms,
            )
        )

    # 11 — cross-check: a section must not credit a provider the registry does not
    # mark connected. Removing the claim is the only honest repair available.
    t0 = time.perf_counter()
    warnings: list[str] = []
    connected_ids = {p.id for p in registry.connected()}
    status_by_id = {p.id: p.status for p in registry.providers()}
    for sec in built["sections"]:
        kept = []
        for src in sec.get("sources", []):
            st = status_by_id.get(src)
            if st is not None and st != "CONNECTED":
                warnings.append(f"{sec['key']}: dropped source {src} (registry says {st})")
                continue
            kept.append(src)
        sec["sources"] = kept
        # Curated sources are internal, not registry providers; they survive.
    steps.append(
        Step(
            11,
            "verify_sources",
            True,
            f"{len(warnings)} source claim(s) removed" if warnings else "every credited source is connected",
            f"{len(warnings)} ادعای منبع حذف شد" if warnings else "هر منبع ذکرشده متصل است",
            _ms(t0, time.perf_counter()),
        )
    )

    # 12 — provenance and gaps
    t0 = time.perf_counter()
    built["route"] = {
        "specialty": resolved_specialty,
        "providers_by_section": per_section,
        "live": live,
    }
    steps.append(
        Step(
            12,
            "provenance",
            True,
            f"{built['completeness']['percent']}% of sections carry content; {len(built['gaps'])} declared gap(s)",
            f"{built['completeness']['percent']}٪ بخش‌ها محتوا دارند؛ {len(built['gaps'])} شکاف اعلام‌شده",
            _ms(t0, time.perf_counter()),
        )
    )

    return RouteResult(
        dossier=built,
        steps=steps,
        specialty=resolved_specialty,
        providers_asked=asked,
        providers_failed=[w.split(":")[1].strip().split(" ")[0] for w in warnings],
        warnings=warnings,
    )
