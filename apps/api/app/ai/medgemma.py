"""MedGemma 2 as a first-class provider.

Why this is a separate module and not four more settings
--------------------------------------------------------
MedGemma is open-weights and speaks the OpenAI `/chat/completions` shape when it
is served by vLLM or a similar server, so it *could* have been configured through
`llm_base_url` alone. That would have been wrong in four ways that matter:

1. **`response_format: {"type": "json_object"}` is not universally supported.**
   The base provider sends it whenever a caller asks for JSON, which is how the
   brain gets structured answers. A vLLM deployment of MedGemma may reject that
   field, and the failure mode would be a silent fall-through to the
   deterministic engine every single time — the worst kind of bug, because the
   system keeps working while never using the model the operator configured.

2. **The sampling settings are not the OpenAI defaults.** Google's model card
   specifies temperature, top-p and top-k for MedGemma. Sending `temperature=0.2`
   and nothing else is not wrong enough to error, just wrong enough to produce
   worse output than the model is capable of.

3. **MedGemma is a base model that must be adapted.** The card is explicit that
   it is "not intended to be used without appropriate validation, adaptation, or
   making meaningful modification by developers", and that its outputs "are not
   intended to directly inform clinical diagnosis, patient management decisions,
   treatment recommendations [or] clinical calculations". That is a stronger
   prohibition than the generic provider's. Encoding it as a constant here — and
   asserting it in tests — is the only way it survives future edits.

4. **Its limitations are specific and must reach the user.** Grounding depends on
   the supplied references; the model may still produce unsupported content;
   training-data gaps bias it by population and language; it is not a knowledge
   base. Those are different caveats from "no provider is configured", and the
   status payload has to carry them rather than a single generic sentence.

What this module deliberately does NOT do
-----------------------------------------
It does not call anything itself. The request is built here and handed to
`provider.complete()`, so there remains exactly one transport, one retry policy,
one fallback chain, and one audit trail. A second HTTP client would be a second
place for keys and timeouts to diverge.

It also does not enable vision. MedGemma 2 is multimodal, but this deployment
would accept patient images to do it, and the API has no consent, retention or
de-identification story for that. `vision_enabled` stays False and the reason is
reported, because a model's capability is not a licence to use it.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from app.ai import provider
from app.core.config import settings

# --------------------------------------------------------------------- the model

#: The instruction-tuned checkpoints published by Google. Both are listed because
#: the choice is a deployment decision — 4B for a laptop or an edge box, 26B MoE
#: for an on-prem server — and a hard-coded default would hide that.
MODELS: dict[str, dict[str, Any]] = {
    "google/medgemma-2-E4B-it": {
        "label_en": "MedGemma 2 4B (E4B)",
        "label_fa": "مدجمّا ۲ چهار میلیاردی (E4B)",
        "params": "4.5B effective",
        "context": 128_000,
        "modalities_en": "text, images, volumes, video, audio",
        "modalities_fa": "متن، تصویر، حجم، ویدئو، صدا",
        "note_en": "Compact multimodal model for edge, mobile and local deployments.",
        "note_fa": "مدل چندوجهی فشرده برای استقرار لبه، موبایل و محلی.",
    },
    "google/medgemma-2-26B-A4B-it": {
        "label_en": "MedGemma 2 26B MoE (A4B)",
        "label_fa": "مدجمّا ۲ بیست‌وشش میلیاردی (A4B)",
        "params": "3.8B active of 25.2B",
        "context": 256_000,
        "modalities_en": "text, images, volumes, video",
        "modalities_fa": "متن، تصویر، حجم، ویدئو",
        "note_en": "Mixture-of-experts model for hospital on-premises and private cloud.",
        "note_fa": "مدل ترکیب خبرگان برای سرورهای درون‌بیمارستانی و ابر خصوصی.",
    },
}

#: The default. 4B because the small model is what a developer can actually run
#: on the machine they are reading this on — an unreachable default is a default
#: nobody tests against.
DEFAULT_MODEL = "google/medgemma-2-E4B-it"

#: Sampling, from the model card's Best Practices section. top_k is included
#: because MedGemma documents it; the OpenAI shape has no field for it, so it
#: travels in `extra_body` for servers that accept it and is simply ignored by
#: servers that do not.
SAMPLING: dict[str, Any] = {
    "temperature": 1.0,
    "top_p": 0.95,
    "top_k": 64,
}

MAX_NEW_TOKENS = 2048

#: The card's usage limits, in the card's own terms. These are not disclaimers
#: added by this project — they are the terms under which the model is released,
#: and paraphrasing them loosely would weaken them.
INTENDED_USE_EN = (
    "A starting point for development, not a finished clinical system. Google's "
    "model card states that MedGemma is not intended to be used without "
    "validation and adaptation, and that its outputs are not intended to directly "
    "inform diagnosis, patient management, treatment recommendations or clinical "
    "calculations. Any deployment must be validated for its own use case."
)
INTENDED_USE_FA = (
    "نقطهٔ شروع برای توسعه، نه یک سامانهٔ بالینی کامل. کارت مدل گوگل صریح می‌گوید "
    "مدجمّا بدون اعتبارسنجی و سازگارسازی نباید به کار رود و خروجی‌هایش برای "
    "تشخیص، تصمیم مدیریت بیمار، توصیهٔ درمان یا محاسبات بالینی ساخته نشده است. "
    "هر استقرار باید برای کاربرد خودش اعتبارسنجی شود."
)

LIMITS_EN = [
    "Grounded responses depend on the quality of the supplied references; the model may still assert content the sources do not support.",
    "It is not a knowledge base: it can generate incorrect or outdated medical statements, including ones that predate current guidelines.",
    "Training-data gaps bias it by population, care setting, language and imaging device. Its safety evaluations were primarily in English.",
    "Quantized or converted builds (GGUF, LiteRT, MLX) behave differently from the BF16 weights and need separate validation.",
    "This deployment does not send images: there is no consent, retention or de-identification path for patient images in this system.",
]
LIMITS_FA = [
    "پاسخ‌های مستند به کیفیت منابع داده‌شده وابسته‌اند؛ مدل ممکن است محتوایی بگوید که منابع پشتیبانی نمی‌کنند.",
    "این مدل پایگاه دانش نیست: می‌تواند گزاره‌های نادرست یا قدیمی تولید کند، از جمله گزاره‌هایی که با راهنماهای کنونی نمی‌خوانند.",
    "شکاف دادهٔ آموزشی آن را بر پایهٔ جمعیت، محیط درمان، زبان و دستگاه تصویربرداری سوگیر می‌کند. ارزیابی‌های ایمنی آن عمدتاً انگلیسی بوده است.",
    "نسخه‌های کوانتیزه یا تبدیل‌شده (GGUF، LiteRT، MLX) با وزن‌های BF16 متفاوت رفتار می‌کنند و اعتبارسنجی جداگانه می‌خواهند.",
    "این استقرار تصویری ارسال نمی‌کند: هیچ مسیر رضایت، نگهداشت یا بی‌نام‌سازی برای تصاویر بیمار در این سامانه وجود ندارد.",
]

CITATION_EN = (
    'Sellergren, A., et al. "An open vision-language model for diverse medical '
    'applications." Nature Medicine (2026). Model card: '
    "https://developers.google.com/health-ai-developer-foundations/medgemma/model-card"
)
CITATION_FA = (
    "Sellergren و همکاران، «یک مدل بینایی-زبانی باز برای کاربردهای گوناگون پزشکی»، "
    "Nature Medicine، ۲۰۲۶. کارت مدل در developers.google.com در دسترس است."
)


# ------------------------------------------------------------------- resolution


def selected_model() -> str:
    """Which checkpoint is configured, validated against the known list."""
    raw = (os.environ.get("CARDIOAI_MEDGEMMA_MODEL") or settings.llm_model or "").strip()
    if raw in MODELS:
        return raw
    # An operator may have pointed llm_model at a fine-tune or a local path. That
    # is legitimate, so it is passed through — but it is reported as unrecognised
    # rather than silently described with another model's specifications.
    return raw or DEFAULT_MODEL


def is_medgemma() -> bool:
    """True when the configured engine *names MedGemma as its model*.

    Note the deliberate narrowness. This asks only what the operator declared.
    It cannot and does not claim that the server on the other end is really
    serving those weights — an OpenAI-compatible URL is not evidence of anything.
    `verify()` is the only thing that turns configuration into evidence, and it
    reports what it observed separately.
    """
    if settings.llm_engine.lower() not in {"medgemma", "openai", "openai-compatible", "llm"}:
        return False
    model = selected_model().lower()
    return "medgemma" in model


def engine_setting() -> str:
    return settings.llm_engine.lower()


def model_info() -> dict[str, Any]:
    """Specifications for the configured checkpoint, or an honest 'unrecognised'."""
    model = selected_model()
    spec = MODELS.get(model)
    if spec is None and not is_medgemma():
        # No MedGemma deployment is configured. Reporting whichever generic model
        # the settings happen to hold would read as "a model is configured" — the
        # exact misreading this block exists to prevent.
        return {
            "id": "",
            "recognised": False,
            "note_en": (
                "No MedGemma deployment is configured here. Set CARDIOAI_LLM_ENGINE="
                "medgemma and CARDIOAI_LLM_MODEL to a published checkpoint, then "
                "restart. Until then, answers are assembled by the deterministic "
                "retrieval engine and labelled engine='deterministic'."
            ),
            "note_fa": (
                "هیچ استقرار مدجمّایی اینجا پیکربندی نشده است. برای فعال‌سازی، "
                "CARDIOAI_LLM_ENGINE=medgemma و CARDIOAI_LLM_MODEL را روی یک چک‌پوینت "
                "منتشرشده تنظیم و سرویس را دوباره راه‌اندازی کنید. تا آن زمان پاسخ‌ها با "
                "موتور بازیابی قطعی ساخته و با برچسب engine='deterministic' ارائه می‌شوند."
            ),
        }
    if spec is None:
        return {
            "id": model,
            "recognised": False,
            "note_en": (
                "This model id is not one of the published MedGemma checkpoints, so "
                "no specification is claimed for it. It may be a fine-tune."
            ),
            "note_fa": (
                "این شناسهٔ مدل یکی از چک‌پوینت‌های منتشرشدهٔ مدجمّا نیست؛ بنابراین هیچ "
                "مشخصاتی برایش ادعا نمی‌شود. ممکن است نسخهٔ سازگارسازی‌شده باشد."
            ),
        }
    return {"id": model, "recognised": True, **spec}


# ------------------------------------------------------------------- the request


def build_messages(
    question: str,
    context: str,
    lang: str,
    *,
    language_name: str,
) -> list[dict[str, str]]:
    """Messages tuned for MedGemma's own instruction-following.

    The system prompt is stricter than the generic one in two places, both taken
    from the model card rather than invented here:

    * the model is told it is a base model nearing the edge of its intended use,
      which is what the card says it is;
    * it is told explicitly not to produce diagnosis, dosing or management, which
      the card names as out-of-scope outputs.

    The citation requirement is kept from the generic prompt because retrieval —
    not the model — is the source of facts in this system.
    """
    system = f"""You are MedGemma 2 serving as the synthesis step of CardioAI, a
decision-support and teaching tool for clinicians. You are not a clinician and you
do not practise medicine.

Hard rules:
1. Use ONLY the numbered sources [S1], [S2], ... below. If they do not answer the
   question, say so plainly. Do not fill a gap from memory.
2. Cite [S#] after every factual claim. An uncited claim is a defect.
3. Put any emergency finding first, before anything else.
4. Do not give a diagnosis, a dose for a specific patient, a treatment
   recommendation, or a clinical calculation. You may describe what the evidence
   says and what a clinician would need to decide.
5. State what is uncertain and what information is missing.
6. Answer in {language_name}. Be concise and structured.

Answer as a JSON object with exactly these keys:
{{"answer": "markdown answer with [S#] citations",
  "emergency": true/false,
  "confidence": 0.0-1.0,
  "missing_information": ["..."],
  "caveats": ["..."]}}"""

    user = f"""Question: {question}

Sources:
{context}

Answer in {language_name}, citing the sources above."""

    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def sampling_params() -> dict[str, Any]:
    """Parameters for one call, from the model card."""
    return dict(SAMPLING)


# ---------------------------------------------------------------------- verify


@dataclass
class VerifyResult:
    """The outcome of actually asking the configured endpoint what it serves.

    This exists because "configured" and "working" are different claims, and the
    status payload should not conflate them. A base URL and a model name in a
    config file prove nothing; a successful round trip with a token returned is
    the smallest honest evidence.
    """

    attempted: bool
    ok: bool
    detail_en: str
    detail_fa: str
    served_model: str = ""
    latency_ms: int = 0


def verify() -> VerifyResult:
    """One small completion against the configured endpoint.

    Deliberately cheap — a handful of tokens — and deliberately honest about
    failure. It never raises and never enables anything: a successful verify
    means "something answered at this URL", not "the answers are correct".
    """
    if not is_medgemma():
        return VerifyResult(
            attempted=False,
            ok=False,
            detail_en="No MedGemma model is configured, so there is nothing to verify.",
            detail_fa="هیچ مدل مدجمّایی پیکربندی نشده، پس چیزی برای بررسی نیست.",
        )
    if not provider.ai_enabled():
        return VerifyResult(
            attempted=False,
            ok=False,
            detail_en=(
                "A MedGemma model id is set but the endpoint has no credentials, so "
                "no request was sent. Set CARDIOAI_LLM_API_KEY (or point "
                "CARDIOAI_LLM_BASE_URL at a local server that needs none)."
            ),
            detail_fa=(
                "شناسهٔ مدل مدجمّا تنظیم شده اما نقطهٔ پایانی اعتبارنامه ندارد، پس "
                "درخواستی فرستاده نشد."
            ),
        )

    result = provider.complete(
        [{"role": "user", "content": "Reply with the single word: ready"}],
        max_tokens=8,
        temperature=0.0,
    )
    if result.ok:
        return VerifyResult(
            attempted=True,
            ok=True,
            detail_en=(
                f"The endpoint answered in {result.latency_ms} ms. This proves the "
                "server responds; it does not prove the weights, the version, or the "
                "quality of an answer."
            ),
            detail_fa=(
                f"نقطهٔ پایانی در {result.latency_ms} میلی‌ثانیه پاسخ داد. این فقط نشان "
                "می‌دهد سرور پاسخ می‌دهد؛ نه وزن‌ها، نه نسخه و نه کیفیت پاسخ را اثبات نمی‌کند."
            ),
            served_model=result.model,
            latency_ms=result.latency_ms,
        )
    return VerifyResult(
        attempted=True,
        ok=False,
        detail_en=f"No answer: {result.error or 'unknown error'}.",
        detail_fa=f"پاسخی نیامد: {result.error or 'خطای نامعلوم'}.",
        latency_ms=result.latency_ms,
    )


# ----------------------------------------------------------------------- status


def status_block() -> dict[str, Any]:
    """Everything the UI needs to describe this provider without overstating it."""
    model = selected_model()
    configured = is_medgemma()
    enabled = provider.ai_enabled()
    return {
        "provider": "medgemma" if configured else settings.llm_engine,
        "configured": configured,
        "enabled": enabled if configured else False,
        "model": model_info(),
        "sampling": sampling_params(),
        "max_new_tokens": MAX_NEW_TOKENS,
        # Vision is a capability of the model, not a feature of this deployment.
        "vision_enabled": False,
        "vision_reason_en": (
            "MedGemma 2 accepts images, but this deployment does not send them. There "
            "is no consent, retention or de-identification path for patient images "
            "here, and a capability is not a licence."
        ),
        "vision_reason_fa": (
            "مدجمّا ۲ تصویر می‌پذیرد، اما این استقرار تصویری نمی‌فرستد. مسیر رضایت، "
            "نگهداشت و بی‌نام‌سازی تصاویر بیمار وجود ندارد؛ داشتن یک توانایی مجوز "
            "استفاده از آن نیست."
        ),
        "intended_use_en": INTENDED_USE_EN,
        "intended_use_fa": INTENDED_USE_FA,
        "limits_en": LIMITS_EN,
        "limits_fa": LIMITS_FA,
        "citation_en": CITATION_EN,
        "citation_fa": CITATION_FA,
        # Where the facts come from is the thing a reader most needs to know.
        "role_en": (
            "Retrieval supplies the evidence and the citations. When enabled, "
            "MedGemma only assembles an explanation over those passages; when it is "
            "not, the deterministic assembler writes the answer from the same "
            "passages. The model is never the source of a fact."
        ),
        "role_fa": (
            "بازیابی، شواهد و ارجاع‌ها را می‌دهد. مدجمّا وقتی فعال باشد فقط توضیحی "
            "روی همان گذرها می‌سازد؛ وقتی فعال نباشد، مونتاژگر قطعی پاسخ را از همان "
            "گذرها می‌نویسد. مدل هرگز منبع یک واقعیت نیست."
        ),
    }
