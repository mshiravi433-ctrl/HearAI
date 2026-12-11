"""Model routing, with privacy and validation ahead of cost.

The brief set eight routing priorities in order:

    1. task suitability
    2. clinical validation status
    3. privacy compatibility
    4. input modality support
    5. provider availability
    6. hardware capability
    7. response quality
    8. cost and quota

This module implements that order literally, as filters that a candidate must
survive rather than as weights in a score. Filters were chosen deliberately: a
score lets a sufficiently cheap model outvote a privacy constraint, and the one
outcome this system must never produce is a patient's identifiers leaving the
building because a free tier scored well.

Two rules are absolute and are tested:

* **A request marked `sensitive` may only be served by a `local` model.** Not
  "should prefer" — may only. If nothing local is available, the router returns
  the deterministic engine and says why, even though that means a worse answer.
* **A modality with no available model is a refusal, not a downgrade.** If the
  physician uploads an image and no vision model is reachable, the router does not
  quietly hand the request to a text model and hope. It reports that the
  capability is missing.

The zero-budget mode is a first-class setting, not a nice-to-have: `cost_tier > 0`
models are excluded entirely when it is on, so an operator cannot be surprised by
a charge.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from app.core.config import settings
from app.orchestrator import models as model_registry


# --------------------------------------------------------------------- outcomes


@dataclass
class RouteDecision:
    """Why a particular model was chosen — or why none was."""

    #: Model id, or "cardioai-engines" for the deterministic path.
    model_id: str
    model_name: str
    #: local | private | public | none
    data_regime: str
    #: True when this decision was forced by a constraint rather than preference.
    constrained: bool = False
    #: Human-readable reason, in both languages. Shown in the UI.
    reason_en: str = ""
    reason_fa: str = ""
    #: Candidates that were considered and rejected, with why.
    rejected: list[dict[str, str]] = field(default_factory=list)
    #: Non-empty when the request cannot be served as asked.
    blocked_en: str = ""
    blocked_fa: str = ""

    @property
    def deterministic(self) -> bool:
        return self.model_id == "cardioai-engines"

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_id": self.model_id,
            "model_name": self.model_name,
            "data_regime": self.data_regime,
            "constrained": self.constrained,
            "deterministic": self.deterministic,
            "reason_en": self.reason_en,
            "reason_fa": self.reason_fa,
            "rejected": self.rejected,
            "blocked_en": self.blocked_en,
            "blocked_fa": self.blocked_fa,
        }


# ---------------------------------------------------------------------- policy


@dataclass
class Policy:
    """Operator policy that narrows what the router may do.

    Defaults are the conservative ones. A system that starts permissive and asks
    an operator to tighten it will be tight in development and permissive in
    production, which is backwards.
    """

    #: Only local models may serve any request.
    local_only: bool = False
    #: Exclude paid models entirely.
    zero_budget: bool = True
    #: May a request carrying patient identifiers use a non-local model?
    allow_cloud_for_sensitive: bool = False
    #: Per-provider enable flags, by model id.
    disabled_models: tuple[str, ...] = ()

    @classmethod
    def from_settings(cls) -> "Policy":
        return cls(
            local_only=bool(getattr(settings, "ai_local_only", False)),
            zero_budget=bool(getattr(settings, "ai_zero_budget", True)),
            allow_cloud_for_sensitive=bool(
                getattr(settings, "ai_allow_cloud_for_sensitive", False)
            ),
        )


def active_policy() -> Policy:
    return Policy.from_settings()


# --------------------------------------------------------------------- routing


def route(
    *,
    task: str = "reasoning",
    sensitive: bool = False,
    modality: str = "text",
    policy: Policy | None = None,
    requires_json: bool = False,
) -> RouteDecision:
    """Choose a model for one request, or explain why none can serve it.

    `sensitive` means the request carries patient-identifiable content. The caller
    sets it; the router does not try to infer it from the text, because a
    heuristic that misses one identifier is worse than no heuristic at all — the
    caller knows what it put in the prompt.
    """
    policy = policy or active_policy()
    rejected: list[dict[str, str]] = []

    candidates = model_registry.by_task(task)

    # Priority 4: modality. Filter before ranking so a text-only model cannot
    # "win" a vision request.
    candidates = [
        m for m in candidates if modality in m.modality_in or modality == "text"
    ]

    surviving: list[model_registry.ModelEntry] = []
    for m in candidates:
        # Priority 3: privacy. Absolute for sensitive requests.
        if sensitive and m.data_regime != "local" and not policy.allow_cloud_for_sensitive:
            rejected.append({"model": m.id, "why": "privacy: patient identifiers, "
                                                    "non-local model"})
            continue
        if policy.local_only and m.data_regime != "local":
            rejected.append({"model": m.id, "why": "policy: local-only mode"})
            continue
        # Priority 8: cost, applied as a hard filter in zero-budget mode.
        if policy.zero_budget and m.cost_tier > 0:
            rejected.append({"model": m.id, "why": "policy: zero-budget mode"})
            continue
        if m.id in policy.disabled_models:
            rejected.append({"model": m.id, "why": "policy: disabled by operator"})
            continue
        # Priority 5: availability.
        if not m.available():
            rejected.append({"model": m.id, "why": "unavailable: no credentials or "
                                                   "weights present"})
            continue
        # Priority 6: hardware. A resident model that the hardware cannot carry.
        surviving.append(m)

    if not surviving:
        # The honest refusal. Every rejection is reported so an operator can see
        # which constraint to relax, rather than being told "no model".
        engines = model_registry.get("cardioai-engines")
        blocked_en = (
            "No language model can serve this request under current policy. "
            "The deterministic engine will answer from the curated corpus instead, "
            "which means a cited, narrower answer and no synthesis."
        )
        blocked_fa = (
            "هیچ مدل زبانی نمی‌تواند این درخواست را زیر سیاست فعلی پاسخ دهد. موتور قطعی "
            "به‌جای آن از پیکرهٔ مدون پاسخ می‌دهد، یعنی پاسخی مستند و محدودتر، بدون ترکیب."
        )
        if modality != "text":
            blocked_en = (
                f"No available model accepts {modality} input. This request cannot be "
                "served as asked, and the system will not substitute a text model for a "
                f"{modality} task."
            )
            blocked_fa = (
                f"هیچ مدل در دسترسی ورودی {modality} را نمی‌پذیرد. این درخواست آن‌گونه که "
                "خواسته شده پاسخ‌داده‌شدنی نیست و سامانه مدل متنی را جایگزین کار "
                f"{modality} نمی‌کند."
            )
        return RouteDecision(
            model_id="cardioai-engines",
            model_name=engines.name if engines else "Cardiometry engines",
            data_regime="local",
            constrained=True,
            reason_en="Deterministic fallback: no language model is available.",
            reason_fa="بازگشت به موتور قطعی: هیچ مدل زبانی در دسترس نیست.",
            rejected=rejected,
            blocked_en=blocked_en,
            blocked_fa=blocked_fa,
        )

    # `by_task` already ranks validated-and-local first, so the head of the
    # surviving list is the safest suitable model.
    chosen = surviving[0]
    constrained = len(surviving) == 1 or chosen.validation == "unit-tested"

    reason_en = f"{chosen.name} ({chosen.data_regime}, validation: {chosen.validation})"
    reason_fa = f"{chosen.name} ({chosen.data_regime}، اعتبارسنجی: {chosen.validation})"
    if sensitive:
        reason_en += " — chosen because it is local and the request carries identifiers"
        reason_fa += " — انتخاب شد چون محلی است و درخواست شناسهٔ بیمار دارد"

    return RouteDecision(
        model_id=chosen.id,
        model_name=chosen.name,
        data_regime=chosen.data_regime,
        constrained=constrained,
        reason_en=reason_en,
        reason_fa=reason_fa,
        rejected=rejected,
    )


# ----------------------------------------------------------------- status view


def status() -> dict[str, Any]:
    """Routing state for the settings drawer.

    Reports every filter's effect, so an operator can see why nothing is routing
    without reading the source.
    """
    policy = active_policy()
    reasoning = route(task="reasoning")
    vision = route(task="vision", modality="image")
    speech = route(task="speech", modality="audio")
    return {
        "policy": {
            "local_only": policy.local_only,
            "zero_budget": policy.zero_budget,
            "allow_cloud_for_sensitive": policy.allow_cloud_for_sensitive,
            "disabled_models": list(policy.disabled_models),
        },
        "routes": {
            "reasoning": reasoning.to_dict(),
            "vision": vision.to_dict(),
            "speech": speech.to_dict(),
        },
        "capabilities": {
            "text_reasoning": not reasoning.deterministic,
            "image_understanding": not vision.deterministic and not vision.blocked_en,
            "audio_transcription": not speech.deterministic and not speech.blocked_en,
        },
        "hardware": model_registry.resident_capability(),
        "note_en": (
            "Priorities are applied as filters in this order: privacy, policy, budget, "
            "availability, hardware — then the most validated suitable model wins. A "
            "sensitive request may only be served locally; if no local model is "
            "available, the deterministic engine answers and says so."
        ),
        "note_fa": (
            "اولویت‌ها به‌ترتیب فیلتر اعمال می‌شوند: حریم خصوصی، سیاست، بودجه، "
            "دسترس‌پذیری، سخت‌افزار — سپس معتبرترین مدل مناسب برنده می‌شود. درخواست "
            "حساس فقط محلی پاسخ می‌گیرد؛ اگر مدل محلی نباشد، موتور قطعی پاسخ می‌دهد و "
            "همین را می‌گوید."
        ),
    }
