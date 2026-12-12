"""LLM provider abstraction.

Design rules that this module enforces:

* **Keys never leave the server.** There is no endpoint that returns a key, and
  the browser never sees one. Everything goes through the FastAPI process.
* **Never fake AI.** When no provider is configured, `available()` is False and
  every caller must fall back to the deterministic assembler and label the
  output `engine="deterministic"`. We never invent a model answer.
* **Multi-provider with fallback.** The primary provider is tried first, then
  each entry in `CARDIOAI_LLM_FALLBACKS`. Every attempt is recorded so the
  response can report which provider actually served it.
* **Transport-agnostic.** Implemented against the OpenAI
  `/chat/completions` shape because nearly every vendor (OpenAI, Azure,
  OpenRouter, Groq, Together, vLLM, Ollama, LM Studio) speaks it.

This module is deliberately free of FastAPI imports so it can be unit-tested
with a monkeypatched transport.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.core.config import settings

Message = dict[str, str]


@dataclass
class LLMResult:
    """Outcome of a completion attempt, successful or not."""

    text: str = ""
    provider: str = "none"
    model: str = ""
    ok: bool = False
    error: str = ""
    latency_ms: int = 0
    attempts: list[dict[str, Any]] = field(default_factory=list)
    usage: dict[str, Any] = field(default_factory=dict)

    @property
    def engine(self) -> str:
        return "llm" if self.ok else "deterministic"


@dataclass
class Provider:
    name: str
    base_url: str
    api_key: str
    model: str

    @property
    def configured(self) -> bool:
        return bool(self.base_url and self.model)


def _providers() -> list[Provider]:
    """Primary provider first, then configured fallbacks."""
    primary = Provider(
        name="primary",
        base_url=settings.llm_base_url.rstrip("/"),
        api_key=settings.llm_api_key,
        model=settings.llm_model,
    )
    out = [primary]
    for i, raw in enumerate(settings.llm_fallbacks or []):
        if not isinstance(raw, dict):
            continue
        out.append(
            Provider(
                name=str(raw.get("name") or f"fallback-{i + 1}"),
                base_url=str(raw.get("base_url") or "").rstrip("/"),
                api_key=str(raw.get("api_key") or ""),
                model=str(raw.get("model") or ""),
            )
        )
    return out


def ai_enabled() -> bool:
    """True only when a real LLM is configured *and* has credentials.

    A local server (vLLM/Ollama) legitimately needs no key, so an explicit
    `base_url` that is not the public OpenAI host also counts as configured.
    """
    if settings.llm_engine.lower() not in {"openai", "openai-compatible", "llm", "medgemma"}:
        return False
    for p in _providers():
        if not p.configured:
            continue
        if p.api_key:
            return True
        if "api.openai.com" not in p.base_url:
            return True  # self-hosted endpoint, key optional
    return False


def _post_chat(
    provider: Provider,
    payload: dict[str, Any],
    *,
    extra_body: dict[str, Any] | None = None,
) -> LLMResult:
    started = time.perf_counter()
    url = f"{provider.base_url}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if provider.api_key:
        headers["Authorization"] = f"Bearer {provider.api_key}"

    body_out = dict(payload)
    if extra_body:
        # Server-specific sampling (MedGemma documents top_k, which the OpenAI
        # schema has no field for). Merged last so it cannot be clobbered.
        body_out.update(extra_body)

    try:
        with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
            resp = client.post(url, json=body_out, headers=headers)
    except httpx.TimeoutException:
        return LLMResult(
            provider=provider.name,
            model=provider.model,
            error="timeout",
            latency_ms=int((time.perf_counter() - started) * 1000),
        )
    except httpx.HTTPError as exc:
        return LLMResult(
            provider=provider.name,
            model=provider.model,
            error=f"transport: {type(exc).__name__}",
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    latency = int((time.perf_counter() - started) * 1000)
    if resp.status_code >= 400:
        # Truncate: provider errors can echo request content back.
        return LLMResult(
            provider=provider.name,
            model=provider.model,
            error=f"http {resp.status_code}: {resp.text[:180]}",
            latency_ms=latency,
        )

    try:
        body = resp.json()
        text = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, ValueError, TypeError):
        return LLMResult(
            provider=provider.name,
            model=provider.model,
            error="malformed_provider_response",
            latency_ms=latency,
        )

    return LLMResult(
        text=(text or "").strip(),
        provider=provider.name,
        model=provider.model,
        ok=bool(text and text.strip()),
        latency_ms=latency,
        usage=body.get("usage") or {},
    )


def complete(
    messages: list[Message],
    *,
    json_mode: bool = False,
    max_tokens: int | None = None,
    temperature: float | None = None,
    extra_body: dict[str, Any] | None = None,
) -> LLMResult:
    """Run a chat completion with provider fallback.

    Returns a failed `LLMResult` (never raises) when nothing is configured, so
    callers can degrade to the deterministic path instead of 500-ing.
    """
    if not ai_enabled():
        return LLMResult(error="no_provider_configured", provider="none")

    payload: dict[str, Any] = {
        "model": "",
        "messages": messages,
        "temperature": settings.llm_temperature if temperature is None else temperature,
        "max_tokens": max_tokens or settings.llm_max_tokens,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    attempts: list[dict[str, Any]] = []
    for provider in _providers():
        if not provider.configured:
            continue
        payload["model"] = provider.model
        result = _post_chat(provider, payload, extra_body=extra_body)

        # `response_format` is an OpenAI extension, not part of the schema every
        # OpenAI-*compatible* server implements. MedGemma served by vLLM is the
        # live example. Without this retry, a server that rejects the field would
        # fail every JSON call forever and the deployment would quietly fall back
        # to the deterministic engine while appearing merely slow.
        if (
            not result.ok
            and json_mode
            and "response_format" in payload
            and ("400" in result.error or "invalid" in result.error.lower())
        ):
            retry_payload = {k: v for k, v in payload.items() if k != "response_format"}
            result = _post_chat(provider, retry_payload, extra_body=extra_body)
            result.attempts = attempts + [
                {"provider": provider.name, "retried": "without response_format"}
            ]
        attempts.append(
            {
                "provider": provider.name,
                "model": provider.model,
                "ok": result.ok,
                "error": result.error,
                "latency_ms": result.latency_ms,
            }
        )
        if result.ok:
            result.attempts = attempts
            return result

    out = LLMResult(
        provider=attempts[-1]["provider"] if attempts else "none",
        error=attempts[-1]["error"] if attempts else "no_provider_configured",
        attempts=attempts,
    )
    return out


def provider_status() -> dict[str, Any]:
    """Configuration summary for /api/v1/ai/status — no secrets exposed."""
    # Local import: medgemma imports this module, so a top-level one is circular.
    from app.ai import medgemma

    providers = [
        {
            "name": p.name,
            "base_url": p.base_url,
            "model": p.model,
            "has_key": bool(p.api_key),
            "configured": p.configured,
        }
        for p in _providers()
    ]
    return {
        "engine": settings.llm_engine,
        "enabled": ai_enabled(),
        "providers": providers,
        "medgemma": medgemma.status_block(),
        "vision_enabled": False,
        "note": (
            "No API key is configured, so every answer is produced by the "
            "deterministic evidence-retrieval engine. Outputs are labelled "
            "engine='deterministic'; no text is invented by a model."
            if not ai_enabled()
            else "LLM provider configured. Keys stay on the server."
        ),
    }


def parse_json_block(text: str) -> dict[str, Any] | None:
    """Best-effort JSON extraction from a model reply."""
    text = (text or "").strip()
    if not text:
        return None
    if text.startswith("```"):
        text = text.split("```")[1] if "```" in text[3:] else text.strip("`")
        if text.lstrip().startswith("json"):
            text = text.lstrip()[4:]
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except ValueError:
        pass
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        try:
            parsed = json.loads(text[start : end + 1])
            return parsed if isinstance(parsed, dict) else None
        except ValueError:
            return None
    return None
