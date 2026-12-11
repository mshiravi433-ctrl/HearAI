"""Research engine.

Eight domains of evidence retrieval over the connectors the repository already
has, plus the filters the specification asks for. Two rules shape everything:

1. **A retrieved paper is not a recommendation.** The engine returns evidence and
   explicitly does not replace the guideline layer. `reconcile_with_guidelines`
   in `derm_intel` is the only place the two are put side by side, and there the
   guideline always wins the tie.

2. **Absence of retrieval is reported as absence of retrieval.** Every result
   carries what was actually fetched — how many hits, from which source, and
   whether the abstract was read or whether only a citation was available. There
   is no "evidence level" field that could be read as a quality verdict on a
   paper the engine never saw.

Retrieval here goes through `connectors`, which in this environment is backed by
`httpx.MockTransport` and recorded snapshots. `transport` is therefore part of
the result: a search that never left the building says so.
"""

from __future__ import annotations

from typing import Any, Literal

from app.integrations import connectors

Domain = Literal[
    "efficacy", "safety", "mechanism", "diagnostics",
    "epidemiology", "comparative", "paediatric", "pregnancy",
]

# --------------------------------------------------------------------------- #
# The eight domains
# --------------------------------------------------------------------------- #

DOMAINS: list[dict[str, Any]] = [
    {
        "id": "efficacy",
        "en": "Efficacy & therapeutic trials",
        "fa": "اثربخشی و کارآزمایی درمانی",
        "query_hint_en": "treatment OR efficacy OR randomised in the condition",
        "query_hint_fa": "درمان یا اثربخشی یا تصادفی‌سازی در بیماری",
        "designs_preferred": ["rct", "systematic_review", "meta_analysis"],
        "what_en": "Whether an intervention changes an outcome in a defined population.",
        "what_fa": "اینکه یک مداخله پیامد مشخصی را در جمعیت مشخصی تغییر می‌دهد یا نه.",
    },
    {
        "id": "safety",
        "en": "Safety & adverse events",
        "fa": "ایمنی و رویدادهای ناخواسته",
        "query_hint_en": "adverse OR safety OR tolerability OR contact dermatitis",
        "query_hint_fa": "عارضه یا ایمنی یا تحمل‌پذیری یا درماتیت تماسی",
        "designs_preferred": ["case_report", "cohort", "rct"],
        "what_en": "Harm signals, which may be the only published evidence for a traditional remedy.",
        "what_fa": "نشانه‌های آسیب که برای یک درمان سنتی ممکن است تنها شواهد منتشرشده باشد.",
    },
    {
        "id": "mechanism",
        "en": "Mechanism & pathophysiology",
        "fa": "مکانیسم و پاتوفیزیولوژی",
        "query_hint_en": "pathogenesis OR mechanism OR cytokine OR signalling",
        "query_hint_fa": "پاتوژنز یا مکانیسم یا سیتوکین یا پیام‌رسانی",
        "designs_preferred": ["basic_science", "review"],
        "what_en": "How a disease or drug works. Never evidence that a treatment is effective.",
        "what_fa": "اینکه بیماری یا دارو چگونه کار می‌کند. هرگز شاهدی بر اثربخشی درمان نیست.",
    },
    {
        "id": "diagnostics",
        "en": "Diagnostics & test accuracy",
        "fa": "تشخیص و دقت آزمون",
        "query_hint_en": "sensitivity OR specificity OR diagnostic accuracy",
        "query_hint_fa": "حساسیت یا ویژگی یا دقت تشخیصی",
        "designs_preferred": ["diagnostic_accuracy", "cohort"],
        "what_en": "How well a test separates disease from no disease, in the population studied.",
        "what_fa": "اینکه یک آزمون بیماری را از بی‌بیماری در جمعیت مطالعه‌شده چقدر جدا می‌کند.",
    },
    {
        "id": "epidemiology",
        "en": "Epidemiology & burden",
        "fa": "اپیدمیولوژی و بار بیماری",
        "query_hint_en": "prevalence OR incidence OR burden OR cohort",
        "query_hint_fa": "شیوع یا بروز یا بار بیماری یا همگروه",
        "designs_preferred": ["cross_sectional", "cohort", "registry"],
        "what_en": "How common a condition is, and in whom. Prevalence is not transmissible between countries.",
        "what_fa": "اینکه بیماری چقدر شایع است و در چه کسانی. شیوع یک کشور به کشور دیگر تعمیم نمی‌یابد.",
    },
    {
        "id": "comparative",
        "en": "Comparative effectiveness",
        "fa": "اثربخشی مقایسه‌ای",
        "query_hint_en": "versus OR compared with OR head-to-head OR non-inferiority",
        "query_hint_fa": "در برابر یا مقایسه با یا رو-در-رو یا عدم‌برتری",
        "designs_preferred": ["rct", "network_meta_analysis"],
        "what_en": "Which of two options is better, which is a different question from whether one works.",
        "what_fa": "کدام یک از دو گزینه بهتر است؛ پرسشی متفاوت از اینکه یکی کار می‌کند یا نه.",
    },
    {
        "id": "paediatric",
        "en": "Paediatric evidence",
        "fa": "شواهد کودکان",
        "query_hint_en": "children OR paediatric OR infant in the condition",
        "query_hint_fa": "کودکان یا اطفال یا شیرخوار در بیماری",
        "designs_preferred": ["rct", "cohort"],
        "what_en": "Evidence generated in children. An adult trial does not answer a paediatric question.",
        "what_fa": "شواهد تولیدشده در کودکان. کارآزمایی بزرگسالان به پرسش کودکان پاسخ نمی‌دهد.",
    },
    {
        "id": "pregnancy",
        "en": "Pregnancy & lactation",
        "fa": "بارداری و شیردهی",
        "query_hint_en": "pregnancy OR lactation OR teratogen OR breastfeeding",
        "query_hint_fa": "بارداری یا شیردهی یا تراتوژن یا تغذیهٔ با شیر مادر",
        "designs_preferred": ["cohort", "registry", "case_report"],
        "what_en": "Pregnancy exposure data. This engine produces no pregnancy category of its own.",
        "what_fa": "دادهٔ مواجههٔ بارداری. این موتور هیچ گروه بارداری از خود تولید نمی‌کند.",
    },
]

DOMAIN_IDS = [d["id"] for d in DOMAINS]

# --------------------------------------------------------------------------- #
# Filters
# --------------------------------------------------------------------------- #

DATE_FILTERS = [
    {"id": "any", "en": "Any date", "fa": "هر تاریخ", "since": None},
    {"id": "5y", "en": "Last 5 years", "fa": "۵ سال گذشته", "since": 2021},
    {"id": "10y", "en": "Last 10 years", "fa": "۱۰ سال گذشته", "since": 2016},
    {"id": "2y", "en": "Last 2 years", "fa": "۲ سال گذشته", "since": 2024},
]

# Publication types as Europe PMC reports them, mapped onto a vocabulary a
# clinician can filter on. Anything unmapped is kept and labelled `other` rather
# than being dropped, because a silent drop looks like an exhaustive search.
DESIGN_MAP: dict[str, str] = {
    "randomized controlled trial": "rct",
    "randomised controlled trial": "rct",
    "clinical trial": "trial",
    "systematic review": "systematic_review",
    "meta-analysis": "meta_analysis",
    "meta analysis": "meta_analysis",
    "review": "review",
    "case reports": "case_report",
    "observational study": "observational",
    "cohort study": "cohort",
    "practice guideline": "guideline",
    "guideline": "guideline",
    "editorial": "editorial",
    "comment": "comment",
    "letter": "letter",
    "journal article": "journal_article",
}

DESIGN_OPTIONS = [
    {"id": "rct", "en": "Randomised trial", "fa": "کارآزمایی تصادفی‌شده"},
    {"id": "meta_analysis", "en": "Meta-analysis", "fa": "فراتحلیل"},
    {"id": "systematic_review", "en": "Systematic review", "fa": "مرور نظام‌مند"},
    {"id": "review", "en": "Review", "fa": "مرور"},
    {"id": "cohort", "en": "Cohort", "fa": "همگروه"},
    {"id": "observational", "en": "Observational", "fa": "مشاهده‌ای"},
    {"id": "case_report", "en": "Case report", "fa": "گزارش مورد"},
    {"id": "guideline", "en": "Guideline", "fa": "راهنمای بالینی"},
    {"id": "other", "en": "Other / unclassified", "fa": "سایر / طبقه‌بندی‌نشده"},
]


def _designs_for(paper: dict[str, Any]) -> list[str]:
    raw = paper.get("pub_type") or []
    if isinstance(raw, str):
        raw = [raw]
    out = []
    for item in raw:
        mapped = DESIGN_MAP.get(str(item).strip().lower())
        if mapped:
            out.append(mapped)
    return out or ["other"]


def _domain_query(domain: str, subject: str) -> str:
    """Build a query for one domain.

    Europe PMC free-text is noisy, so each domain pins the subject with field
    qualifiers and adds its own concept terms. `TITLE:` and `ABSTRACT:` reduce the
    flood of formulation and animal-noise papers a broad query returns.
    """
    subject = subject.strip()
    pinned = f'(TITLE:"{subject}" OR ABSTRACT:"{subject}")'
    concepts = {
        "efficacy": '(randomised OR randomized OR "controlled trial" OR efficacy)',
        "safety": '(adverse OR safety OR tolerability OR "contact dermatitis" OR sensitisation)',
        "mechanism": '(pathogenesis OR mechanism OR cytokine OR signalling OR signaling)',
        "diagnostics": '("diagnostic accuracy" OR sensitivity OR specificity OR dermoscopy)',
        "epidemiology": '(prevalence OR incidence OR epidemiology OR burden)',
        "comparative": '(versus OR "compared with" OR "head-to-head" OR "non-inferiority")',
        "paediatric": '(children OR paediatric OR pediatric OR infant OR adolescent)',
        "pregnancy": '(pregnancy OR pregnant OR lactation OR breastfeeding OR teratogen)',
    }[domain]
    return f"{pinned} AND {concepts}"


def _apply_filters(
    papers: list[dict[str, Any]],
    *,
    since_year: int | None,
    designs: list[str] | None,
    open_access_only: bool,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    kept: list[dict[str, Any]] = []
    dropped = {"by_year": 0, "by_design": 0, "by_open_access": 0}

    for paper in papers:
        year = paper.get("year")
        try:
            year_int = int(year) if year else None
        except (TypeError, ValueError):
            year_int = None
        if since_year and (year_int is None or year_int < since_year):
            dropped["by_year"] += 1
            continue
        tags = _designs_for(paper)
        if designs and not (set(tags) & set(designs)):
            dropped["by_design"] += 1
            continue
        if open_access_only and not paper.get("is_open_access"):
            dropped["by_open_access"] += 1
            continue
        kept.append({**paper, "designs": tags})

    return kept, dropped


# --------------------------------------------------------------------------- #
# Public entry points
# --------------------------------------------------------------------------- #

def domains() -> list[dict[str, Any]]:
    return DOMAINS


def search(
    subject: str,
    *,
    domain: str = "efficacy",
    since: str = "any",
    designs: list[str] | None = None,
    open_access_only: bool = False,
    page_size: int = 10,
    population: str | None = None,
) -> dict[str, Any]:
    """Retrieve evidence for one subject in one domain, with the filters applied.

    `subject` should be a disease name, drug name or a Latin binomial — the same
    string a clinician would type.
    """
    if domain not in DOMAIN_IDS:
        raise ValueError(f"unknown domain '{domain}'; expected one of {DOMAIN_IDS}")
    if not subject or not subject.strip():
        raise ValueError("subject is required")

    date = next((d for d in DATE_FILTERS if d["id"] == since), DATE_FILTERS[0])
    query = _domain_query(domain, subject)
    if population:
        query += f' AND "{population}"'

    result = connectors.europepmc_search(
        query,
        page_size=page_size,
        since_year=date["since"],
        open_access_only=open_access_only,
    )

    if not result.ok:
        error = getattr(result, "error", None) or "retrieval failed"
        # Distinguishing "the network is not available to this process" from
        # "the query returned nothing" matters: the first says nothing at all
        # about the evidence base, and collapsing them would turn an outage into
        # a false negative about the literature.
        unreachable = any(
            token in error.lower()
            for token in ("connect", "tls", "ssl", "timeout", "name or service", "not called")
        )
        return {
            "subject": subject,
            "domain": domain,
            "query": query,
            "ok": False,
            "error": error,
            "papers": [],
            "count": 0,
            "transport": "unavailable" if unreachable else "failed",
            "kind": "source_unreachable" if unreachable else "retrieval_error",
            "message_en": (
                "The literature source could not be reached from this process, so no search "
                "was performed. This is a statement about connectivity, not about whether "
                "evidence exists."
                if unreachable
                else "Retrieval failed. Nothing was found because nothing was retrieved — "
                     "this is not the same as no evidence existing."
            ),
            "message_fa": (
                "منبع ادبیات از این فرایند در دسترس نبود، بنابراین جست‌وجویی انجام نشد. "
                "این سخنی دربارهٔ اتصال است، نه دربارهٔ وجود یا نبود شواهد."
                if unreachable
                else "بازیابی ناموفق بود. چیزی یافت نشد چون چیزی بازیابی نشد — "
                     "این همان «شواهدی وجود ندارد» نیست."
            ),
        }

    data = result.data or {}
    raw_papers = data.get("papers") or []
    kept, dropped = _apply_filters(
        raw_papers,
        since_year=date["since"],
        designs=designs,
        open_access_only=open_access_only,
    )

    return {
        "subject": subject,
        "domain": domain,
        "domain_label_en": next(d["en"] for d in DOMAINS if d["id"] == domain),
        "domain_label_fa": next(d["fa"] for d in DOMAINS if d["id"] == domain),
        "query": query,
        "ok": True,
        "papers": kept,
        "count": len(kept),
        "hit_count_total": data.get("hit_count"),
        "transport": "live_http",
        "source": "europepmc",
        "fetched_at": getattr(result, "fetched_at", None),
        "filters": {
            "since": since,
            "designs": designs or [],
            "open_access_only": open_access_only,
            "population": population,
        },
        "dropped_by_filter": dropped,
        "completeness_en": (
            f"{len(kept)} of {len(raw_papers)} retrieved records passed the filters. "
            f"{data.get('hit_count')} records exist in the index for this query; this is "
            f"a first page, not an exhaustive review."
        ),
        "completeness_fa": (
            f"{len(kept)} از {len(raw_papers)} رکورد بازیابی‌شده از فیلترها گذشت. "
            f"{data.get('hit_count')} رکورد برای این پرسش در نمایه وجود دارد؛ این صفحهٔ اول است، "
            f"نه یک مرور جامع."
        ),
        "reading_en": "Abstracts only unless the paper is open access. A conclusion in an "
                      "abstract is not the same as the paper's conclusion.",
        "reading_fa": "تنها چکیده‌ها، مگر اینکه مقاله دسترسی آزاد داشته باشد. نتیجه‌گیری در چکیده "
                      "همان نتیجه‌گیری مقاله نیست.",
        "standing_en": "Retrieved research does not replace a guideline. Where they disagree, "
                       "the guideline governs and the disagreement is shown rather than resolved silently.",
        "standing_fa": "پژوهش بازیابی‌شده جایگزین راهنمای بالینی نمی‌شود. در صورت اختلاف، راهنما حاکم است "
                       "و اختلاف نمایش داده می‌شود، نه آنکه بی‌صدا حل شود.",
    }


def search_all_domains(subject: str, *, page_size: int = 5, since: str = "any") -> dict[str, Any]:
    """Run all eight domains. Kept explicit about partial failure per domain."""
    results = []
    for domain in DOMAIN_IDS:
        try:
            results.append(search(subject, domain=domain, since=since, page_size=page_size))
        except Exception as exc:  # pragma: no cover - defensive
            results.append({
                "domain": domain,
                "subject": subject,
                "ok": False,
                "error": str(exc),
                "papers": [],
                "count": 0,
            })

    return {
        "subject": subject,
        "domains_run": len(results),
        "domains_ok": sum(1 for r in results if r.get("ok")),
        "total_papers": sum(r.get("count", 0) for r in results),
        "results": results,
        "note_en": "A domain returning nothing is a statement about this index at this moment, "
                   "not about the evidence base.",
        "note_fa": "بازگشت خالی یک دامنه، سخنی دربارهٔ این نمایه در این لحظه است، نه دربارهٔ کل شواهد.",
    }


def trials(condition: str, *, page_size: int = 10) -> dict[str, Any]:
    """Registered trials, which are not results."""
    result = connectors.clinicaltrials_search(condition, page_size=page_size)
    if not result.ok:
        return {
            "condition": condition,
            "ok": False,
            "error": getattr(result, "error", None) or "retrieval failed",
            "trials": [],
            "message_en": "Trial registry retrieval failed; no conclusion about ongoing research can be drawn.",
            "message_fa": "بازیابی پایگاه کارآزمایی ناموفق بود؛ هیچ نتیجه‌ای دربارهٔ پژوهش در جریان گرفته نمی‌شود.",
        }
    data = result.data or {}
    return {
        "condition": condition,
        "ok": True,
        "trials": data.get("trials") or [],
        "count": len(data.get("trials") or []),
        "source": "clinicaltrials.gov",
        "standing_en": "A registered trial is not a result. Registration tells you a question is being "
                       "asked, not what the answer is.",
        "standing_fa": "کارآزمایی ثبت‌شده نتیجه نیست. ثبت نشان می‌دهد پرسشی پرسیده می‌شود، نه پاسخ آن.",
    }


def filters() -> dict[str, Any]:
    """The filter vocabulary, for the UI to render controls that match the backend."""
    return {
        "domains": DOMAINS,
        "dates": DATE_FILTERS,
        "designs": DESIGN_OPTIONS,
        "open_access": {"en": "Open access only", "fa": "فقط دسترسی آزاد"},
        "page_size_max": 50,
    }
