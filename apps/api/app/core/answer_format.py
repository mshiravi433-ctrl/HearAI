"""The knowledge assistant's structured answer format.

The brief requires an eight-part response. Eight headings are easy to produce
and easy to pad: a heading with "Not applicable" under it is worse than no
heading, because it teaches the reader that the sections are filler.

So each part here has a rule about when it is populated, and — more importantly
— a rule about what it says when it cannot be. Three of the eight parts are
designed to carry *absence*:

    Evidence & sources      cites only what was actually retrieved
    Uncertainty             states what is unknown and why
    Limitations             states what the answer cannot support

The format is assembled from the existing brain answer rather than replacing it.
`answer()` already retrieves, cites, flags safety and declines to call an LLM
when none is configured; duplicating that would create two sources of truth for
the same question. This module takes that dict and imposes the eight-part shape
on it, adding only what the brain does not already produce: an explicit
definition section and an explicit uncertainty section with named causes.

A part is marked `status: "not_available"` with a reason rather than being
omitted or filled with a generic sentence. An answer that quietly drops its
uncertainty section is making a claim by omission.
"""

from __future__ import annotations

from typing import Any

#: The eight parts, in the order a reader needs them.
PARTS: list[dict[str, Any]] = [
    {
        "key": "answer",
        "label": {"en": "Answer", "fa": "پاسخ"},
        "purpose_en": "The direct response to the question, in one or two sentences.",
        "purpose_fa": "پاسخ مستقیم به پرسش، در یک یا دو جمله.",
    },
    {
        "key": "definition",
        "label": {"en": "Definition", "fa": "تعریف"},
        "purpose_en": "What the central term means precisely, from the knowledge base.",
        "purpose_fa": "معنای دقیق اصطلاح محوری، از پایگاه دانش.",
    },
    {
        "key": "mechanism",
        "label": {"en": "Mechanism", "fa": "مکانیسم"},
        "purpose_en": "How it works, when the question is about a process rather than a fact.",
        "purpose_fa": "چگونه کار می‌کند، زمانی که پرسش درباره یک فرایند باشد نه یک واقعیت.",
    },
    {
        "key": "clinical_relevance",
        "label": {"en": "Clinical relevance", "fa": "اهمیت بالینی"},
        "purpose_en": "Why it matters at the bedside, and in which population.",
        "purpose_fa": "چرا در بالین اهمیت دارد و در کدام جمعیت.",
    },
    {
        "key": "evidence",
        "label": {"en": "Evidence and sources", "fa": "شواهد و منابع"},
        "purpose_en": "The documents the answer is drawn from, numbered for citation.",
        "purpose_fa": "اسنادی که پاسخ از آن‌ها گرفته شده، شماره‌گذاری‌شده برای ارجاع.",
    },
    {
        "key": "uncertainty",
        "label": {"en": "Uncertainty", "fa": "عدم قطعیت"},
        "purpose_en": "What is unknown, contested, or not covered by the retrieved sources.",
        "purpose_fa": "آنچه ناشناخته، محل اختلاف، یا خارج از منابع بازیابی‌شده است.",
    },
    {
        "key": "safety",
        "label": {"en": "Safety", "fa": "ایمنی"},
        "purpose_en": "Whether this question suggests an emergency, and what the answer must not be used for.",
        "purpose_fa": "آیا این پرسش نشانه اورژانس است، و پاسخ نباید برای چه کاری استفاده شود.",
    },
    {
        "key": "next_steps",
        "label": {"en": "Next steps", "fa": "گام‌های بعدی"},
        "purpose_en": "Where to go next in the platform, and what a clinician would check.",
        "purpose_fa": "گام بعدی در پلتفرم، و آنچه یک پزشک بررسی می‌کند.",
    },
]

#: Phrases that mark a question as mechanistic rather than definitional.
MECHANISM_MARKERS = (
    "how does",
    "how do",
    "mechanism",
    "why does",
    "pathophysiolog",
    "what causes",
    "how is it caused",
    "چگونه",
    "مکانیسم",
    "چرا",
    "علت",
)


def _part(
    key: str,
    status: str,
    content_en: str,
    content_fa: str,
    reason_en: str = "",
    reason_fa: str = "",
) -> dict[str, Any]:
    meta = next(part for part in PARTS if part["key"] == key)
    return {
        "key": key,
        "label": meta["label"],
        "purpose": {"en": meta["purpose_en"], "fa": meta["purpose_fa"]},
        "status": status,  # filled | partial | not_available | not_applicable
        "content_en": content_en,
        "content_fa": content_fa,
        "reason_en": reason_en,
        "reason_fa": reason_fa,
    }


def _question_asks_mechanism(question: str) -> bool:
    lowered = question.lower()
    return any(marker in lowered for marker in MECHANISM_MARKERS)


def _definition_from_citations(citations: list[dict[str, Any]]) -> tuple[str, str] | None:
    """The best available definitional sentence among the retrieved sources.

    Only a citation of kind 'disease' or 'drug' can supply a definition; a
    guideline excerpt cannot, and pretending otherwise would put a recommended
    treatment under a heading that says "definition".
    """
    for citation in citations:
        kind = citation.get("kind", "")
        excerpt = (citation.get("excerpt") or "").strip()
        if kind in {"disease", "drug", "procedure"} and excerpt:
            return excerpt, citation.get("title", "")
    return None


def build_sections(brain: dict[str, Any], question: str, lang: str) -> dict[str, Any]:
    """Turn a brain answer into the eight-part structure.

    `brain` is the dict the existing `/brain/ask` endpoint returns. Nothing here
    invents content: every filled part is either the brain's own text, a
    citation it retrieved, or a statement that the information is not available.
    """
    citations = brain.get("citations") or []
    safety = brain.get("safety") or {}
    answer_text = brain.get("answer_markdown") or ""
    sections: list[dict[str, Any]] = []

    # 1 — answer
    if answer_text.strip():
        sections.append(_part("answer", "filled", answer_text, answer_text))
    else:
        sections.append(
            _part(
                "answer",
                "not_available",
                "",
                "",
                "No answer was produced. This usually means the question did not match "
                "anything in the knowledge base — which is not the same as the answer being "
                "that nothing is known.",
                "پاسخی تولید نشد. این معمولاً یعنی پرسش به چیزی در پایگاه دانش تطبیق نیافت — که با "
                "«هیچ چیز دانسته نیست» یکی نیست.",
            )
        )

    # 2 — definition
    definition = _definition_from_citations(citations)
    if definition:
        text, title = definition
        sections.append(
            _part(
                "definition",
                "partial",
                f"{text}\n\n— from: {title}",
                f"{text}\n\n— از: {title}",
                "This is the retrieved source's own summary, quoted rather than paraphrased.",
                "این خلاصه خود منبع بازیابی‌شده است، نقل شده و بازنویسی نشده.",
            )
        )
    else:
        sections.append(
            _part(
                "definition",
                "not_available",
                "",
                "",
                "No definitional source was retrieved for this question. A definition would "
                "have to come from the knowledge base, and nothing matching was found.",
                "هیچ منبع تعریفی برای این پرسش بازیابی نشد. تعریف باید از پایگاه دانش بیاید و "
                "چیزی منطبق یافت نشد.",
            )
        )

    # 3 — mechanism
    if not _question_asks_mechanism(question):
        sections.append(
            _part(
                "mechanism",
                "not_applicable",
                "",
                "",
                "The question does not ask how something works, so a mechanism section would "
                "be padding.",
                "پرسش نمی‌پرسد چیزی چگونه کار می‌کند، بنابراین بخش مکانیسم پرکننده است.",
            )
        )
    elif brain.get("sources_used", 0):
        sections.append(
            _part(
                "mechanism",
                "partial",
                "Mechanistic detail is available through the knowledge graph, where each "
                "step carries its own evidence tier. Follow a path below.",
                "جزئیات مکانیسم از طریق گراف دانش در دسترس است و هر گام رتبه شواهد خود را دارد. "
                "مسیر را در پایین دنبال کنید.",
                "This section does not restate a mechanism it has not traced. Use the graph "
                "for the trace.",
                "این بخش مکانیسمی را که ردیابی نکرده بازگو نمی‌کند. برای ردیابی از گراف استفاده کنید.",
            )
        )
    else:
        sections.append(
            _part(
                "mechanism",
                "not_available",
                "",
                "",
                "The question asks about a mechanism but no source was retrieved that "
                "describes it.",
                "پرسش درباره مکانیسم است اما هیچ منبعی که آن را توصیف کند بازیابی نشد.",
            )
        )

    # 4 — clinical relevance
    if citations:
        top = citations[0]
        sections.append(
            _part(
                "clinical_relevance",
                "partial",
                f"Closest matching reference: {top.get('title', '')} (relevance "
                f"{top.get('relevance', 0):.2f}). Whether it bears on a specific patient "
                "depends on details this question did not provide.",
                f"نزدیک‌ترین مرجع منطبق: {top.get('title', '')} (ارتباط "
                f"{top.get('relevance', 0):.2f}). اینکه بر یک بیمار خاص اثر دارد به جزئیاتی "
                "بستگی دارد که این پرسش ارائه نکرد.",
                "Relevance is a retrieval score, not an assessment of clinical importance.",
                "ارتباط یک امتیاز بازیابی است، نه ارزیابی اهمیت بالینی.",
            )
        )
    else:
        sections.append(
            _part(
                "clinical_relevance",
                "not_available",
                "",
                "",
                "Nothing was retrieved, so no clinical relevance can be attributed.",
                "چیزی بازیابی نشد، بنابراین هیچ اهمیت بالینی قابل انتساب نیست.",
            )
        )

    # 5 — evidence
    if citations:
        evidence_lines = [
            f"[{c.get('n', i)}] {c.get('title', '')} — {c.get('kind', '')} "
            f"(relevance {c.get('relevance', 0):.2f})"
            for i, c in enumerate(citations, 1)
        ]
        sections.append(
            _part(
                "evidence",
                "filled",
                "\n".join(evidence_lines),
                "\n".join(evidence_lines),
                "These are the retrieved documents, numbered as cited. No document is listed "
                "that was not actually retrieved.",
                "این‌ها اسناد بازیابی‌شده‌اند، شماره‌گذاری‌شده همان‌گونه که ارجاع شده. هیچ سندی که "
                "واقعاً بازیابی نشده فهرست نمی‌شود.",
            )
        )
    else:
        sections.append(
            _part(
                "evidence",
                "not_available",
                "",
                "",
                "No sources were retrieved. An answer without sources is not given here, so "
                "there is nothing to cite.",
                "هیچ منبعی بازیابی نشد. پاسخی بدون منبع اینجا داده نمی‌شود، پس چیزی برای ارجاع نیست.",
            )
        )

    # 6 — uncertainty
    missing = brain.get("missing_information") or []
    confidence_type = brain.get("confidence_type", "")
    uncertainty_bits_en: list[str] = []
    uncertainty_bits_fa: list[str] = []
    if missing:
        uncertainty_bits_en.extend(str(item) for item in missing)
        uncertainty_bits_fa.extend(str(item) for item in missing)
    if confidence_type:
        uncertainty_bits_en.append(
            f"Confidence is reported as '{confidence_type}'. "
            + (
                "It is a self-reported model figure, not a calibrated probability."
                if confidence_type == "model-self-reported"
                else "It reflects how much was retrieved, not how true the answer is."
            )
        )
        uncertainty_bits_fa.append(f"سطح اطمینان به‌صورت «{confidence_type}» گزارش شده است.")
    uncertainty_bits_en.append(
        "Not covered by this answer: the patient's own values, comorbidities, and "
        "contraindications, none of which were supplied."
    )
    uncertainty_bits_fa.append(
        "پوشش داده‌نشده در این پاسخ: مقادیر خود بیمار، بیماری‌های همراه و منع مصرف‌ها که هیچ‌کدام ارائه نشده‌اند."
    )
    sections.append(
        _part(
            "uncertainty",
            "filled",
            "\n".join(f"• {item}" for item in uncertainty_bits_en),
            "\n".join(f"• {item}" for item in uncertainty_bits_fa),
        )
    )

    # 7 — safety
    if safety.get("emergency"):
        sections.append(
            _part(
                "safety",
                "filled",
                "EMERGENCY: this question matched emergency signals. "
                + str(safety.get("advice_en", "")),
                "اورژانس: این پرسش نشانه‌های اورژانسی داشت. " + str(safety.get("advice_fa", "")),
            )
        )
    else:
        sections.append(
            _part(
                "safety",
                "filled",
                "No emergency signal detected in the question. This answer is reference "
                "material: it is not a diagnosis, not a prescription, and does not replace "
                "assessment by a clinician.",
                "هیچ نشانه اورژانسی در پرسش یافت نشد. این پاسخ محتوای مرجع است: تشخیص نیست، "
                "نسخه نیست و جایگزین ارزیابی پزشک نمی‌شود.",
                str(safety.get("limitations_en", "")),
                str(safety.get("limitations_fa", "")),
            )
        )

    # 8 — next steps
    steps_en = [
        "Open the knowledge graph to see the causal path with per-step evidence.",
        "Run the structured reasoning pipeline if this is a diagnostic question about a patient.",
        "Check the evidence registry for the underlying guideline and its verification date.",
    ]
    steps_fa = [
        "گراف دانش را باز کنید تا مسیر علّی با شواهد هر گام را ببینید.",
        "اگر پرسش تشخیصی درباره یک بیمار است، خط لوله استدلال ساختاریافته را اجرا کنید.",
        "ثبت شواهد را برای راهنمای زیربنایی و تاریخ راستی‌آزمایی آن بررسی کنید.",
    ]
    if safety.get("emergency"):
        steps_en.insert(0, "Seek emergency care now. Do not wait for further information.")
        steps_fa.insert(0, "همین حالا به اورژانس مراجعه کنید. منتظر اطلاعات بیشتر نمانید.")
    sections.append(
        _part("next_steps", "filled", "\n".join(f"{i}. {s}" for i, s in enumerate(steps_en, 1)),
              "\n".join(f"{i}. {s}" for i, s in enumerate(steps_fa, 1)))
    )

    filled = sum(1 for section in sections if section["status"] == "filled")
    partial = sum(1 for section in sections if section["status"] == "partial")
    unavailable = [s["key"] for s in sections if s["status"] == "not_available"]

    return {
        "format_version": "8-part-v1",
        "parts": PARTS,
        "sections": sections,
        "summary": {
            "filled": filled,
            "partial": partial,
            "not_available": unavailable,
            "note_en": (
                f"{filled} of 8 parts are filled, {partial} partial"
                + (
                    f", and {len(unavailable)} are explicitly unavailable ({', '.join(unavailable)})."
                    if unavailable
                    else ", and none are unavailable."
                )
                + " A part that is unavailable says so rather than being omitted."
            ),
            "note_fa": (
                f"{filled} از ۸ بخش پر شده، {partial} ناقص"
                + (f" و {len(unavailable)} صریحاً در دسترس نیست." if unavailable else " و هیچ‌کدام در دسترس نیست.")
            ),
        },
        "language": lang,
        "question": question,
    }
