# CardioAI API (FastAPI)

Deterministic clinical engines + mock multi-agent orchestrator.
**No LLM or external network calls are required** — everything runs locally on the JSON knowledge base in `data/seed/`.

## Run

```bash
cd apps/api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- Swagger UI: `http://localhost:8000/docs`
- Health: `GET /api/v1/health`
- Seed reload: `POST /api/v1/admin/seed` (dev only)

## Tests

```bash
cd apps/api && pytest
```

## Safety principles baked into the code

1. **Calculators are deterministic** — no language model computes a score or a dose.
2. **Every response carries a disclaimer + evidence list + confidence**.
3. **Rule-based triage can only escalate** (call emergency services), never reassure.
4. **Mock LLM is explicitly labelled** `engine: "mock"` in every agent response.
