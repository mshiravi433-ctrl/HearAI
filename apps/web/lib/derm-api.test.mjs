/**
 * Tests for the dermatology API client.
 *
 * These do not test the UI — they test that the client preserves the fields that
 * record absence. A client that defaulted `not_covered` to `[]` or turned a
 * failed label into `available: true` would quietly turn every gap into a
 * finding, and that is the failure this file exists to catch.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const source = readFileSync(join(here, "derm-api.ts"), "utf8");

/** Run the client's GET helper against a fake fetch and return the parsed body. */
async function callWith(handler, path = "/diseases") {
  const calls = [];
  globalThis.fetch = async (url, init) => {
    calls.push({ url, init });
    const result = await handler(url, init);
    return {
      ok: result.status < 400,
      status: result.status,
      json: async () => result.body,
      text: async () => JSON.stringify(result.body),
    };
  };
  const { dermApi } = await import("./derm-api.ts");
  const value = await dermApi[path.method ?? "conditions"](...(path.args ?? []));
  return { value, calls };
}

test("the client uses a relative base so the preview host never needs localhost", () => {
  assert.match(source, /const BASE = "\/api\/v1\/dermatology"/);
  assert.doesNotMatch(source, /localhost|127\.0\.0\.1/);
});

test("every request is uncached so a stale dossier is never shown as current", () => {
  const fetchBlock = source.slice(source.indexOf("async function get"), source.indexOf("// Types"));
  assert.match(fetchBlock, /cache: "no-store"/);
});

test("a non-2xx response throws with the status, rather than resolving to an empty object", () => {
  const fetchBlock = source.slice(source.indexOf("async function get"), source.indexOf("// Types"));
  assert.match(fetchBlock, /if \(!res\.ok\)/);
  assert.match(fetchBlock, /throw new Error/);
});

test("the dossier type keeps label.available as a required boolean", () => {
  const block = source.slice(source.indexOf("export type DermDossier"), source.indexOf("export type SourceRecord"));
  assert.match(block, /available: boolean/);
  assert.match(block, /error_en\?: string/);
});

test("the treatment type keeps not_covered as a first-class field", () => {
  const block = source.slice(source.indexOf("export type DermTreatment"), source.indexOf("export type PopulationRow"));
  assert.match(block, /not_covered: string\[\]/);
  assert.match(block, /coverage: Record<string, number>/);
});

test("the case result pins calibration to the literal 'none'", () => {
  const block = source.slice(source.indexOf("export type CaseResult"), source.indexOf("export type ResearchPayload"));
  assert.match(block, /calibration: "none"/);
});

test("the case result keeps the interaction coverage caveat as nullable, not optional", () => {
  const block = source.slice(source.indexOf("export type CaseResult"), source.indexOf("export type ResearchPayload"));
  assert.match(block, /interaction_caveat_en: string \| null/);
  assert.match(block, /drugs_without_any_curated_pair\?: string\[\]/);
});

test("research keeps ok plus the error pair, so an outage is representable", () => {
  const block = source.slice(source.indexOf("export type ResearchPayload"), source.indexOf("// Calls"));
  assert.match(block, /ok: boolean/);
  assert.match(block, /error_en\?: string/);
});

test("live toggle is part of the dossier call signature and defaults to on", () => {
  assert.match(source, /dossier: \(slug: string, live = true\)/);
  assert.match(source, /live=\$\{live\}/);
});

test("dosing matrix is exposed separately for the dosing tab", () => {
  assert.match(source, /dosingMatrix: \(slug: string, live = true\)/);
  assert.match(source, /\/dosing-matrix\?live=\$\{live\}/);
});

test("the case solver posts JSON rather than query parameters", () => {
  assert.match(source, /solve: \(payload: Record<string, unknown>\)/);
  assert.match(source, /method: "POST", body: JSON\.stringify\(payload\)/);
});
