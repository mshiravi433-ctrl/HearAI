/**
 * The web calculator catalogue must match the API's engine registry.
 *
 * This existed as a bug before it existed as a test: the web listed nine
 * calculators while the API served twenty-four, so thirteen instruments were
 * implemented, tested, exposed over HTTP — and unreachable from the product. The
 * interface also claimed "11 calculators" on the home page, a third number that
 * matched neither. Three numbers that disagree is how a user ends up not
 * trusting any of them.
 *
 * The check is deliberately dumb: read the Python registry with a regex, compare
 * key sets, and require every field to carry a default so a form is never blank.
 * It cannot tell whether a field name matches its engine parameter — only that
 * every calculator is reachable. That is the failure that actually happened.
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import test from "node:test";
import assert from "node:assert/strict";

const here = dirname(fileURLToPath(import.meta.url));
const apiSource = readFileSync(
  join(here, "..", "..", "api", "app", "engines", "calculators.py"),
  "utf8",
);

/** Keys of the Python `REGISTRY` dict. */
export function apiCalculatorKeys() {
  const start = apiSource.indexOf("REGISTRY: dict[str, Any] = {");
  assert.ok(start > 0, "REGISTRY not found in calculators.py — did it get renamed?");
  const block = apiSource.slice(start);
  return [...block.matchAll(/"([a-z0-9-]+)":/g)].map((m) => m[1]);
}

const { CALCULATORS, defaultsFor } = await import("./calculators.ts");

test("every API calculator is reachable from the web", () => {
  const api = apiCalculatorKeys();
  const web = CALCULATORS.map((c) => c.key);
  const missing = api.filter((k) => !web.includes(k));
  assert.deepEqual(
    missing,
    [],
    `these calculators exist in the engine but have no UI: ${missing.join(", ")}`,
  );
});

test("the web does not offer a calculator the API cannot run", () => {
  const api = apiCalculatorKeys();
  const extra = CALCULATORS.map((c) => c.key).filter((k) => !api.includes(k));
  assert.deepEqual(extra, [], `these UI entries have no engine: ${extra.join(", ")}`);
});

test("the catalogue is the size the product claims", () => {
  // The home page prints this number. If it drifts again, this fails first.
  assert.equal(CALCULATORS.length, 24, "the home page claims 24 calculators");
  assert.equal(apiCalculatorKeys().length, 24);
});

test("every field has a default, so no form opens blank", () => {
  const blank = CALCULATORS.flatMap((c) =>
    c.fields
      .filter((f) => f.default === undefined)
      .map((f) => `${c.key}.${f.key}`),
  );
  assert.deepEqual(blank, [], `fields with no default: ${blank.join(", ")}`);
});

test("defaultsFor produces a complete payload for every calculator", () => {
  for (const calc of CALCULATORS) {
    const payload = defaultsFor(calc);
    assert.equal(
      Object.keys(payload).length,
      calc.fields.length,
      `${calc.key} drops a field when building defaults`,
    );
    for (const [k, v] of Object.entries(payload)) {
      assert.ok(
        v !== undefined && v !== null,
        `${calc.key}.${k} defaults to ${String(v)}`,
      );
    }
  }
});

test("every calculator is bilingual", () => {
  for (const c of CALCULATORS) {
    assert.ok(c.name_en && c.name_fa, `${c.key} missing name`);
    assert.ok(c.short_en && c.short_fa, `${c.key} missing description`);
    for (const f of c.fields) {
      assert.ok(f.label_en && f.label_fa, `${c.key}.${f.key} missing label`);
    }
  }
});

test("select fields declare options and a default among them", () => {
  for (const c of CALCULATORS) {
    for (const f of c.fields) {
      if (f.type !== "select") continue;
      assert.ok(f.options?.length, `${c.key}.${f.key} is a select with no options`);
      assert.ok(
        f.options.some((o) => o.value === f.default),
        `${c.key}.${f.key} defaults to ${String(f.default)}, not an option`,
      );
    }
  }
});
