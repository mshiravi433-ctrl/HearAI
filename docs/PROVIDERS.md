# The universal provider registry

Which sources this system can actually read, in what state, for which of the
seven sections, in which specialty — and why.

Class: `app/integrations/provider_registry.py` · Seed: `data/seed/provider-registry.json` ·
Routes: `GET /api/v1/providers`, `/summary`, `/coverage`, `/specialties` ·
Page: `/providers`

## The one rule

**`CONNECTED` means an adapter exists in this codebase *and* a live request has
succeeded against it.** Nothing else earns the label.

This rule exists because the earlier source list recorded what a human saw when
they opened a page in a browser, which is a different question from "can this
system fetch structured data from inside its own runtime". Conflating them is
what produced the product's worst failure mode: a source labelled available that
returns nothing at query time.

Status is therefore derived, in this order:

| Status | Meaning |
|---|---|
| `CONNECTED` | adapter exists **and** a live request succeeded |
| `AVAILABLE` | adapter exists and it is believed to work, but verification is stale — or a probe reached it while nothing here queries it |
| `REQUIRES_API_KEY` | gated by a key not configured in this deployment |
| `REQUIRES_SUBSCRIPTION` | needs an institutional or personal subscription |
| `WEB_ONLY` | a human can read it in a browser; no machine interface. A citation target, never a query target |
| `LICENSE_RESTRICTED` | technically reachable, licence forbids the use we would make of it. Not called |
| `UNAVAILABLE` | no adapter and none planned, or the host refuses this runtime |
| `ERROR` | adapter exists, most recent request failed |

`AVAILABLE` versus `CONNECTED` is the distinction that matters most in practice:
reachability is a property of the network, connection is a property of *this
system*. WHO GHO is the case that made it explicit — its OData API answers, but
no module here queries it, so it is `AVAILABLE`, not `CONNECTED`.

## What a provider record carries

`id`, `name`, `layer`, `status`, `sections`, `specialties`, `endpoint`, `auth`,
`licence`, `commercial_use`, `rate_limit`, `freshness`, `last_sync`,
`error_monitoring`, plus a bilingual `note` explaining the status.

`sections` is which of the seven a provider can answer. `specialties` is which
specialties it serves, with `*` for all. Together they are what make "30
specialties" a routing fact instead of a slogan: `for_section()` and
`specialty_coverage()` compute from them rather than from a hard-coded list.

## The five layers

Authority, not reachability. A licensed point-of-care database outranks a
registry for a treatment question even though the registry is easier to reach.

| Layer | Name | Providers | Connected |
|---|---|---|---|
| 1 | Disease core | 7 | 6 |
| 2 | Clinical evidence | 4 | 0 |
| 3 | Specialised | 7 | 1 |
| 4 | Research | 6 | 3 |
| 5 | Population & regional | 3 | 1 |

**Layer 2 is empty of connected providers and that is the honest finding.** All
four are `REQUIRES_SUBSCRIPTION` (UpToDate, DynaMed, BMJ Best Practice) or
`WEB_ONLY` (NICE): none exposes a retrieval API. Naming them keeps the gap
visible; every section that would have cited them says `not_available` rather
than substituting something weaker.

## Coverage by section

Derived from connected-provider count, not from clinical completeness.

| Section | Connected | Verdict |
|---|---|---|
| summary | 3 | sourced |
| epidemiology | 4 | sourced |
| treatment | 8 | sourced |
| histopathology | 4 | sourced |
| laboratory | 3 | sourced |
| special_populations | 4 | sourced |
| images | 1 | partial |

`images` is `partial` on purpose. One connected provider (StatPearls figures with
"Contributed by" attribution) is real but thin. The largest licensed image source
found, ISIC Archive (581,002 images, many CC-0), is `LICENSE_RESTRICTED` here
because its API ignores the server-side filters needed to select by diagnosis —
and a mismatched clinical image is worse than none.

## The route

`app/integrations/disease_router.py` — twelve numbered steps, each reporting
whether it ran:

1. resolve the disease (authored profile, else ICD-10 catalogue)
2. attach the specialty
3. ask the registry which providers serve (section × specialty)
4–10. build the seven sections concurrently
11. **verify** every credited source against the registry
12. attach provenance, gaps, generation time

Step 11 is the honesty check and is not decorative: a section crediting a source
the registry does not mark connected has that claim **removed** and a warning
recorded, rather than shipping provenance that is not true.

The route travels with the chat answer (`dossier_route`), so "where did this come
from" is answerable per turn.

## Tests

`tests/test_provider_registry.py`, 30 tests. The load-bearing one inspects the
source tree for each connected provider's hostname:

```bash
python -m pytest tests/test_provider_registry.py -q
```

It caught WHO GHO claiming `CONNECTED` with no adapter. It also caught *itself*:
the first version collected the host list and compared it to nothing, so a
deliberately fabricated `CONNECTED` for Pathology Outlines still passed. A test
that computes an answer and discards it reads like coverage without being any.

## What is deliberately absent

No invented endpoints, no guessed rate limits, no `CONNECTED` without a
verification date. A provider that could not be characterised is `UNAVAILABLE`
with the reason stated, not omitted — an omission would read as "not considered",
which is a different and less useful claim than "tried and rejected".
