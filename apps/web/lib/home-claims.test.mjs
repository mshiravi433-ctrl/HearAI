/**
 * The landing page must not out-claim the atlas.
 *
 * The page said "16 conditions, each linked to the 3D heart" and "all linked to
 * the 3D atlas" while the corpus held 19 and three of them could never be drawn
 * on a heart. The calculator count had already been made derived for the same
 * reason; these two had not, so they went stale in the same way and nobody saw
 * it because a wrong sentence does not throw.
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

const HOME = read("../app/home-client.tsx");

test("the disease card does not claim every condition has a 3D view", async () => {
  const { DISEASE_ATLAS, ATLAS_OUT_OF_SCOPE } = await loadAtlas();
  const seed = JSON.parse(read("../../../data/seed/diseases.json"));
  assert.equal(
    Object.keys(DISEASE_ATLAS).length + Object.keys(ATLAS_OUT_OF_SCOPE).length,
    seed.length,
    "every disease must be either drawn or declared undrawable",
  );
  // A literal count would go stale the next time a disease is added.
  assert.ok(
    !/each linked to the 3D heart|هر یک متصل به قلب سه‌بعدی/.test(HOME),
    "the card must not promise a 3D view for every condition",
  );
  assert.match(HOME, /DISEASE_ATLAS\)\.length/, "the count must be derived, not typed");
});

test("the 3D-heart card counts the structures that actually exist", async () => {
  const { ATLAS_STRUCTURE_IDS } = await loadAtlas();
  assert.equal(ATLAS_STRUCTURE_IDS.length, 19);
  assert.match(HOME, /ATLAS_STRUCTURE_IDS\.length/, "the structure count must be derived");
  assert.ok(!/16 structures|۱۶ ساختار/.test(HOME), "the scene renders 19 structures, not 16");
});

test("the metric hint admits the conditions without a view", async () => {
  assert.ok(!/all linked to the 3D atlas|همه با اطلس سه‌بعدی/.test(HOME));
  assert.match(HOME, /ATLAS_OUT_OF_SCOPE\)\.length/);
});
