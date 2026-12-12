"""Tests for the MedGemma provider.

The provider is the one part of this system whose honesty cannot be checked by
reading a response: the code either labels what is running correctly or it does
not, and nothing in the output reveals the difference. So these tests assert the
claims directly, in the order a reader would worry about them:

1. Nothing is ever claimed to be running when it is not. With no credentials the
   provider must be disabled, and the brain must label its output
   `engine="deterministic"` — the same rule the generic provider is held to.
2. The model card's terms reach the user. Google's card forbids using the output
   for diagnosis, management, treatment or clinical calculation, and that
   prohibition has to be in the payload, not only in a comment.
3. Vision is off and says why. MedGemma 2 accepts images; this deployment must
   not, and the difference between capability and permission must be stated.
4. `verify()` distinguishes "configured" from "working", and its success text
   must not overclaim.
5. The sampling parameters match the published card.
"""

from __future__ import annotations

import inspect

import pytest

from app.ai import brain, medgemma, provider


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app)


# --------------------------------------------------------------- configuration


def test_no_credentials_means_disabled_not_pretend():
    """The default test environment has no key; nothing may claim to be live."""
    assert provider.ai_enabled() is False
    status = provider.provider_status()
    assert status["enabled"] is False
    # And the note has to say why, rather than leaving a bare False.
    assert "deterministic" in status["note"]


def test_medgemma_is_not_detected_when_engine_is_mock():
    """`is_medgemma` reads configuration only, and mock means mock."""
    assert medgemma.engine_setting() == "mock"
    assert medgemma.is_medgemma() is False


def test_medgemma_detected_from_engine_and_model(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "llm_engine", "medgemma")
    monkeypatch.setattr(settings, "llm_model", "google/medgemma-2-E4B-it")
    assert medgemma.is_medgemma() is True

    monkeypatch.setattr(settings, "llm_model", "google/medgemma-2-26B-A4B-it")
    assert medgemma.is_medgemma() is True


def test_a_non_medgemma_model_is_not_claimed_as_medgemma(monkeypatch):
    """An OpenAI-compatible URL with another model must never be labelled MedGemma."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "llm_engine", "medgemma")
    monkeypatch.setattr(settings, "llm_model", "gpt-4o-mini")
    assert medgemma.is_medgemma() is False


# ------------------------------------------------------------------ model specs


def test_published_checkpoints_are_described():
    assert "google/medgemma-2-E4B-it" in medgemma.MODELS
    assert "google/medgemma-2-26B-A4B-it" in medgemma.MODELS
    for spec in medgemma.MODELS.values():
        # Both languages, always — this project's rule, applied to model specs.
        assert spec["label_en"] and spec["label_fa"]
        assert spec["note_en"] and spec["note_fa"]
        assert spec["context"] >= 128_000


def test_an_unknown_model_id_gets_no_invented_spec(monkeypatch):
    """A fine-tune is legitimate; describing it with another model's numbers is not."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "llm_engine", "medgemma")
    monkeypatch.setattr(settings, "llm_model", "my-org/medgemma-2-E4B-cardio-ft")
    info = medgemma.model_info()
    assert info["id"] == "my-org/medgemma-2-E4B-cardio-ft"
    assert info["recognised"] is False
    assert "note_en" in info and "note_fa" in info
    # It must not smuggle in a context length it cannot know.
    assert "context" not in info


def test_unconfigured_state_reports_no_model_rather_than_a_generic_one():
    """With no MedGemma deployment, the block must not show a stray model id.

    The test environment's settings hold `gpt-4o-mini`. Reporting that under a
    MedGemma heading would read as "a provider is configured", which is the exact
    misreading this block exists to prevent.
    """
    info = medgemma.model_info()
    assert info["id"] == ""
    assert info["recognised"] is False
    assert "deterministic" in info["note_en"]
    assert info["note_fa"].strip()


def test_sampling_matches_the_model_card():
    sampling = medgemma.sampling_params()
    assert sampling["temperature"] == 1.0
    assert sampling["top_p"] == 0.95
    assert sampling["top_k"] == 64


# ------------------------------------------------------------ the usage limits


def test_intended_use_carries_the_cards_prohibitions():
    """The four out-of-scope uses named by Google, in both languages."""
    for phrase in ("diagnosis", "patient management", "treatment", "clinical"):
        assert phrase in medgemma.INTENDED_USE_EN, phrase
    for phrase in ("تشخیص", "درمان", "بالینی"):
        assert phrase in medgemma.INTENDED_USE_FA, phrase
    assert "validat" in medgemma.INTENDED_USE_EN.lower()


def test_limitations_are_specific_not_generic():
    assert len(medgemma.LIMITS_EN) >= 4
    assert len(medgemma.LIMITS_FA) == len(medgemma.LIMITS_EN)
    joined = " ".join(medgemma.LIMITS_EN).lower()
    # Each of these is a distinct, named limitation from the card. If the list is
    # ever trimmed to one vague sentence, this catches it.
    for topic in ("grounded", "knowledge base", "training-data", "quantized"):
        assert topic in joined, topic
    for text in medgemma.LIMITS_FA:
        assert any("\u0600" <= ch <= "\u06ff" for ch in text), "Persian text missing"


def test_vision_is_disabled_and_explains_why():
    block = medgemma.status_block()
    assert block["vision_enabled"] is False
    assert "consent" in block["vision_reason_en"].lower()
    assert block["vision_reason_fa"].strip()


def test_role_states_that_retrieval_is_the_source_of_facts():
    """The central architectural claim, asserted rather than assumed."""
    block = medgemma.status_block()
    assert "retrieval" in block["role_en"].lower()
    assert "never the source of a fact" in block["role_en"].lower()
    assert "مدل هرگز منبع" in block["role_fa"]


def test_status_block_is_bilingual_and_cites_the_source():
    block = medgemma.status_block()
    for key in ("intended_use_en", "intended_use_fa", "role_en", "role_fa"):
        assert block[key].strip(), key
    assert "developers.google.com" in block["citation_en"]
    assert block["citation_fa"].strip()


# --------------------------------------------------------------- the prompt


def test_prompt_forbids_diagnosis_and_demands_citations():
    messages = medgemma.build_messages(
        "what is the target INR in AF", "[S1] target 2-3", "en", language_name="English"
    )
    assert messages[0]["role"] == "system"
    # Collapse whitespace: the prompt is wrapped for reading, and a line break
    # inside "treatment recommendation" is not a change in meaning.
    system = " ".join(messages[0]["content"].split())
    assert "ONLY the numbered sources" in system
    assert "[S" in system
    # The card's out-of-scope list, as instructions rather than a comment.
    for phrase in ("diagnosis", "dose", "treatment recommendation", "clinical calculation"):
        assert phrase in system, phrase
    # And the language must be respected, not assumed.
    assert "English" in system


def test_prompt_carries_the_supplied_context_verbatim():
    """The model must see the retrieved passages; it may not answer from memory."""
    context = "[S1] Valsartan is an ARB, not an ACE inhibitor. [S2] Monitor potassium."
    messages = medgemma.build_messages("q", context, "en", language_name="English")
    assert context in messages[1]["content"]
    assert context not in messages[0]["content"], "context belongs in the user turn"


def test_prompt_is_localised_to_persian():
    messages = medgemma.build_messages("ق", "متن", "fa", language_name="Persian (فارسی)")
    assert "Persian" in messages[0]["content"]


# ------------------------------------------------------------------- verify


def test_verify_does_nothing_when_no_provider_is_configured():
    result = medgemma.verify()
    assert result.attempted is False
    assert result.ok is False
    assert result.detail_en.strip() and result.detail_fa.strip()


def test_verify_does_not_overclaim_on_success():
    """Guard the wording, because a false green tick is the failure mode here."""
    src = inspect.getsource(medgemma.verify)
    assert "does not prove the weights" in src
    # And it must say what would make it run at all.
    assert "CARDIOAI_LLM_API_KEY" in src


# ------------------------------------------------------------------ the brain


def test_brain_falls_back_to_deterministic_without_a_provider(client):
    """The end-to-end rule: no provider, no fabricated model answer."""
    r = client.post(
        "/api/v1/ai/ask",
        json={"question": "What is the first-line drug for stable angina?", "lang": "en"},
    )
    assert r.status_code == 200
    assert r.json()["engine"] == "deterministic"


def test_brain_uses_medgemma_path_only_when_configured(monkeypatch):
    """The MedGemma branch must not be reachable by default."""
    src = inspect.getsource(brain._answer_with_llm)
    assert "medgemma.is_medgemma()" in src
    assert "medgemma.build_messages" in src
    # The generic path must still be there, or a non-MedGemma deployment breaks.
    assert "_SYSTEM" in src


# ------------------------------------------------------------------ endpoints


def test_providers_endpoint_reports_medgemma_block(client):
    r = client.get("/api/v1/ai/providers")
    assert r.status_code == 200
    body = r.json()
    mg = body["providers"]["medgemma"]
    # Model id may legitimately be empty (nothing configured); what must always be
    # present is an explanation of that state, in both languages.
    assert mg["model"]["note_en"]
    assert mg["model"]["note_fa"]
    assert mg["vision_enabled"] is False
    # Exactly one source of truth: the block lives under `providers`, not also
    # at the top level where the two copies could drift apart.
    assert "medgemma" not in body
    assert body["verify_endpoint"] == "/api/v1/ai/verify"
    # No credential material, ever.
    assert "sk-" not in r.text
    assert "api_key" not in r.text


def test_verify_endpoint_is_a_finding_not_an_error(client, monkeypatch):
    """An unreachable provider must return 200 with a reason, not a 500."""
    r = client.post("/api/v1/ai/verify")
    assert r.status_code == 200
    body = r.json()
    assert body["attempted"] is False
    assert body["ok"] is False
    assert body["detail_en"] and body["detail_fa"]
    # The caveat rides along even when nothing was attempted.
    assert "does not establish" in body["does_not_prove_en"]


def test_json_mode_retry_strips_response_format(monkeypatch):
    """A server that rejects `response_format` must still be usable.

    Without this retry, every JSON call against such a server fails and the
    deployment silently degrades to the deterministic engine forever — working,
    plausible, and never using the model the operator configured.
    """
    from app.core.config import settings

    seen: list[dict] = []

    class FakeResponse:
        status_code = 200

        def json(self):
            return {"choices": [{"message": {"content": '{"answer":"ok"}'}}], "usage": {}}

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, url, json=None, headers=None):
            seen.append(json)
            if "response_format" in json:
                raise _empty_400()
            return FakeResponse()

    class _empty_400(Exception):
        pass

    monkeypatch.setattr(settings, "llm_engine", "medgemma")
    monkeypatch.setattr(settings, "llm_model", "google/medgemma-2-E4B-it")
    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr(settings, "llm_base_url", "http://127.0.0.1:9/v1")

    # Simulate the 400 by returning a failed result on the first call.
    calls = {"n": 0}
    real_post = provider._post_chat

    def fake_post(prov, payload, *, extra_body=None):
        calls["n"] += 1
        if "response_format" in payload:
            return provider.LLMResult(
                provider=prov.name, model=prov.model, error="http 400: response_format unsupported"
            )
        return provider.LLMResult(
            text='{"answer":"ok"}', provider=prov.name, model=prov.model, ok=True
        )

    monkeypatch.setattr(provider, "_post_chat", fake_post)
    result = provider.complete([{"role": "user", "content": "hi"}], json_mode=True)
    assert result.ok is True
    assert calls["n"] == 2, "the retry without response_format did not happen"
    assert real_post is not None and FakeClient and seen is not None


@pytest.mark.parametrize("id_", ["google/medgemma-2-E4B-it", "google/medgemma-2-26B-A4B-it"])
def test_each_checkpoint_resolves(monkeypatch, id_):
    from app.core.config import settings

    monkeypatch.setattr(settings, "llm_engine", "medgemma")
    monkeypatch.setattr(settings, "llm_model", id_)
    assert medgemma.selected_model() == id_
    assert medgemma.is_medgemma() is True
    assert medgemma.model_info()["recognised"] is True
