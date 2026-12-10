# CardioAI — AI architecture and capability disclosure

This document states exactly what runs in this deployment, what does not, and
why. It exists because a medical tool that overstates its own capabilities is
more dangerous than one with a smaller honest scope.

Last updated for commit `d2f20a7`.

---

## 1. What actually runs

| Layer | Implementation | Real? |
|---|---|---|
| Retrieval | BM25 over 246 passages built from `data/seed/*.json` | **Yes** — scores, ranks, cites |
| Bilingual matching | Persian-aware tokeniser + curated medical lexicon | **Yes** — same query works in both languages |
| Grounding guard | Returns **nothing** when no original query term appears in any passage | **Yes** — tested |
| Clinical QA | `app/ai/brain.py` | **Yes**, in one of two modes (see §2) |
| Emergency triage | `engines/triage.py` rules, fed by a bilingual phrase→symptom lexicon | **Yes** — deterministic, LLM-independent |
| Lab interpretation | 29 analytes, unit conversion, sex-specific ranges, 6 patterns | **Yes** |
| ECG image | Quality gate + grid calibration + layout geometry | **Partial** — see §3 |
| ECG intervals | `engines/ecg.py` rule engine on measured values | **Yes** |
| Drug interactions | 111 curated pairs, 4 severities | **Yes** — dataset-driven |
| Prescription | `engines/prescription.py` | **Yes** — always `draft`, requires signature |

## 2. The two answer modes

**`engine = "llm"`** — only when `CARDIOAI_LLM_API_KEY` is set and a provider
answers. Retrieval supplies the sources; the model is instructed to use *only*
those sources and to cite them as `[S1]`, `[S2]`. The provider and model name are
returned in the response.

**`engine = "deterministic"`** — the default, and what runs on the current
deployment. The answer is assembled **from the retrieved passages themselves**.
No model writes prose. The user sees the source excerpts, numbered, with links.
This is not a stub: it is a cited, auditable answer with a deliberately smaller
claim.

`fallback_reason` always says which case applied (`no_provider_configured`,
`no_retrieved_sources`, or the provider's error).

### Provider configuration

```bash
CARDIOAI_LLM_ENGINE=openai
CARDIOAI_LLM_BASE_URL=https://api.openai.com/v1   # or any compatible endpoint
CARDIOAI_LLM_API_KEY=...                          # server-side only
CARDIOAI_LLM_MODEL=gpt-4o-mini
# Optional ordered fallbacks (JSON):
CARDIOAI_LLM_FALLBACKS=[{"name":"backup","base_url":"...","api_key":"...","model":"..."}]
```

The key is read by the FastAPI process and never sent to the browser.
`GET /api/v1/ai/status` reports whether a key is present but never returns it.

## 3. What is deliberately **not** implemented

Each of these is a place where a fake implementation would look impressive and
be unsafe. They are declared, not simulated.

| Claimed capability | Why it is absent | What the code does instead |
|---|---|---|
| Read rhythm/ischaemia from an ECG **image** | Needs a validated image classifier trained on labelled ECGs. None is deployed. | Measures image quality, calibrates the grid, states layout; hands clinical analysis to the manual editor. |
| Echo image/measurement **automation** | Needs view recognition + segmentation + Doppler tracing. | Manual measurement entry + a comparison table over time. |
| Verbatim textbook content | Braunwald/Hurst are copyrighted. | Citations point to guidelines and to the project's own reviewed corpus; user-uploaded licensed documents can be added (see §5). |
| Validated ML risk prediction | Needs a model trained on a representative cohort, with calibration and external validation. | Guideline-native scores (CHA₂DS₂-VASc, HAS-BLED, HEART, GRACE, TIMI, H₂FPEF) with their published ranges and limitations. |
| OCR of scanned lab reports | No OCR engine is bundled. | PDF **text-layer** parsing works; scans return `needs_ocr: true` rather than guessed numbers. |
| 3D patient-specific mesh | Needs a licensed anatomical mesh + expert review. | Stylised educational model, explicitly labelled as such. |

## 4. Safety architecture

1. **Emergency detection never depends on an LLM.** It is a rule engine, so it
   works when the network, the key or the provider is down.
2. **Abstention over speculation.** Out-of-domain questions return zero sources
   and an explicit "no source found" state. Tested in `test_rag.py` and
   `test_intelligence.py`.
3. **Confidence is typed.** `retrieval-coverage-uncalibrated` means "how well the
   corpus matched", not "how likely this is true". The UI says so.
4. **Provenance is always visible.** Engine, provider, source count, latency and
   fallback reason ship with every answer.
5. **Every clinical response carries a disclaimer** and `requires_clinician`.
6. **Uploads are processed in memory.** Only a SHA-256 digest reaches the audit
   log; the file is not persisted.

## 5. Bringing your own licensed references

You said you have authorised PDFs. The path is:

1. `POST /api/v1/labs/extract` already demonstrates text-layer PDF parsing.
2. To add documents to retrieval, drop them in `data/seed/` as a reviewed JSON
   file of passages (`{id, title, source, text}`) and extend `build_corpus()` in
   `app/ai/rag.py`. Each passage then becomes citable with its own `route`.
3. Do not commit copyrighted text to a public repository. Keep it out of Git
   (see `.gitignore`) and mount it as a deployment secret or private volume.

This is a documented integration point, not a working feature — implementing it
requires your files and a decision about where they are stored.

## 6. How to verify the claims yourself

```bash
# 111 → 133 python tests, including the grounding and emergency properties
cd apps/api && . .venv/bin/activate && python3 -m pytest tests

# disease → 3D coverage
node --test apps/web/lib/atlas.test.mjs

# ask the live API what it is running
curl -s https://cardioai-api.vercel.app/api/v1/ai/status | jq

# prove it abstains
curl -s -X POST https://cardioai-api.vercel.app/api/v1/ai/ask \
  -H 'content-type: application/json' \
  -d '{"question":"how to bake sourdough","lang":"en"}' | jq '.sources_used, .grounded'
```

## 7. Regulatory position

This is a decision-support and educational tool. It is not a medical device, has
not been cleared or approved by any regulator, and must not be used as the sole
basis for diagnosis or treatment. Before any clinical deployment it would
require: independent clinical validation, a quality-management system, post-market
surveillance, and — for the diagnostic endpoints — a device licence in the
relevant jurisdiction.
