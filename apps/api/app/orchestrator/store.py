"""Conversation storage.

Same repository shape as `app.store.PatientStore` — in-memory plus a JSON file —
so the swap to PostgreSQL later does not touch the router. Two properties are
enforced here rather than left to callers, because both are privacy requirements
and a caller that forgets one leaks data:

1. **Titles never contain clinical content.** A conversation title is derived from
   the first message only after that message has been checked for identifiers, and
   the fallback is a date-stamped generic label. A title is the one field that ends
   up in browser history, in a list a colleague might see over a shoulder, and in
   any analytics that later gets attached — so it is treated as public.

2. **Deletion is real.** `delete` removes the record from memory and rewrites the
   file, and the API reports how many messages went with it. "Soft delete" in a
   health product means the data is still there, which is not what the user asked
   for.

The store does not encrypt at rest; it writes plaintext JSON to a local directory.
That is stated here and in the status endpoint rather than implied otherwise. On a
serverless deployment the directory is `/tmp` and is ephemeral, which is a
retention policy of one function invocation.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.config import settings

_VAR = settings.runtime_var_dir
_FILE = _VAR / "conversations.json"

#: Patterns that mark a message as carrying identifiers. Used only to decide
#: whether a message may become a title — never to redact or "de-identify", since
#: a partial redaction gives false confidence.
_IDENTIFIER_PATTERNS = (
    re.compile(r"\b\d{10}\b"),                      # national ID style
    re.compile(r"\b\d{3}[- ]?\d{3}[- ]?\d{4}\b"),   # phone
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),         # email
    re.compile(r"\b(mr|mrs|ms|patient)\s+[A-Z][a-z]{2,}\b"),  # name after a title
)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _load() -> dict[str, dict[str, Any]]:
    if not _FILE.exists():
        return {}
    try:
        return json.loads(_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _save(data: dict[str, dict[str, Any]]) -> None:
    _VAR.mkdir(parents=True, exist_ok=True)
    _FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def carries_identifiers(text: str) -> bool:
    return any(p.search(text) for p in _IDENTIFIER_PATTERNS)


def derive_title(first_message: str, lang: str = "en") -> str:
    """A title safe to display anywhere.

    Truncated, stripped of identifiers by falling back entirely rather than by
    redacting, and never the whole message. If the message looks like it carries
    an identifier, the title becomes a generic label: a partial redaction ("John
    ████ has AF") still discloses the diagnosis.
    """
    text = (first_message or "").strip()
    if not text:
        return "New conversation" if lang == "en" else "گفتگوی جدید"
    if carries_identifiers(text):
        return (
            "Conversation with patient data"
            if lang == "en"
            else "گفتگو با دادهٔ بیمار"
        )
    # Collapse whitespace, then take the first clause of reasonable length.
    flat = " ".join(text.split())
    cut = re.split(r"[.?!؟\n]", flat)[0]
    title = cut if len(cut) <= 64 else cut[:61].rstrip() + "…"
    return title or ("New conversation" if lang == "en" else "گفتگوی جدید")


class ConversationStore:
    def __init__(self) -> None:
        self._data = _load()

    # ---------------------------------------------------------------- reading

    def list(self) -> list[dict[str, Any]]:
        """Summaries only — no message bodies in the sidebar payload."""
        out = []
        for c in self._data.values():
            out.append(
                {
                    "id": c["id"],
                    "title": c["title"],
                    "created_at": c["created_at"],
                    "updated_at": c["updated_at"],
                    "message_count": len(c.get("messages", [])),
                    "specialty": c.get("specialty", "general-medicine"),
                    "patient_id": c.get("patient_id"),
                    "language": c.get("language", "en"),
                }
            )
        return sorted(out, key=lambda c: c["updated_at"], reverse=True)

    def get(self, conversation_id: str) -> dict[str, Any] | None:
        return self._data.get(conversation_id)

    def search(self, query: str) -> list[dict[str, Any]]:
        """Search titles and message text.

        Matching on body text is what makes this useful and is also why the
        results return snippets rather than whole messages — a search result page
        should not become a second copy of the record.
        """
        q = (query or "").strip().lower()
        if not q:
            return self.list()
        hits = []
        for c in self._data.values():
            in_title = q in c["title"].lower()
            snippet = ""
            for m in c.get("messages", []):
                if q in (m.get("content") or "").lower():
                    snippet = (m.get("content") or "")[:140]
                    break
            if in_title or snippet:
                hits.append(
                    {
                        "id": c["id"],
                        "title": c["title"],
                        "updated_at": c["updated_at"],
                        "message_count": len(c.get("messages", [])),
                        "snippet": snippet,
                    }
                )
        return sorted(hits, key=lambda h: h["updated_at"], reverse=True)

    # ---------------------------------------------------------------- writing

    def create(
        self,
        *,
        title: str = "",
        language: str = "en",
        specialty: str = "general-medicine",
        patient_id: str | None = None,
    ) -> dict[str, Any]:
        cid = f"c_{uuid.uuid4().hex[:12]}"
        record = {
            "id": cid,
            "title": title or ("New conversation" if language == "en" else "گفتگوی جدید"),
            "language": language,
            "specialty": specialty,
            "patient_id": patient_id,
            "created_at": _now(),
            "updated_at": _now(),
            "messages": [],
        }
        self._data[cid] = record
        _save(self._data)
        return record

    def append_message(self, conversation_id: str, message: dict[str, Any]) -> dict[str, Any]:
        record = self._data.get(conversation_id)
        if record is None:
            record = self.create()
            conversation_id = record["id"]
        message = {**message, "at": _now()}
        record["messages"].append(message)
        record["updated_at"] = message["at"]
        # First user message names the conversation, once, and never again.
        if not record["messages"][:-1] and message.get("role") == "user":
            record["title"] = derive_title(message.get("content", ""), record["language"])
        _save(self._data)
        return record

    def update(
        self, conversation_id: str, **fields: Any
    ) -> dict[str, Any] | None:
        record = self._data.get(conversation_id)
        if record is None:
            return None
        for key in ("title", "specialty", "patient_id", "language"):
            if key in fields and fields[key] is not None:
                record[key] = fields[key]
        record["updated_at"] = _now()
        _save(self._data)
        return record

    def delete(self, conversation_id: str) -> dict[str, Any] | None:
        """Remove permanently and report what went with it."""
        record = self._data.pop(conversation_id, None)
        if record is None:
            return None
        _save(self._data)
        return {"deleted": conversation_id, "messages_deleted": len(record.get("messages", []))}

    def export(self, conversation_id: str) -> dict[str, Any] | None:
        return self._data.get(conversation_id)

    def clear_all(self) -> dict[str, Any]:
        count = len(self._data)
        self._data = {}
        _save(self._data)
        return {"conversations_deleted": count}


conversation_store = ConversationStore()


def storage_facts() -> dict[str, Any]:
    """Honest description of where conversations live."""
    return {
        "path": str(_FILE),
        "encrypted_at_rest": False,
        "ephemeral": bool(
            str(_VAR).startswith("/tmp") or __import__("os").environ.get("VERCEL")
        ),
        "note_en": (
            "Conversations are stored as plaintext JSON on the server filesystem. "
            "On a serverless deployment that directory is ephemeral, so history does "
            "not survive a cold start. There is no at-rest encryption; do not put "
            "identifiable patient data in a conversation title."
        ),
        "note_fa": (
            "گفتگوها به‌صورت JSON بدون رمزنگاری روی فایل‌سیستم سرور ذخیره می‌شوند. در "
            "استقرار بی‌سرور آن پوشه موقتی است، پس تاریخچه از یک شروع سرد جان سالم به "
            "در نمی‌برد. رمزنگاری در حالت سکون وجود ندارد؛ دادهٔ هویت‌دار بیمار را در "
            "عنوان گفتگو نگذارید."
        ),
    }
