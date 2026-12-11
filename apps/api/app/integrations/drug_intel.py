"""Dermatology drug intelligence.

Assembles one view of a drug from three sources that are deliberately kept
separable, because they can disagree and the disagreement is clinically useful:

* **The curated knowledge base** (`drugs.json`) — hand-checked, bilingual, and the
  only source that may carry a Persian dose. Never overwritten by anything below.
* **The regulator label** (openFDA) — verbatim approved text, US jurisdiction,
  with its own revision date.
* **The naming system** (RxNorm) — strengths and dose forms that exist, not that
  are appropriate.

When the label and the knowledge base disagree, both are returned and the
conflict is flagged. Nothing is silently merged: a merged dose is a new dose, and
nobody signed it.

The population dosing matrix is built *only* from what the label states, and each
cell records whether the label actually addressed that population. A blank cell
that means "the label is silent" is rendered as such, not as "safe".
"""

from __future__ import annotations

import re
from typing import Any

from app.core.knowledge import get_kb
from app.integrations.connectors import (
    _LABEL_SECTIONS,
    SourceResult,
    openfda_label,
    rxnorm_strengths,
)

#: Populations the specification asks for.
#:
#: `label_keys` lists every section that could answer the population, because a
#: single population is often split across sections. Pregnancy is the important
#: case: since the PLLR rewrite, modern SPL labels carry pregnancy inside
#: `use_in_specific_populations` rather than a standalone `pregnancy` field, and
#: several still ship both. Looking in only one place would report "not
#: addressed" for a label that plainly addresses it.
#:
#: `requires_mention` means the section existing is not enough — the population
#: itself must be named. Without this, every paediatric row would be marked
#: "addressed" merely because the label has a paediatric section, and a neonate
#: would be reported as covered by a label that begins at 6 months.
_POPULATIONS: list[dict[str, Any]] = [
    # Paediatric rows consult the dosage section first: that is where weight and
    # age bands are actually stated, and `pediatric_use` usually only summarises.
    {"id": "neonate", "en": "Neonate", "fa": "نوزاد", "label_keys": ["dosage_and_administration", "pediatric_use"], "requires_mention": True},
    {"id": "under_1", "en": "Under 1 year", "fa": "زیر ۱ سال", "label_keys": ["dosage_and_administration", "pediatric_use"], "requires_mention": True},
    {"id": "1_2", "en": "1–2 years", "fa": "۱ تا ۲ سال", "label_keys": ["dosage_and_administration", "pediatric_use"], "requires_mention": True},
    {"id": "2_5", "en": "2–5 years", "fa": "۲ تا ۵ سال", "label_keys": ["dosage_and_administration", "pediatric_use"], "requires_mention": True},
    {"id": "5_10", "en": "5–10 years", "fa": "۵ تا ۱۰ سال", "label_keys": ["dosage_and_administration", "pediatric_use"], "requires_mention": True},
    {"id": "10_14", "en": "10–14 years", "fa": "۱۰ تا ۱۴ سال", "label_keys": ["dosage_and_administration", "pediatric_use"], "requires_mention": True},
    {"id": "over_14", "en": "Above 14 years", "fa": "بالای ۱۴ سال", "label_keys": ["dosage_and_administration", "pediatric_use"], "requires_mention": True},
    {"id": "adult", "en": "Adult", "fa": "بزرگسال", "label_keys": ["dosage_and_administration"], "requires_mention": False},
    {"id": "elderly", "en": "Elderly", "fa": "سالمند", "label_keys": ["geriatric_use"], "requires_mention": True},
    {"id": "preg_t1", "en": "Pregnancy, trimester 1", "fa": "بارداری، سه‌ماههٔ اول", "label_keys": ["pregnancy", "use_in_specific_populations"], "requires_mention": True},
    {"id": "preg_t2", "en": "Pregnancy, trimester 2", "fa": "بارداری، سه‌ماههٔ دوم", "label_keys": ["pregnancy", "use_in_specific_populations"], "requires_mention": True},
    {"id": "preg_t3", "en": "Pregnancy, trimester 3", "fa": "بارداری، سه‌ماههٔ سوم", "label_keys": ["pregnancy", "use_in_specific_populations"], "requires_mention": True},
    {"id": "breastfeeding", "en": "Breastfeeding", "fa": "شیردهی", "label_keys": ["nursing_mothers", "use_in_specific_populations"], "requires_mention": True},
]

#: Age bands stated in a label, to attribute a paediatric dose to the right row.
_AGE_BAND_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("neonate", re.compile(r"\bneonat", re.I)),
    ("under_1", re.compile(r"\b(6|9)\s*months? to", re.I)),
    ("1_2", re.compile(r"\b(1|12 months) to (2|3) years?", re.I)),
    ("2_5", re.compile(r"\b2 (to|through) 5 years?", re.I)),
    ("5_10", re.compile(r"\b(5|6) (to|through) (10|11|17) years?", re.I)),
    ("10_14", re.compile(r"\b(10|11|12) (to|through) (14|17) years?", re.I)),
    ("over_14", re.compile(r"\b(14|15|16|17|18) years? and older", re.I)),
    ("elderly", re.compile(r"\b(65|70|75) years? (of age )?and (older|over)", re.I)),
]

#: Pregnancy-risk language the FDA label uses, mapped to a plain verdict. The
#: label no longer uses letter categories, so we do not invent one.
_PREG_VERDICTS: list[tuple[re.Pattern[str], str, str]] = [
    # Covers "no data", "no available data", "insufficient data" and the PLLR
    # phrasing "available data ... are insufficient", which is the same clinical
    # statement in different words.
    (re.compile(
        r"no (available |human )?data|insufficient (data|human)|"
        r"data (are|is) (insufficient|not available|limited)|"
        r"not known whether|not known if",
        re.I),
     "no data — absence of evidence, not evidence of safety",
     "داده‌ای نیست — نبودِ شواهد، نه شواهدِ ایمنی"),
    (re.compile(r"contraindicated|should not be used", re.I),
     "contraindicated per label", "بر پایهٔ برچسب ممنوع"),
    (re.compile(r"risk of fetal harm|evidence of fetal|may cause fetal", re.I),
     "label states fetal risk", "برچسب خطر جنینی را ذکر می‌کند"),
    (re.compile(r"no evidence of (fetal|developmental) (harm|toxicity)|well tolerated", re.I),
     "label reports no fetal harm observed", "برچسب آسیبی به جنین گزارش نکرده است"),
]


def _find_kb_drug(slug_or_name: str) -> dict[str, Any] | None:
    kb = get_kb()
    needle = slug_or_name.strip().lower()
    for drug in kb.drugs:
        if drug.get("slug") == needle:
            return drug
        if str(drug.get("generic_name", "")).lower() == needle:
            return drug
    return None


#: Words that, if present in a section, mean the section really is about that
#: population. A section titled "Paediatric Use" that says "6 months and older"
#: does NOT cover neonates, and this is how that distinction is made.
_MENTION: dict[str, re.Pattern[str]] = {
    "neonate": re.compile(r"neonat|newborn|birth to", re.I),
    "under_1": re.compile(r"\b(\d+\s*)?months?\b", re.I),
    "1_2": re.compile(r"\b1 (to|through) 2 years?|\b12 months to", re.I),
    "2_5": re.compile(r"\b2 (to|through) 5 years?|\b2 years and older", re.I),
    "5_10": re.compile(r"\b5 (to|through) 1[01] years?|\b5 years and older", re.I),
    "10_14": re.compile(r"\b1[0-2] (to|through) 1[47] years?", re.I),
    "over_14": re.compile(r"\b1[2-8] years and older|\b1[2-8] years? of age and", re.I),
    "elderly": re.compile(r"\b6[05] years and (older|over)|\bgeriatric", re.I),
    "preg_t1": re.compile(r"pregnan|trimester|fetal", re.I),
    "preg_t2": re.compile(r"pregnan|trimester|fetal", re.I),
    "preg_t3": re.compile(r"pregnan|trimester|fetal", re.I),
    "breastfeed": re.compile(r"breast|nursing|lactation|human milk", re.I),
}


def _as_label_shape(payload: dict[str, Any] | None) -> dict[str, Any] | None:
    """Accept either a full openFDA response or the flattened label dict.

    The dossier builds the flattened shape (`{"sections": ...}`), while tests and
    callers sometimes hold the raw response (`{"results": [...]}`). Silently
    treating one as the other would make every section look absent, which reads
    as "the label says nothing about this population" — the exact wrong answer.
    Normalising here removes the trap.
    """
    if payload is None:
        return None
    if "sections" in payload:
        return payload
    results = payload.get("results")
    if isinstance(results, list) and results:
        return _flatten_label(results[0])
    # A raw SPL hit: it carries label keys at the top level plus `openfda`.
    if "openfda" in payload or any(k in payload for k in _LABEL_SECTIONS):
        return _flatten_label(payload)
    return payload


def _flatten_label(hit: dict[str, Any]) -> dict[str, Any]:
    """Reduce one openFDA result to the sections the engine reads."""
    sections: dict[str, str] = {}
    for key in _LABEL_SECTIONS:
        value = hit.get(key)
        if isinstance(value, list) and value:
            sections[key] = str(value[0])
        elif isinstance(value, str) and value:
            sections[key] = value
    openfda = hit.get("openfda", {}) or {}
    return {
        "sections": sections,
        "brand_names": openfda.get("brand_name", []),
        "manufacturer": openfda.get("manufacturer_name", []),
        "route": openfda.get("route", []),
        "effective_time": hit.get("effective_time"),
        "spl_set_id": hit.get("set_id"),
    }


def _population_rows(label: dict[str, Any] | None, kb_drug: dict[str, Any] | None) -> list[dict[str, Any]]:
    """One row per population, stating what the label actually says.

    Three outcomes, and the difference between them is the point of the matrix:

    * `label_addressed` — the label names this population and states something.
    * `no_data` — the label names it but reports that no data exist.
    * `not_addressed` — the label is silent. This is **not** an assurance of
      safety, and a population the label never mentions gets this status even
      when a neighbouring section exists.
    """
    label = _as_label_shape(label)
    sections = (label or {}).get("sections", {})
    rows: list[dict[str, Any]] = []

    for pop in _POPULATIONS:
        # Gather every candidate section, in the order the population declares.
        candidate = ""
        used_key = None
        for key in pop["label_keys"]:
            text = sections.get(key, "") or ""
            if text:
                candidate, used_key = text, key
                break

        status = "not_addressed"
        detail_en = "The label does not address this population."
        detail_fa = "برچسب به این جمعیت نمی‌پردازد."

        if candidate:
            all_text = " ".join(
                (sections.get(k) or "") for k in pop["label_keys"]
            )
            if pop.get("requires_mention") and not _names_population(all_text, pop["id"]):
                # The section exists but never mentions this population.
                detail_en = (
                    f"The label's '{used_key}' section is present but does not name "
                    f"this population, so no statement can be made for it."
                )
                detail_fa = (
                    "بخش مربوط در برچسب وجود دارد اما این جمعیت را نام نمی‌برد، "
                    "بنابراین نمی‌توان دربارهٔ آن اظهارنظری کرد."
                )
            else:
                status = "label_addressed"
                detail_en = (
                    _extract_relevant(candidate, pop["id"])
                    or _extract_relevant(all_text, pop["id"])
                    or _first_sentence(candidate)
                )
                detail_fa = (
                    "برچسب به این جمعیت می‌پردازد؛ متن اصلی در ستون انگلیسی آمده و "
                    "بازگردانی نشده تا دوز تحریف نشود."
                )

                if pop["id"].startswith("preg"):
                    for pattern, verdict_en, verdict_fa in _PREG_VERDICTS:
                        if pattern.search(candidate):
                            detail_en = f"{verdict_en}. {detail_en}"
                            detail_fa = verdict_fa
                            if verdict_en.startswith("no data"):
                                status = "no_data"
                            break
                if pop["id"] == "breastfeeding" and re.search(r"no data|not known", candidate, re.I):
                    status = "no_data"

        rows.append(
            {
                "population": pop["id"],
                "label_en": pop["en"],
                "label_fa": pop["fa"],
                "status": status,
                "detail_en": detail_en,
                "detail_fa": detail_fa,
                "source_section": used_key,
                # Set only when the curated KB states a dose for this band; the
                # label remains authoritative for the rest.
                "kb_dose_fa": (kb_drug or {}).get("pediatric_dosage")
                if pop["id"] in {"under_1", "1_2", "2_5", "5_10", "10_14", "over_14"}
                else None,
                "specialist_supervision": pop["id"].startswith("preg")
                or pop["id"] in {"neonate", "under_1"},
            }
        )
    return rows


def _names_population(text: str, population: str) -> bool:
    """True when the text itself refers to this population."""
    pattern = _MENTION.get("breastfeed" if population == "breastfeeding" else population)
    if pattern is None:
        return True
    if not pattern.search(text):
        return False
    # A bare numeric range is weak evidence; require it to sit next to a unit.
    if population in {"neonate", "2_5", "5_10", "10_14", "over_14"}:
        return bool(re.search(pattern.pattern + r"[^.]{0,40}(year|month|kg|older)", text, re.I))
    return True


def _first_sentence(text: str, limit: int = 320) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    cut = re.split(r"(?<=[.;])\s", text, maxsplit=1)
    return (cut[0] if cut else text)[:limit]


def _extract_relevant(text: str, population: str) -> str:
    """Pull the passage that names this population, if one does.

    Labels pack several age bands into one run-on block with no sentence breaks,
    so splitting on sentences alone loses the band. Both are tried: the sentence
    first, then a window around the age token.
    """
    flat = re.sub(r"\s+", " ", text)

    for band, pattern in _AGE_BAND_PATTERNS:
        if band != population:
            continue
        for sentence in re.split(r"(?<=[.;])\s+", flat):
            if pattern.search(sentence):
                return sentence[:400]

    # Fallback: a window around the age mention, for labels that never
    # punctuate between bands (the common case in a dosage section).
    pattern = _MENTION.get(population)
    if pattern is None:
        return ""
    match = pattern.search(flat)
    if not match:
        return ""
    start = max(0, match.start() - 120)
    end = min(len(flat), match.end() + 220)
    return ("…" if start else "") + flat[start:end].strip() + ("…" if end < len(flat) else "")


def administration_guidance(kb_drug: dict[str, Any] | None, label: dict[str, Any] | None) -> dict[str, Any]:
    """Administration instructions, with an explicit refusal to invent a time.

    The specification asks not to invent a universal administration time when no
    evidence supports one, so where the label is silent this returns
    `time_of_day: "not specified in the label"` rather than a plausible "evening".
    """
    label = _as_label_shape(label)
    text = (label or {}).get("sections", {}).get("dosage_and_administration", "")
    flat = re.sub(r"\s+", " ", text).lower()

    time_of_day = "not specified in the label"
    if re.search(r"\b(morning|evening|bedtime|nightly|at night)\b", flat):
        match = re.search(r"[^.]*\b(morning|evening|bedtime|nightly|at night)\b[^.]*\.", flat)
        time_of_day = match.group(0).strip() if match else "stated in the label"

    food = "not specified in the label"
    if re.search(r"\b(with|without) (or |)(food|meals?)\b|\bfasted\b|\bempty stomach\b", flat):
        match = re.search(r"[^.]*\b(with|without) (or |)(food|meals?)\b[^.]*\.", flat)
        food = match.group(0).strip() if match else "stated in the label"

    route = (label or {}).get("route") or []
    topical = any(r.lower() in {"topical", "cutaneous"} for r in route) or "apply" in flat

    return {
        "time_of_day": time_of_day,
        "food_relationship": food,
        "route": route,
        "is_topical": topical,
        # Fingertip-unit guidance is only meaningful for a topical steroid; for
        # everything else it would be a non-sequitur, so it stays null.
        "fingertip_unit_applicable": topical and "corticosteroid" in str((kb_drug or {}).get("drug_class", "")).lower(),
        "kb_dosage_en": (kb_drug or {}).get("adult_dosage_en"),
        "kb_dosage_fa": (kb_drug or {}).get("adult_dosage_fa"),
        "monitoring": (kb_drug or {}).get("monitoring"),
        "label_verbatim_en": _first_sentence(text, 600) if text else None,
        "note_en": (
            "Times and food instructions are quoted from the label only. Where the "
            "label is silent the field says so rather than supplying a habit."
        ),
        "note_fa": (
            "زمان مصرف و دستور غذا فقط از برچسب نقل شده است. هر جا برچسب ساکت باشد، "
            "فیلد همین را می‌گوید، نه یک عادت رایج را."
        ),
    }


def conflicts(kb_drug: dict[str, Any] | None, label: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Facts where the curated KB and the regulator label disagree.

    Returned, never resolved. The clinician sees both and the jurisdiction of each.
    """
    found: list[dict[str, Any]] = []
    if not kb_drug or not label:
        return found

    kb_indications = [str(i).lower() for i in (kb_drug.get("indications") or [])]
    label_text = label.get("sections", {}).get("indications_and_usage", "").lower()

    # A KB indication that the label never mentions is worth surfacing: either the
    # KB is describing an off-label use, or the label is out of date.
    for indication in kb_indications:
        head = indication.split("(")[0].strip()
        if len(head) > 6 and head[:40] not in label_text:
            found.append(
                {
                    "field_en": "indication",
                    "kb_value_en": indication,
                    "label_value_en": "not stated in the US label",
                    "resolution": (
                        "shown as an off-label or jurisdiction-specific use; "
                        "not merged into the approved indication list"
                    ),
                    "resolution_fa": (
                        "به‌عنوان مصرف خارج از برچسب یا وابسته به حوزهٔ قضایی نمایش داده "
                        "می‌شود؛ در فهرست اندیکاسیون تأییدشده ادغام نمی‌شود"
                    ),
                }
            )
            if len(found) >= 5:
                break
    return found


def drug_dossier(slug_or_name: str, *, live: bool = True) -> dict[str, Any]:
    """Assemble the full intelligence view for one drug.

    `live=False` skips the network entirely and returns only what the repository
    already holds, marked as such. That is what the API serves when the source is
    unreachable, so a clinician never sees a half-populated page presented as full.
    """
    kb_drug = _find_kb_drug(slug_or_name)
    generic = (kb_drug or {}).get("generic_name") or slug_or_name

    label_result: SourceResult | None = None
    rx_result: SourceResult | None = None
    if live:
        label_result = openfda_label(generic)
        rx_result = rxnorm_strengths(generic, limit=25)

    label = label_result.data if (label_result and label_result.ok) else None
    rx = rx_result.data if (rx_result and rx_result.ok) else None

    return {
        "query": slug_or_name,
        "generic_name": generic,
        "found_in_kb": kb_drug is not None,
        # ---- curated KB, the only bilingual source -------------------------
        "kb": kb_drug,
        "brands_kb": (kb_drug or {}).get("brand_names", []),
        "class_en": (kb_drug or {}).get("drug_class"),
        "atc": (kb_drug or {}).get("class_code"),
        "mechanism_en": (kb_drug or {}).get("mechanism_en"),
        "mechanism_fa": (kb_drug or {}).get("mechanism_fa"),
        "contraindications_kb": (kb_drug or {}).get("contraindications", []),
        "adverse_effects_kb": (kb_drug or {}).get("adverse_effects", []),
        "renal_kb": (kb_drug or {}).get("renal_adjustment"),
        "hepatic_kb": (kb_drug or {}).get("hepatic_adjustment"),
        "pregnancy_kb": (kb_drug or {}).get("pregnancy"),
        "pregnancy_risk_kb": (kb_drug or {}).get("pregnancy_risk"),
        "high_alert_kb": (kb_drug or {}).get("high_alert", False),
        # ---- regulator label ----------------------------------------------
        "label": {
            "available": label is not None,
            "source": label_result.as_dict() if label_result else None,
            "brands": (label or {}).get("brand_names", []),
            "manufacturer": (label or {}).get("manufacturer", []),
            "route": (label or {}).get("route", []),
            "sections": (label or {}).get("sections", {}),
            "sections_meta": (label or {}).get("sections_meta", {}),
            "effective_time": (label or {}).get("effective_time"),
            "spl_set_id": (label or {}).get("spl_set_id"),
            "jurisdiction": "US",
        },
        # ---- naming system --------------------------------------------------
        "strengths": {
            "available": rx is not None,
            "source": rx_result.as_dict() if rx_result else None,
            "products": (rx or {}).get("products", []),
        },
        # ---- derived --------------------------------------------------------
        "population_dosing": _population_rows(label, kb_drug),
        "administration": administration_guidance(kb_drug, label),
        "conflicts": conflicts(kb_drug, label),
        "iran": _iran_block(slug_or_name, kb_drug),
        "integrity": {
            "label_is_us_only": True,
            "kb_precedence_for_persian": True,
            "note_en": (
                "Persian dosage text comes only from the curated knowledge base, "
                "which a clinician reviewed. Regulator text is shown in its original "
                "English and is never machine-translated, because a mistranslated "
                "dose is a wrong dose."
            ),
            "note_fa": (
                "متن فارسی دوز فقط از پایگاه دانش گردآوری‌شده می‌آید که پزشک آن را "
                "بازبینی کرده است. متن مرجع به انگلیسی اصلی نمایش داده می‌شود و هرگز "
                "ترجمهٔ ماشینی نمی‌شود، چون دوز بدترجمه، دوز غلط است."
            ),
        },
    }


def _iran_block(slug_or_name: str, kb_drug: dict[str, Any] | None) -> dict[str, Any]:
    """Iranian availability, or the honest statement that we do not know.

    This is the single most sensitive field in the dossier. Iranian trade names
    are a commercial fact that can only come from a registry, and the registries
    were unreachable. The block therefore reports what the repository genuinely
    holds — which is currently nothing — and says why.
    """
    brands = (kb_drug or {}).get("iran_brands") or []
    from app.integrations.connectors import is_live

    fda_live = is_live("iran_fda")
    return {
        "available": bool(brands),
        "brands": brands,
        "registry_reachable": fda_live,
        "status_en": (
            "Iranian trade names are held for this substance."
            if brands
            else (
                "No Iranian trade name is held for this substance. The Iranian "
                "regulator (fda.gov.ir / irc.fda.gov.ir) could not be reached when "
                "this build was made, so no name is shown rather than a guessed one."
            )
        ),
        "status_fa": (
            "نام تجاری ایرانی برای این ماده موجود است."
            if brands
            else (
                "هیچ نام تجاری ایرانی برای این ماده موجود نیست. مرجع نظارتی ایران "
                "(fda.gov.ir و irc.fda.gov.ir) هنگام ساخت در دسترس نبود، بنابراین به‌جای "
                "نام حدسی، هیچ نامی نمایش داده نمی‌شود."
            )
        ),
        "how_to_populate_en": (
            "Import a regulator list with app.scripts.import_iran_brands; an entry "
            "without a registration number or a named manufacturer is refused."
        ),
        "how_to_populate_fa": (
            "فهرست مرجع را با app.scripts.import_iran_brands درون‌ریزی کنید؛ مدخلی که "
            "شمارهٔ ثبت یا سازندهٔ نام‌دار نداشته باشد پذیرفته نمی‌شود."
        ),
    }
