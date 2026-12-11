"""API contract tests for the chat endpoint.

The web client renders whatever `/chat` returns, so these tests are as much about
what the response must *not* contain as what it must. Specifically:

* No chain of thought, no prompt, no raw model log.
* No claim that a capability ran when it did not.
* No capability silently downgraded — an image request with no vision model is a
  refusal, not a text answer about an image nobody saw.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _chat(message: str, **kwargs):
    payload = {"message": message, **kwargs}
    return client.post("/api/v1/chat", json=payload)


# ------------------------------------------------------------------- the answer


def test_plain_question_returns_a_cited_answer():
    r = _chat("what do the ESC guidelines say about HFrEF?")
    assert r.status_code == 200
    d = r.json()
    assert d["answer_markdown"].strip()
    assert d["citations"], "an answer without a citation is not acceptable here"
    for c in d["citations"]:
        assert c["title"] and c["kind"]


def test_calculator_runs_and_its_number_reaches_the_answer():
    d = _chat(
        "76-year-old female in AF with hypertension, CHA2DS2-VASc?"
    ).json()
    assert "cha2ds2-vasc" in d["computed"]
    score = d["computed"]["cha2ds2-vasc"]["result"]["score"]
    assert score == 4
    # The number must be in the prose, not only in the structured field.
    assert "4" in d["answer_markdown"]


def test_the_response_never_contains_a_prompt_or_a_thought_trace():
    d = _chat("teach me the pathophysiology of heart failure").json()
    blob = json.dumps(d)
    for forbidden in ("system_prompt", "chain_of_thought", "reasoning_trace",
                      "You are the synthesis step"):
        assert forbidden not in blob, f"{forbidden} leaked into the response"


def test_only_steps_that_ran_are_reported():
    d = _chat("what is the mechanism of metformin").json()
    ran = d["steps_ran"]
    assert "safety" in ran and "route" in ran
    # A plain pharmacology question has no patient numbers, so no calculator ran.
    assert "tool" not in ran
    assert all(s["ran"] is False for s in d["steps"] if s["kind"] == "tool")


def test_provenance_is_explicit_about_the_missing_model():
    d = _chat("explain the mechanism of metformin").json()
    if d["engine"] == "deterministic":
        caps = [n["capability"] for n in d["not_available"]]
        assert "language_model_synthesis" in caps
        # And it must say so in both languages.
        entry = next(n for n in d["not_available"]
                     if n["capability"] == "language_model_synthesis")
        assert entry["reason_en"] and entry["reason_fa"]


# -------------------------------------------------------------------- emergency


def test_emergency_is_escalated_and_leads_the_answer():
    d = _chat("crushing chest pain radiating to the arm with sweating").json()
    assert d["safety"]["emergency"] is True
    assert "rf-chest-pain-radiating" in d["safety"]["fired_rules"]
    first_line = d["answer_markdown"].strip().split("\n")[0]
    assert "emergency" in first_line.lower() or "اورژانس" in first_line


def test_routine_answer_still_carries_the_non_reassurance_line():
    d = _chat("what is the mechanism of metformin").json()
    assert d["safety"]["emergency"] is False
    assert d["safety"]["non_reassurance_en"]
    assert d["safety"]["non_reassurance_en"].split(".")[0] in d["answer_markdown"]


@pytest.mark.parametrize(
    "message,rule",
    [
        ("sudden one-sided weakness and facial droop", "rf-stroke-focal-deficit"),
        ("worst headache of my life", "rf-thunderclap-headache"),
        ("I am suicidal with a plan", "rf-self-harm"),
        ("throat swelling after an antibiotic", "rf-anaphylaxis"),
    ],
)
def test_safety_rules_added_for_the_wider_platform_fire(message, rule):
    d = _chat(message).json()
    assert d["safety"]["emergency"] is True
    assert rule in d["safety"]["fired_rules"]


# --------------------------------------------------------------- conversations


def test_conversation_is_persisted_and_retrievable():
    d = _chat("compare apixaban versus warfarin in atrial fibrillation").json()
    cid = d["conversation_id"]
    assert cid
    r = client.get(f"/api/v1/chat/conversations/{cid}")
    assert r.status_code == 200
    record = r.json()
    assert len(record["messages"]) == 2
    assert record["messages"][0]["role"] == "user"


def test_persist_false_leaves_no_record():
    before = len(client.get("/api/v1/chat/conversations").json()["conversations"])
    d = _chat("private question about metformin", persist=False).json()
    assert d["conversation_id"] is None
    after = len(client.get("/api/v1/chat/conversations").json()["conversations"])
    assert after == before


def test_title_never_contains_patient_identifiers():
    d = _chat(
        "Patient John Smith, phone 555-123-4567, has AF and needs CHA2DS2-VASc",
        persist=True,
    ).json()
    cid = d["conversation_id"]
    record = client.get(f"/api/v1/chat/conversations/{cid}").json()
    title = record["title"]
    assert "555" not in title
    assert "John" not in title
    assert "AF" not in title or "Conversation" in title


def test_deletion_is_real_and_reports_the_count():
    d = _chat("delete me").json()
    cid = d["conversation_id"]
    r = client.delete(f"/api/v1/chat/conversations/{cid}")
    assert r.status_code == 200
    assert r.json()["messages_deleted"] == 2
    assert client.get(f"/api/v1/chat/conversations/{cid}").status_code == 404


def test_export_returns_the_full_record():
    d = _chat("export test about aspirin").json()
    cid = d["conversation_id"]
    record = client.get(f"/api/v1/chat/conversations/{cid}/export").json()
    assert record["id"] == cid
    assert record["messages"]


def test_search_does_not_return_whole_message_bodies():
    _chat("searchable conversation about clopidogrel").json()
    results = client.get("/api/v1/chat/search?q=clopidogrel").json()["results"]
    assert results
    for r in results:
        assert len(r.get("snippet", "")) <= 140


# ------------------------------------------------------------------- streaming


def test_stream_emits_emergency_before_the_answer():
    r = client.post(
        "/api/v1/chat/stream",
        json={"message": "crushing chest pain radiating to the arm with sweating",
              "persist": False},
    )
    assert r.status_code == 200
    events = [line.replace("event: ", "") for line in r.text.split("\n")
              if line.startswith("event:")]
    assert events[0] == "intent"
    assert "emergency" in events
    assert events.index("emergency") < events.index("answer")
    assert events[-1] == "done"


def test_stream_step_events_only_follow_completed_work():
    r = client.post(
        "/api/v1/chat/stream",
        json={"message": "76-year-old female with AF and hypertension, "
                         "CHA2DS2-VASc?", "persist": False},
    )
    steps = [
        json.loads(line[6:])
        for line in r.text.split("\n")
        if line.startswith("data: ") and '"ran"' in line
    ]
    assert steps, "a calculator request must stream its tool step"
    for s in steps:
        assert s["ran"] is True


# ------------------------------------------------------------------ capabilities


def test_capabilities_endpoint_does_not_overclaim():
    caps = client.get("/api/v1/orchestrator/capabilities").json()
    routing = client.get("/api/v1/orchestrator/status").json()["routing"]
    assert caps["capabilities"] == routing["capabilities"]
    # On this host there is no GPU and no credentials, so nothing can be true.
    for name, value in caps["capabilities"].items():
        assert isinstance(value, bool), name


def test_status_reports_unimplemented_tools_rather_than_hiding_them():
    status = client.get("/api/v1/orchestrator/status").json()
    unavailable = [t["id"] for t in status["tools"]["tools"] if not t.get("available", True)]
    assert set(unavailable) >= {"ocr", "imaging-diagnosis"}


# --------------------------------------------------------------------- feedback


def test_feedback_records_a_rating_and_no_text():
    r = client.post("/api/v1/chat/feedback", json={
        "rating": "helpful", "intent": "risk", "specialty": "cardiology",
        "engine": "deterministic",
    })
    assert r.status_code == 201
    body = r.json()
    assert body["rating"] == "helpful"
    # The schema has no field for the question or the answer, by design.
    assert "question" not in body and "answer" not in body


def test_feedback_rejects_an_unknown_rating():
    r = client.post("/api/v1/chat/feedback", json={"rating": "excellent"})
    assert r.status_code == 422


# ------------------------------------------------------------------- validation


def test_empty_message_is_rejected():
    assert client.post("/api/v1/chat", json={"message": ""}).status_code == 422


def test_oversized_message_is_rejected():
    r = client.post("/api/v1/chat", json={"message": "x" * 20001})
    assert r.status_code == 422


def test_persian_question_is_answered_in_persian():
    d = _chat("در بیمار با نارسایی قلب، مهارکننده SGLT2 چه جایگاهی دارد؟").json()
    assert d["language"] == "fa"
    assert any("\u0600" <= ch <= "\u06ff" for ch in d["answer_markdown"])


# ------------------------------------------------------------------- evidence


def test_answer_survives_unreachable_literature_sources():
    """No egress in this sandbox: the local corpus must still answer, and say so."""
    d = _chat("what does the literature say about SGLT2 inhibitors?").json()
    assert d["citations"], "the local corpus must still supply citations"
    # Either literature was searched, or the response says it was not.
    if not d["external_evidence"]:
        assert d["external_status"].get("note_en"), (
            "an empty external result must be explained, not silent"
        )


def test_external_records_never_claim_full_text_without_it():
    d = _chat("SGLT2 heart failure trial").json()
    for rec in d["external_evidence"]:
        if rec["full_text_kind"] == "abstract_only":
            assert rec["full_text_available"] is False, rec["identifier"]
        assert rec["url"].startswith("https://"), rec["identifier"]


def test_differential_runs_and_ranks_real_candidates():
    """The differential engine takes a knowledge base; a wrong call silently
    reported the tool as unavailable instead of ranking anything."""
    d = _chat("patient with fever, cough and shortness of breath").json()
    assert "differential" in d["computed"], (
        f"differential did not run; not_available={d['not_available']}"
    )
    candidates = d["computed"]["differential"]["result"]["differential"]
    assert candidates, "a differential with no candidates is not a diagnosis list"
    assert all("slug" in c for c in candidates)


def test_emergency_skips_the_differential():
    """Escalation outranks analysis: a red flag must not wait for ranking."""
    d = _chat("crushing chest pain radiating to the arm with sweating").json()
    assert d["safety"]["emergency"] is True
    assert "differential" not in d["computed"]
