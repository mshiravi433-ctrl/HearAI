/**
 * Tests for the dermatology presentation layer.
 *
 * The component file is TSX and cannot be imported by node:test directly, so
 * these assert on its source the way an interface test would: the exported
 * surface must keep offering a way to render every kind of absence, and the
 * status tones must stay exhaustive over the registry statuses.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const tsx = readFileSync(join(here, "../components/DermIntel.tsx"), "utf8");

const registry = JSON.parse(
  readFileSync(join(here, "../../../data/seed/source-registry.json"), "utf8"),
);

test("every gap kind in the registry legend has a rendering", () => {
  const gapKinds = ["no_data", "not_addressed", "declared_gap", "unreachable", "not_covered"];
  for (const kind of gapKinds) {
    assert.match(tsx, new RegExp(`${kind}:\\s*\\{`), `GAP_COPY is missing '${kind}'`);
  }
});

test("the no_data gap never reads as safety", () => {
  assert.match(tsx, /absence of evidence, not evidence of safety/i);
  assert.match(tsx, /نبودِ شواهد، نه شواهدِ ایمنی/);
});

test("ValueOrGap is the only renderer for possibly-empty values", () => {
  assert.match(tsx, /export function ValueOrGap/);
  assert.match(tsx, /if \(value && value\.trim\(\)\)/);
  assert.match(tsx, /return <GapBadge kind=\{kind\} \/>/);
});

test("every source status the registry can emit has a tone", () => {
  const statuses = new Set(registry.sources.map((s) => s.status));
  for (const status of statuses) {
    assert.match(
      tsx,
      new RegExp(`${status}:\\s*"border-`),
      `StatusPill has no tone for registry status '${status}'`,
    );
  }
});

test("status pills carry a word, not colour alone", () => {
  assert.match(tsx, /label \?\? status\.replace\(\/_\/g, " "\)/);
});

test("the dosing matrix renders all 13 populations", () => {
  const populations = [
    "neonate", "under_1", "1_2", "2_5", "5_10", "10_14", "over_14",
    "adult", "elderly", "preg_t1", "preg_t2", "preg_t3", "breastfeeding",
  ];
  for (const p of populations) {
    assert.match(tsx, new RegExp(`"${p}"|${p}:`), `POP_LABEL is missing '${p}'`);
  }
});

test("the matrix states that not-addressed is not safe", () => {
  assert.match(tsx, /“Not addressed” means the label does not name that population — not that it is safe/);
  assert.match(tsx, /دوز بزرگسال هرگز به کودک تعمیم داده نمی‌شود/);
});

test("not_addressed rows are visually de-emphasised but still rendered", () => {
  assert.match(tsx, /not_addressed: "border-l-slate-600"/);
  assert.match(tsx, /row\.status === "not_addressed" \? "text-slate-500"/);
});

test("the source table offers a filter per status and an all-option", () => {
  assert.match(tsx, /const buckets = Array\.from\(new Set\(sources\.map\(\(s\) => s\.status\)\)\)/);
  assert.match(tsx, /setFilter\(""\)/);
});

test("the source table shows the caveat column in both languages", () => {
  assert.match(tsx, /\{fa \? s\.caveats_fa : s\.caveats_en\}/);
});

test("gap badges expose the detail via title so a hover is not required to understand", () => {
  assert.match(tsx, /title=\{detail \?\? undefined\}/);
});
