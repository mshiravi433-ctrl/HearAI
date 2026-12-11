"""The model registry.

Every model this platform can use, described with the fields that decide whether
it may use it: licence, modality, hardware, validation status, and the privacy
regime it implies.

The governing rule, from the brief and from ordinary sense: **routing priority 1
is task suitability, but priority 2 is clinical validation status and priority 3
is privacy compatibility.** A cheap model is never chosen over a suitable one,
and a sensitive case is never routed to a free public API. That ordering is
enforced in `router.py`, not merely documented here.

Three honest labels this file will not fudge:

* `validation` — "none" is the default. An open-weight model is not clinically
  validated by being popular. The project's own engines (calculators, ECG
  intervals, interaction checks) are the only components with unit-tested
  behaviour, and they are deterministic tools, not models.
* `weights_present` — whether this deployment can actually reach the model.
  Almost everywhere this is False. Pretending otherwise would make the UI show a
  capability that does not exist.
* `resident` — a model that runs on this machine. There is no confirmed GPU here,
  so resident models are limited to what CPU inference can carry, and the router
  says so rather than timing out in front of a physician.

Nothing here downloads weights. Selecting a model is a configuration act; running
one is an infrastructure act, and this module keeps them separate.
"""

from __future__ import annotations

import os
import platform
import shutil
from dataclasses import dataclass, field
from typing import Any

# ------------------------------------------------------------------------- typing

#: Tasks a model can be asked to do. Routing matches on these.
TASKS = (
    "reasoning",       # multi-step clinical reasoning over retrieved evidence
    "chat",            # ordinary conversational turn
    "summarise",       # document / report summarisation
    "extract",         # structured extraction from text
    "vision",          # image understanding
    "speech",          # audio transcription
    "embedding",       # retrieval vectors
    "ecg",             # ECG signal / waveform model
)

#: How a provider handles data. This is the field that blocks routing.
#: - local:    weights on this machine; nothing leaves it
#: - private:  contractual no-retention / enterprise agreement assumed
#: - public:   a free-tier endpoint. Assume prompts may be retained and possibly
#:             used for training unless the operator has verified otherwise.
DATA_REGIMES = ("local", "private", "public")

#: Validation status. `none` is the default and must stay that way unless a
#: specific evaluation in this repository backs a higher claim.
VALIDATION = ("none", "benchmarked", "unit-tested", "clinically-validated")


@dataclass(frozen=True)
class ModelEntry:
    id: str
    name: str
    vendor: str
    tasks: tuple[str, ...]
    modality_in: tuple[str, ...] = ("text",)
    modality_out: tuple[str, ...] = ("text",)
    license: str = "unknown"
    #: local | private | public
    data_regime: str = "public"
    #: Can this machine run it, right now, without downloading anything?
    weights_present: bool = False
    #: Runs on this machine (as opposed to a remote API).
    resident: bool = False
    #: Rough hardware need, stated so an operator can decide.
    hardware_en: str = ""
    hardware_fa: str = ""
    context_tokens: int | None = None
    #: none | benchmarked | unit-tested | clinically-validated
    validation: str = "none"
    intended_use_en: str = ""
    intended_use_fa: str = ""
    limitations_en: tuple[str, ...] = ()
    limitations_fa: tuple[str, ...] = ()
    model_card: str = ""
    version: str = ""
    #: Cost tier for the zero-budget mode. 0 = free, 1 = paid.
    cost_tier: int = 1
    #: Whether the operator has actually configured credentials for it.
    config_env: tuple[str, ...] = ()

    def available(self) -> bool:
        """Configured *and* reachable.

        For a remote API that means the environment variables exist. For a local
        model it means the weights are on disk. Either way this is a claim about
        configuration, never about quality.
        """
        if self.resident:
            return self.weights_present
        return all(os.environ.get(k) for k in self.config_env) if self.config_env else False

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "vendor": self.vendor,
            "tasks": list(self.tasks),
            "modality_in": list(self.modality_in),
            "modality_out": list(self.modality_out),
            "license": self.license,
            "data_regime": self.data_regime,
            "resident": self.resident,
            "available": self.available(),
            "cost_tier": self.cost_tier,
            "context_tokens": self.context_tokens,
            "validation": self.validation,
            "version": self.version,
            "hardware_en": self.hardware_en,
            "hardware_fa": self.hardware_fa,
            "intended_use_en": self.intended_use_en,
            "intended_use_fa": self.intended_use_fa,
            "limitations_en": list(self.limitations_en),
            "limitations_fa": list(self.limitations_fa),
            "model_card": self.model_card,
        }


# ------------------------------------------------------------------- the models
#
# Order within each task group is preference order, subject to the router's
# suitability/privacy checks. `data_regime` and `validation` are the fields that
# actually constrain routing.

_MODELS: list[ModelEntry] = [
    # ------------------------------------------------------- local / open-weight
    ModelEntry(
        id="medgemma-2-e4b",
        name="MedGemma 2 4B (E4B)",
        vendor="Google",
        tasks=("reasoning", "chat", "summarise", "vision"),
        modality_in=("text", "image", "video", "audio"),
        license="HAI-DEF terms of use (open weights, gated)",
        data_regime="local",
        resident=False,
        hardware_en="≈8 GB VRAM in BF16, or a quantised CPU build; must be served "
        "behind an OpenAI-compatible endpoint (vLLM / llama.cpp server).",
        hardware_fa="حدود ۸ گیگابایت VRAM در BF16، یا نسخهٔ کوانتیزه روی CPU؛ باید پشت "
        "یک نقطهٔ پایانی سازگار با OpenAI سرو شود.",
        context_tokens=128_000,
        validation="benchmarked",
        intended_use_en="Medical text and image comprehension; a starting point that "
        "requires adaptation before any clinical use.",
        intended_use_fa="درک متن و تصویر پزشکی؛ نقطهٔ شروعی که پیش از هر کاربرد بالینی "
        "نیاز به سازگارسازی دارد.",
        limitations_en=(
            "Not validated for clinical use without fine-tuning and local evaluation.",
            "Vision is implemented in this repository but disabled by policy: no "
            "consent, retention or de-identification path for patient images exists.",
        ),
        limitations_fa=(
            "بدون سازگارسازی و اعتبارسنجی محلی برای کاربرد بالینی اعتبارسنجی نشده است.",
            "قابلیت تصویر در این مخزن پیاده‌سازی شده اما با سیاست خاموش است: مسیر رضایت، "
            "نگهداشت و بی‌نام‌سازی تصویر بیمار وجود ندارد.",
        ),
        model_card="https://developers.google.com/health-ai-developer-foundations/medgemma/model-card",
        config_env=("CARDIOAI_LLM_BASE_URL",),
        cost_tier=0,
    ),
    ModelEntry(
        id="medgemma-2-26b-a4b",
        name="MedGemma 2 26B MoE (A4B)",
        vendor="Google",
        tasks=("reasoning", "chat", "summarise", "vision"),
        modality_in=("text", "image", "video"),
        license="HAI-DEF terms of use (open weights, gated)",
        data_regime="local",
        hardware_en="≈55 GB in BF16 for on-prem servers, or a 4-bit build around 15 GB. "
        "Not runnable on a CPU-only host at usable speed.",
        hardware_fa="حدود ۵۵ گیگابایت در BF16 برای سرور درون‌سازمانی، یا نسخهٔ ۴ بیتی "
        "حدود ۱۵ گیگابایت. روی میزبان بدون GPU با سرعت قابل استفاده اجرا نمی‌شود.",
        context_tokens=256_000,
        validation="benchmarked",
        intended_use_en="Hospital on-premises and private-cloud deployment of the same "
        "medical foundation model.",
        intended_use_fa="استقرار درون‌بیمارستانی و ابر خصوصی همان مدل پایهٔ پزشکی.",
        limitations_en=("Same validation caveats as the 4B, at a hardware cost most "
                        "deployments cannot meet.",),
        limitations_fa=("همان قیدهای اعتبارسنجی نسخهٔ ۴B، با هزینهٔ سخت‌افزاری که بیشتر "
                        "استقرارها نمی‌توانند تأمین کنند.",),
        model_card="https://developers.google.com/health-ai-developer-foundations/medgemma/model-card",
        config_env=("CARDIOAI_LLM_BASE_URL",),
        cost_tier=0,
    ),
    ModelEntry(
        id="medasr",
        name="MedASR",
        vendor="Google",
        tasks=("speech",),
        modality_in=("audio",),
        modality_out=("text",),
        license="HAI-DEF terms of use",
        data_regime="local",
        hardware_en="A few hundred MB; CPU inference is adequate for dictation.",
        hardware_fa="چند صد مگابایت؛ استنتاج روی CPU برای دیکته کافی است.",
        validation="none",
        intended_use_en="Medical speech recognition for dictation of notes.",
        intended_use_fa="تشخیص گفتار پزشکی برای دیکتهٔ یادداشت‌ها.",
        limitations_en=("Not integrated in this build. Dictation in the chat composer "
                        "uses the browser's own speech recognition, which is a different "
                        "engine and is labelled as such.",),
        limitations_fa=("در این نسخه یکپارچه نشده است. دیکته در نوار نگارش چت از تشخیص "
                        "گفتار خود مرورگر استفاده می‌کند که موتور دیگری است و همان‌گونه "
                        "برچسب می‌خورد.",),
        model_card="https://developers.google.com/health-ai-developer-foundations/medasr",
        cost_tier=0,
    ),
    ModelEntry(
        id="medsiglip",
        name="MedSigLIP",
        vendor="Google",
        tasks=("vision", "embedding"),
        modality_in=("image",),
        license="HAI-DEF terms of use",
        data_regime="local",
        hardware_en="≈1.5 GB; CPU-capable for single images.",
        hardware_fa="حدود ۱.۵ گیگابایت؛ برای تصویر تکی روی CPU قابل اجرا است.",
        validation="benchmarked",
        intended_use_en="Image classification and zero-shot image labelling; recommended "
        "by Google for image tasks that do not need text generation.",
        intended_use_fa="دسته‌بندی تصویر و برچسب‌زنی چندریختی؛ گوگل آن را برای کارهای "
        "تصویری که تولید متن لازم ندارند توصیه می‌کند.",
        limitations_en=("Not integrated. Would require the same image-governance work "
                        "that keeps vision disabled for MedGemma.",),
        limitations_fa=("یکپارچه نشده. همان کار حاکمیتی تصویر را لازم دارد که قابلیت "
                        "تصویر مدجمّا را خاموش نگه داشته است.",),
        model_card="https://developers.google.com/health-ai-developer-foundations/medsiglip",
        cost_tier=0,
    ),
    # ------------------------------------------------------------- hosted APIs
    ModelEntry(
        id="gemini-2.5-pro",
        name="Gemini 2.5 Pro",
        vendor="Google",
        tasks=("reasoning", "chat", "summarise", "extract", "vision"),
        modality_in=("text", "image", "pdf"),
        license="Google API terms; paid tier",
        data_regime="private",
        hardware_en="None local — hosted.",
        hardware_fa="محلی لازم نیست — میزبانی‌شده.",
        context_tokens=1_000_000,
        validation="none",
        intended_use_en="General reasoning over long documents; suitable for "
        "literature synthesis and report comprehension.",
        intended_use_fa="استدلال عمومی روی اسناد بلند؛ مناسب ترکیب متون علمی و درک گزارش.",
        limitations_en=(
            "A general model, not a medical device. Free-tier prompts may be used to "
            "improve the product; the operator must confirm the tier before use.",
            "Not routed to for patient-identifiable content in this build.",
        ),
        limitations_fa=(
            "مدلی عمومی، نه یک وسیلهٔ پزشکی. درخواست‌های سطح رایگان ممکن است برای بهبود "
            "محصول استفاده شوند؛ اپراتور باید پیش از استفاده سطح را تأیید کند.",
            "در این نسخه برای محتوای هویت‌دار بیمار مسیریابی نمی‌شود.",
        ),
        config_env=("GEMINI_API_KEY",),
        cost_tier=1,
    ),
    ModelEntry(
        id="gemini-2.5-flash",
        name="Gemini 2.5 Flash",
        vendor="Google",
        tasks=("chat", "summarise", "extract", "vision"),
        modality_in=("text", "image", "pdf"),
        license="Google API terms; free tier exists with limits",
        data_regime="public",
        hardware_en="None local — hosted.",
        hardware_fa="محلی لازم نیست — میزبانی‌شده.",
        context_tokens=1_000_000,
        validation="none",
        intended_use_en="Fast summarisation and extraction on non-sensitive text.",
        intended_use_fa="خلاصه‌سازی و استخراج سریع روی متن غیرحساس.",
        limitations_en=("Free tier: prompts may be used to improve the product. Blocked "
                        "for any request carrying patient identifiers.",),
        limitations_fa=("سطح رایگان: درخواست‌ها ممکن است برای بهبود محصول استفاده شوند. "
                        "برای هر درخواست حاوی شناسهٔ بیمار مسدود است.",),
        config_env=("GEMINI_API_KEY",),
        cost_tier=0,
    ),
    ModelEntry(
        id="openrouter-auto",
        name="OpenRouter (auto-selected open models)",
        vendor="OpenRouter",
        tasks=("chat", "summarise", "reasoning"),
        license="Per underlying model; often open-weight",
        data_regime="public",
        hardware_en="None local — hosted.",
        hardware_fa="محلی لازم نیست — میزبانی‌شده.",
        validation="none",
        intended_use_en="Model comparison and non-sensitive general tasks.",
        intended_use_fa="مقایسهٔ مدل‌ها و کارهای عمومی غیرحساس.",
        limitations_en=(
            "Model availability and free quotas change without notice; this registry "
            "does not promise any particular model stays reachable or free.",
            "Never used for patient-identifiable content.",
        ),
        limitations_fa=(
            "دسترس‌پذیری مدل‌ها و سهمیهٔ رایگان بدون اطلاع تغییر می‌کند؛ این فهرست تضمین "
            "نمی‌دهد هیچ مدل خاصی در دسترس یا رایگان بماند.",
            "هرگز برای محتوای هویت‌دار بیمار استفاده نمی‌شود.",
        ),
        config_env=("OPENROUTER_API_KEY",),
        cost_tier=0,
    ),
    ModelEntry(
        id="groq-fast",
        name="Groq (fast inference)",
        vendor="Groq",
        tasks=("chat", "summarise"),
        license="Per hosted model",
        data_regime="public",
        hardware_en="None local — hosted on Groq LPUs.",
        hardware_fa="محلی لازم نیست — روی LPUهای Groq میزبانی می‌شود.",
        validation="none",
        intended_use_en="Low-latency chat on non-sensitive text.",
        intended_use_fa="چت کم‌تأخیر روی متن غیرحساس.",
        limitations_en=("Rate limits and model availability must be verified at "
                        "activation; not verified in this build.",),
        limitations_fa=("محدودیت نرخ و دسترس‌پذیری مدل باید در زمان فعال‌سازی بررسی شود؛ "
                        "در این نسخه بررسی نشده.",),
        config_env=("GROQ_API_KEY",),
        cost_tier=0,
    ),
    ModelEntry(
        id="ollama-local",
        name="Ollama (local models)",
        vendor="Ollama",
        tasks=("chat", "summarise", "embedding"),
        license="Per pulled model",
        data_regime="local",
        hardware_en="Depends on the pulled model; 7–8B 4-bit models run on 8–16 GB RAM.",
        hardware_fa="به مدل کشیده‌شده بستگی دارد؛ مدل‌های ۷ تا ۸ میلیاردی ۴ بیتی روی ۸ تا "
        "۱۶ گیگابایت رم اجرا می‌شوند.",
        validation="none",
        intended_use_en="Fully local inference for cases that may not leave the machine.",
        intended_use_fa="استنتاج کاملاً محلی برای مواردی که نباید از دستگاه خارج شوند.",
        limitations_en=("Only usable if the Ollama daemon is running locally. Its presence "
                        "is probed, not assumed.",),
        limitations_fa=("فقط اگر سرویس Ollama به‌صورت محلی در حال اجرا باشد قابل استفاده "
                        "است. وجود آن بررسی می‌شود، نه فرض.",),
        cost_tier=0,
    ),
    ModelEntry(
        id="hf-inference",
        name="Hugging Face Inference",
        vendor="Hugging Face",
        tasks=("chat", "vision", "embedding"),
        license="Per repository",
        data_regime="public",
        hardware_en="None local — hosted.",
        hardware_fa="محلی لازم نیست — میزبانی‌شده.",
        validation="none",
        intended_use_en="Model discovery, experiments, and open-weight evaluation.",
        intended_use_fa="کشف مدل، آزمایش، و ارزیابی مدل‌های وزنی.",
        limitations_en=("Free hosted inference is rate-limited and may be withdrawn; "
                        "this build does not assume it exists.",),
        limitations_fa=("استنتاج میزبانی‌شدهٔ رایگان محدود به نرخ است و ممکن است لغو شود؛ "
                        "این نسخه وجود آن را فرض نمی‌کند.",),
        config_env=("HF_TOKEN",),
        cost_tier=0,
    ),
    # ------------------------------------------------------------- our own tools
    ModelEntry(
        id="cardioai-engines",
        name="CardioAI deterministic engines",
        vendor="This project",
        tasks=("reasoning", "extract"),
        modality_in=("text", "structured"),
        license="Project licence",
        data_regime="local",
        resident=True,
        weights_present=True,
        hardware_en="None — pure Python, milliseconds.",
        hardware_fa="هیچ — پایتون خالص، میلی‌ثانیه‌ای.",
        validation="unit-tested",
        intended_use_en="Calculators, triage rules, drug-interaction checking, ECG "
        "interval analysis, laboratory interpretation.",
        intended_use_fa="ماشین‌حساب‌ها، قواعد سه‌تایی، بررسی تداخل دارویی، تحلیل فواصل نوار "
        "قلب، تفسیر آزمایشگاه.",
        limitations_en=("Covers what is deterministic and tested. It cannot summarise a "
                        "document or reason across a case — that needs a language model, "
                        "and when none is configured the answer says so.",),
        limitations_fa=("آنچه قطعی و آزمون‌شده است را پوشش می‌دهد. نمی‌تواند سندی را خلاصه "
                        "کند یا روی یک مورد استدلال کند — آن کار مدل زبانی می‌خواهد و وقتی "
                        "مدلی پیکربندی نشده باشد، پاسخ همین را می‌گوید.",),
        cost_tier=0,
    ),
]

MODELS: dict[str, ModelEntry] = {m.id: m for m in _MODELS}


# ----------------------------------------------------------------- hardware probe


def probe_hardware() -> dict[str, Any]:
    """What this machine actually is.

    The brief asked for hardware-aware model selection and explicitly warned that
    the server's RAM and GPU status were unknown. Rather than guess, this probes.
    It reports only what it can observe; an absent nvidia-smi is reported as
    "no GPU detected", not as "no GPU".
    """

    info: dict[str, Any] = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor() or platform.machine(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "gpu_detected": False,
        "gpu": "",
        "ram_gb": None,
        "disk_free_gb": None,
        "ollama_running": False,
    }

    # GPU: the presence of the CLI is evidence; its absence is not proof.
    if shutil.which("nvidia-smi"):
        try:
            import subprocess

            out = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                capture_output=True,
                text=True,
                timeout=4,
            )
            if out.returncode == 0 and out.stdout.strip():
                info["gpu_detected"] = True
                info["gpu"] = out.stdout.strip().splitlines()[0]
        except Exception:  # noqa: BLE001 - a probe must never break a request
            pass

    # RAM, without adding a dependency.
    try:
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemTotal:"):
                    kb = int(line.split()[1])
                    info["ram_gb"] = round(kb / 1024 / 1024, 1)
                    break
    except OSError:
        pass

    try:
        usage = shutil.disk_usage("/")
        info["disk_free_gb"] = round(usage.free / 1024**3, 1)
    except OSError:
        pass

    # Ollama: probe the port rather than assume the daemon exists.
    try:
        import socket

        with socket.create_connection(("127.0.0.1", 11434), timeout=0.4):
            info["ollama_running"] = True
    except OSError:
        info["ollama_running"] = False

    return info


def resident_capability() -> dict[str, Any]:
    """Which resident models this hardware could plausibly run.

    Deliberately conservative. "Could plausibly run" is not "is running": every
    entry returned here still needs weights and a server.
    """
    hw = probe_hardware()
    ram = hw.get("ram_gb") or 0
    can = []
    if hw["gpu_detected"]:
        can.append("medgemma-2-e4b")
    if ram >= 16:
        can.append("ollama-local")
    return {
        "hardware": hw,
        "plausible_resident_models": can,
        "note_en": (
            "A model that cannot run efficiently stays an optional integration. This "
            "list is what the hardware could carry, not what is installed."
        ),
        "note_fa": (
            "مدلی که به‌صرفه اجرا نمی‌شود یک یکپارچه‌سازی اختیاری می‌ماند. این فهرست "
            "چیزی است که سخت‌افزار می‌تواند حمل کند، نه چیزی که نصب شده است."
        ),
    }


# --------------------------------------------------------------------- lookup


def by_task(task: str) -> list[ModelEntry]:
    """Models claiming a task, most-validated first, then local before cloud.

    The ordering matters: a caller that takes the first entry of this list is
    taking the safest one, not the cheapest or the newest.
    """
    rank_val = {v: i for i, v in enumerate(reversed(VALIDATION))}
    rank_regime = {"local": 0, "private": 1, "public": 2}
    hits = [m for m in MODELS.values() if task in m.tasks]
    return sorted(hits, key=lambda m: (rank_val.get(m.validation, 9), rank_regime.get(m.data_regime, 9)))


def get(model_id: str) -> ModelEntry | None:
    return MODELS.get(model_id)


def available_models() -> list[ModelEntry]:
    return [m for m in MODELS.values() if m.available()]


def registry_summary() -> dict[str, Any]:
    return {
        "total": len(MODELS),
        "available": len(available_models()),
        "resident": len([m for m in MODELS.values() if m.resident]),
        "by_task": {t: len(by_task(t)) for t in TASKS},
        "models": [m.to_dict() for m in MODELS.values()],
        "note_en": (
            "Most entries are registered but not available: registering a model is not "
            "the same as being able to run it. Availability here means credentials "
            "(remote) or weights (local) are actually present."
        ),
        "note_fa": (
            "بیشتر مدل‌ها ثبت شده‌اند اما در دسترس نیستند: ثبت یک مدل با توانایی اجرای آن "
            "یکی نیست. «در دسترس» در اینجا یعنی اعتبارنامه (دور) یا وزن‌ها (محلی) واقعاً "
            "موجود باشند."
        ),
    }
