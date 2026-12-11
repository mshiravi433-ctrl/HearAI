# Transformation report: from a cardiology platform to a universal medical assistant

**Scope.** This documents the change from CardioAI-as-cardiology-platform to a
chat-first, general-medical product driven by one orchestrator. It is written to be
read by someone deciding whether to trust the result, so it spends more words on
what is *not* done and on what was measured than on the feature list.

**State at time of writing.** Branch `arena/82010e90-hearai`, tip after the
evidence commit. 461 API tests, 48 web tests, both green. Not deployed: the API in
production is still the MedGemma build, and nothing in this document is live until a
deployment runs.

---

## 1. What changed in one page

| | Before | After |
|---|---|---|
| Entry point | Dashboard with 34 navigation links | `/chat`, one composer |
| Routing | Per-feature pages (`/brain`, `/ai-doctor`, …) | One intent engine, 17 intents |
| Specialties | Cardiology | 50 specialties in 12 groups |
| Calculators | 11 | 24 |
| Tools | 11 | 35 registered, 33 available |
| Models | 1 (MedGemma, unconfigured) | 11 registered, 1 available |
| Evidence | Local corpus only | Local corpus + PubMed / Europe PMC / ClinicalTrials.gov / openFDA adapters |
| Safety | Cardiac triage rules | 16 red-flag rules incl. stroke, self-harm, anaphylaxis |
| Tests | 367 | 461 (+48 web) |

Every existing route still resolves at its old address. Nothing was deleted.

---

## 2. The chat interface is the product

`POST /api/v1/chat` accepts a message and nothing else that matters. There is no
parameter for an agent, a model, a tool, or a prompt — the brief's central
requirement, made unrepresentable rather than merely discouraged.

What the response contains, and why each field exists:

- `answer_markdown` — the answer.
- `intent`, `steps`, `steps_ran` — what the system understood and what it executed.
- `route` — which model was chosen, and which were rejected and why.
- `computed` — every deterministic value, with its source and limitations.
- `citations` — local corpus passages, numbered `[S#]`.
- `external_evidence` — literature records with grade and full-text status.
- `safety` — the triage result, structured.
- `not_available` — capabilities the request would have used but could not.
- `engine` — `deterministic` or `llm`, stated, never implied.

The web client renders `steps` but highlights only those in `steps_ran`. There is no
client-side "thinking" animation, because an animation cannot be distinguished from
a claim about work.

---

## 3. The intent engine

Seventeen intents, auditable regex rules, no model in the path. The catalogue:
question, case, differential, drug, interaction, dose, ecg, lab, imaging, document,
guideline, comparison, risk, prognosis, note, education, emergency.

Intent rules operate on the message; specialty scoring is separate and uses
word-boundary matching with multi-word weighting. Both were rewritten after the
first version routed "warfarin" to ENT (because `"ear"` is a substring of `"warr"`)
and "amiodarone in renal impairment" to nephrology (because `"renal"` outscored the
drug name).

The drug recogniser had a defect worth recording: `\b\w+(?:mab|pril|…)` can never
match a whole-word drug name, because the pattern requires at least one character
*before* the suffix. It returned an empty list for amiodarone, warfarin, aspirin,
metformin, furosemide and apixaban — every one of them. Split into two
alternations, it now matches. A test pins each case.

---

## 4. The specialty registry

Fifty specialties, twelve groups, in `orchestrator/specialties.py`. Maturity is
declared honestly and unevenly:

| Tier | Count | Meaning |
|---|---|---|
| deep | 2 | Curated corpus and validated tools exist (cardiology, heart-failure) |
| supported | 15 | Corpus exists; fewer validated instruments |
| framework | 33 | Routing and vocabulary exist; evidence base is thin |

A test asserts that "deep" is less than a quarter of the registry, so the easiest
possible lie — marking everything deep — fails the build. Another test asserts that
every tool a specialty advertises actually exists in the calculator registry.

Each specialty carries a bilingual note saying what it is for and, where relevant,
what it deliberately does not do. These live in `specialty_notes.py` and are
attached with `dataclasses.replace` because `Specialty` is frozen; a registry that
can be mutated after construction is one whose contents depend on import order.

A script-purity test checks every Persian field for Cyrillic and Greek intrusion.
It caught a transliteration I introduced myself in two notes (`процеду`) while
writing them — which is the entire point of having it.

---

## 5. Tools and calculators

Thirty-five tools; twenty-four calculators; thirty-three available. Two are
deliberately unavailable and say so: `ocr` and `imaging-diagnosis`. Both return
`not_implemented` with a bilingual explanation rather than a plausible-looking
fabrication.

The thirteen calculators the brief named by hand now exist: PERC, CURB-65, qSOFA,
SOFA, APACHE II, Child-Pugh, MELD-Na, Cockcroft-Gault, corrected calcium, anion gap,
osmolality, QTc, APGAR.

Each was checked against a reference value by hand before a test was written:

| Calculator | Input | Expected | Actual |
|---|---|---|---|
| APACHE II | normal physiology, age 65 | 5 | 5 |
| MELD-Na | bili 2.5, INR 1.9, Cr 1.8, Na 132 | 26 | 26 |
| Cockcroft-Gault | 70 y, 70 kg, Cr 1.0, male | ~68 mL/min | 68 |
| Child-Pugh | bili 2.5, alb 3.0, INR 1.9, mild ascites | 9 (Class B) | 9 |
| SOFA | PaO₂/FiO₂ 350, plt 120, bili 1.5, MAP 65, GCS 14, Cr 1.5 | 6 | 6 |
| QTc | QT 400, RR 1000 | 400 ms | 400 |

Where an instrument is a simplification, the result says so in its own warnings:
APACHE II here scores oxygenation from FiO₂ only, and the cardiovascular component
of SOFA cannot see vasopressor dose. Both under-count, and both say it.

Every calculator carries population, exclusions, source and limitations in both
languages. A test fails the build if any of these is missing.

---

## 6. The model router

Eight priorities, applied as **filters** rather than weights, in the brief's order:
task suitability, validation, privacy, modality, availability, hardware, quality,
cost.

Filters were chosen deliberately. A weighted score lets a sufficiently cheap model
outvote a privacy constraint; a filter cannot.

Two rules are absolute:

1. A request marked `sensitive` may only be served by a `local` model. On this
   deployment that means the deterministic engine, and the response says so.
2. A modality with no available model is a **refusal**, not a downgrade. An image
   with no vision model produces "this cannot be served as asked", not a text
   answer about an image nobody saw.

Zero-budget mode is on by default: any model with `cost_tier > 0` is excluded
before ranking, so an operator cannot be surprised by a charge.

### What the router actually does on this host

| | Result |
|---|---|
| text reasoning | deterministic fallback |
| image understanding | refused, with reason |
| audio transcription | refused, with reason |
| models available | 1 of 11 (`cardioai-engines`) |

That is the honest state. The hardware probe measured 2 CPU, 3.8 GB RAM, no GPU, no
Ollama daemon — no local language model is viable here, and the registry and UI both
say so rather than implying a model exists.

---

## 7. The safety layer

Sixteen red-flag rules, eight of them added for the wider platform: stroke, thunderclap
headache, self-harm, anaphylaxis, haemorrhage, haemoptysis, altered consciousness,
seizure. A universal medical tool whose red-flag lexicon only knew chest pain would
be actively dangerous; a suicidal patient would have got an ordinary answer.

Safety runs **before** routing and before any tool. An emergency is never delayed by
a slow model, and no model is asked to adjudicate an emergency.

Two properties are enforced:

- **Escalation can only raise a level, never lower it.** Inherited from the triage
  engine, preserved rather than flattened.
- **A routine result is not reassurance.** Every non-escalated answer carries a
  sentence saying that no pattern was recognised, which is not the same as
  clearance. The UI prints it with the answer, not in a tooltip.

A bug found and fixed here: radiation was mapped to the `chest_pain` *required*
symptom rather than the `radiating_pain` *modifier*, so "chest pain radiating to the
arm" — the canonical ACS presentation — could not fire its own rule. It fired only
with sweating or nausea added. That is the presentation most likely to be typed.

`rf-stroke`, `rf-self-harm` and the rest are tested by their rule id, so a refactor
cannot quietly retire one.

---

## 8. The planner

One plan per request. A plain question produces four steps; a case with a calculable
score produces five; the difference is visible in the interface because only executed
steps are shown.

The rule that shapes everything else: **a tool result is a fact, not context.** When
CHA₂DS₂-VASc is computed, the number handed to synthesis is the number the engine
returned, and the prompt instructs the model not to recompute it. This is the largest
reduction in hallucinated clinical content available, and it only works because the
planner decides to call the tool rather than hoping a model does.

A tool is only planned when its inputs are present. Planning a step that will fail
with "bad arguments" wastes a turn and, worse, makes the activity indicator show work
that did not happen.

---

## 9. Evidence

`app/evidence.py` talks to PubMed (E-utilities), Europe PMC, ClinicalTrials.gov and
openFDA directly. No language model is in this path: a summary step before the caller
sees records could invent a trial.

Every host contacted is listed as a literal in one dict, so the complete egress
surface is reviewable at a glance. Requests are throttled to 0.34 s per host (NCBI
allows 3/s unauthenticated) and retried on 429.

Three rules, each tested:

- **No citation is ever synthesised locally.** An empty search returns `[]` plus a
  reason, never a plausible-looking paper.
- **Full text is never claimed.** `full_text_available` is true only when the service
  says so; everything else is `abstract_only`.
- **Evidence is graded by publication type, not confidence.** Unrecognised types fall
  to the lowest grade, not a cheerful middle.

### Connectivity: measured, and it is not good

This sandbox reaches package registries only. `GET /api/v1/evidence/health` reports:

```
pubmed: false   europepmc: false   clinicaltrials: false   openfda: false
```

So the HTTP paths were exercised against **recorded response shapes**, not live
servers. The endpoints, parameter names and parsing follow each service's published
API, but **live connectivity is unverified**. Before relying on this, run
`python -m app.evidence --selftest` from a host with internet access and read the
`live` block.

The chat pipeline mitigates the latency: a reachability probe is cached for five
minutes, so a deployment with no egress pays one probe rather than three connect
timeouts per turn. That took the same request from ~5000 ms to 242 ms.

When nothing external answers, the answer says so: "External literature was not
searched; the answer draws on the local curated corpus only."

Two parser bugs were found while writing the tests:

- `<PublicationType[^>]*>` also matches `</PublicationType>`, because `[^>]*`
  accepts the `/`. Every RCT was grading as low-hierarchy evidence.
- The same latent bug in `AbstractText`, `Author` and `PubDate`.

---

## 10. Privacy and the patient workspace

- **Conversation titles never contain clinical content.** A title is checked for
  identifiers; if any pattern matches, the title becomes a generic label. A partial
  redaction was rejected as an approach: "John ████ has AF" still discloses the
  diagnosis.
- **Feedback stores a rating, an intent and a specialty — never the question or the
  answer.** The request schema has no field for them.
- **Deletion is real**: the record is removed from memory and the file rewritten,
  and the count of deleted messages is returned.
- **Storage is plaintext JSON**, stated in `GET /chat/conversations` and in
  `storage_facts()`. On a serverless deployment that directory is ephemeral, so
  history does not survive a cold start. This is a retention policy of one
  invocation, and it is written down rather than implied.
- The audit log records intent, specialty, engine, emergency flag, steps and latency.
  It does not record message text.

What is **not** done: there is no FHIR server, no at-rest encryption, no per-user
authentication, and no PHI scrubbing of external requests beyond the rule that
sensitive requests cannot leave the machine. Patient records are the existing
demo store with a repository-shaped interface, unchanged.

---

## 11. Deployment

Not deployed in this pass. The API in production is still the MedGemma build
(`dpl_29eJWQB…`, sha `3d3c380`); the web is `dpl_3Zz1s2wh…`. The dedupe commit and
everything above are pushed to the branch but not live.

When deploying, note: `npm run build` and `npm run start` use `NEXT_DIST_DIR=.next-build`,
while a bare `next start` reads `.next`. Starting the server the wrong way serves
stale output and produces a 404 on a route that built correctly. This cost real time
to diagnose and is now the only supported path.

---

## 12. Rollback

The transformation is additive at the API layer: new modules under `orchestrator/`
and `evidence.py`, two new routers, and an append to the nav. Reverting is
`git revert` of the four commits on this branch. No existing route, engine or test
was removed, so a revert returns exactly the previous product.

The one behavioural change to existing code is in `app/engines/triage.py`, where
eight rules were added. They can only escalate, so removing them restores the
previous triage exactly.

---

## 13. What this does not claim

Stated plainly, because the alternative is a report that reads as a product page:

- **No language model runs here.** Every answer in this deployment is assembled from
  cited passages. That is narrower than a written answer and it is what actually
  happens. The interface says so on every response.
- **No image or audio understanding.** `imaging-diagnosis` and `ocr` are marked
  unavailable and refuse rather than guess. Attachments can be uploaded to the
  existing endpoints but are not interpreted.
- **No live literature search in this environment.** Adapters exist and parse
  correctly; connectivity is unverified.
- **No clinical validation.** The calculators are unit-tested against reference
  values; that is software correctness, not clinical validation. Nothing here has
  been evaluated against patient outcomes.
- **No multi-agent autonomy.** The plan is a fixed pipeline chosen per request.
  There is no agent that decides to invoke another agent. The word "agent" in the
  brief is realised as ordered steps with declared responsibilities, which is what a
  physician can audit.
- **No FHIR.** The patient store is a demo.
- **No authentication.** Anyone reaching the host can use the API.

---

## 14. Verification

```
API  461 passed, 1 skipped
Web   48 passed, 0 failed
```

The suite is structured around regressions that actually occurred. Each of these has
a test that names it:

- "AF" reaching ENT because `"ear"` is inside `"warr"`.
- A drug recogniser that matched nothing at all.
- Radiation mapped to the wrong rule field.
- `CalcResult` being a dataclass, not a dict.
- A tool raising `TypeError` to the client instead of reporting bad arguments.
- `<PublicationType[^>]*>` matching its own closing tag.
- A Cyrillic transliteration in Persian prose.
- `/chat` 404ing because the server read the wrong build directory.

Manual checks against the running servers:

```
/            200        /calculators  200
/chat        200        /brain        200
/enc         404        /anatomy      200
```

End-to-end through the Next proxy, in Persian: intent `case`, specialty `cardiology`,
6 citations, `steps_ran` = safety, route, tool.

---

## 15. Where the next increment should go

In order of what most improves the product per unit of risk:

1. **Put a model behind the chat.** Everything is wired; setting credentials on
   MedGemma or Gemini changes `engine` from `deterministic` to `llm` and the answer
   from assembled to written. This is a configuration change, not a code change.
2. **Deploy and measure.** The deployment gap is the largest unverified risk.
3. **Attachments.** The composer has no file input yet. The extraction endpoints
   exist; the wiring does not.
4. **A small labelled evaluation set.** Feedback records satisfaction; only a
   labelled set measures correctness. Without one, "the answers are good" is an
   impression.
5. **Authentication before any real patient data.** This is a hard prerequisite, not
   a nice-to-have.

---

## 16. Files added

```
apps/api/app/orchestrator/
  __init__.py          package
  specialties.py       50 specialties, 12 groups, maturity tiers
  specialty_notes.py   bilingual prose notes, applied at build time
  models.py            11-model registry, hardware probe
  tools.py             35 tools, 24 calculators with provenance
  intent.py            17 intents, auditable rules
  router.py            eight priorities as filters
  safety.py            red-flag assessment
  plan.py              per-request plan
  chat.py              execution and assembly
  store.py             conversations, PHI-resistant titles
  providers/           (reserved for provider adapters)
apps/api/app/evidence.py            PubMed / Europe PMC / trials / labels
apps/api/app/routers/orchestrator.py  the API
apps/web/app/chat/                   the interface
```

Modified: `triage.py` (+8 rules), `calculators.py` (+13), `main.py` (+2 routers),
`Shell.tsx` (nav regrouped), `home-client.tsx` (CTA), `i18n.ts`, `api.ts`, `types.ts`.

---

## 17. One paragraph

The product is now a single chat box that answers clinical questions, computes
twenty-four validated scores itself, cites what it used, escalates emergencies before
anything else runs, and tells the truth about what it could not do. What it cannot do
in this deployment is write: there is no language model available on this hardware,
so answers are assembled from cited passages and labelled `deterministic` on every
response. That is a real limitation, and it is visible rather than hidden — which is
the whole design. The system is honest about its own state at every layer: the router
reports zero capabilities, the evidence layer reports zero reachable sources, the
chat reports which steps ran and which did not. The remaining work is configuration
and deployment, not architecture.
