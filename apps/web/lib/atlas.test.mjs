/**
 * Atlas contract test.
 *
 * The claim "select a disease and the affected anatomy lights up" is only true
 * if every disease in the knowledge base has a binding, and every id it names
 * actually exists in the 3D scene. This test enforces both directions, so a new
 * disease or a renamed structure fails the build instead of silently rendering
 * nothing.
 *
 * Run with: node --test apps/web/lib/atlas.test.mjs
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { transpile } from "typescript";

const read = (p) => readFileSync(new URL(p, import.meta.url), "utf8");

async function loadAtlas() {
  const js = transpile(read("./atlas.ts"), { module: 99, target: 99 });
  return import("data:text/javascript;base64," + Buffer.from(js).toString("base64"));
}

function seedSlugs() {
  const seed = JSON.parse(read("../../../data/seed/diseases.json"));
  return seed.map((d) => d.slug);
}

function scenarioIds() {
  const hm = read("../components/HeartModel.tsx");
  const block = hm.slice(hm.indexOf("export const SCENARIOS"));
  return [...block.matchAll(/\n    id: "([a-z0-9-]+)"/g)].map((m) => m[1]);
}

test("every disease has a valid 3D binding", async () => {
  const { verifyAtlasCoverage } = await loadAtlas();
  const problems = verifyAtlasCoverage(seedSlugs(), scenarioIds());
  assert.deepEqual(problems, [], problems.join("\n"));
});

test("structure ids match HeartModel exactly", async () => {
  const { ATLAS_STRUCTURE_IDS } = await loadAtlas();
  const hm = read("../components/HeartModel.tsx");
  const structBlock = hm.slice(0, hm.indexOf("export const SCENARIOS"));
  const sceneIds = [...structBlock.matchAll(/\n  \{ id: "([a-z-]+)"/g)].map((m) => m[1]);
  assert.deepEqual(
    [...ATLAS_STRUCTURE_IDS].sort(),
    [...new Set(sceneIds)].sort(),
    "atlas.ts must list exactly the structures the 3D scene renders",
  );
});

test("every binding carries a bilingual rationale", async () => {
  const { DISEASE_ATLAS } = await loadAtlas();
  for (const [slug, b] of Object.entries(DISEASE_ATLAS)) {
    assert.ok(b.rationale_en.length > 40, `${slug} English rationale too short`);
    // Persian text must actually be Persian, not an English copy.
    assert.match(b.rationale_fa, /[\u0600-\u06FF]/, `${slug} Persian rationale missing`);
    assert.notEqual(b.rationale_en, b.rationale_fa, `${slug} rationale not translated`);
  }
});
