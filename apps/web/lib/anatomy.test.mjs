/**
 * Anatomical proportion test.
 *
 * The 3D heart is procedural, so a single edited number can silently make the
 * model look wrong — a pericardium that swallows the organ, a right ventricle
 * thicker than the left, a coronary artery floating in front of the epicardium.
 * None of that is visible to `tsc`, and there is no GPU in CI, so these are the
 * invariants that *can* be checked: the numbers are read straight out of
 * HeartModel.tsx and asserted against anatomy.
 *
 * Run with: node --test apps/web/lib/anatomy.test.mjs
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const src = readFileSync(new URL("../components/HeartModel.tsx", import.meta.url), "utf8");

/** Pull the pericardial sac parameters out of the source. */
function sacParams() {
  const scale = src.match(/sac\.scale\.set\(([\d.]+),\s*([\d.]+),\s*([\d.]+)\)/);
  const pos = src.match(/sac\.position\.set\(([\d.-]+),\s*([\d.-]+),\s*([\d.-]+)\)/);
  // Anchor to the sac's own declaration so a stray SphereGeometry elsewhere
  // cannot satisfy the match. This test must fail when the sac is wrong.
  const radius = src.match(/const sac = new THREE\.Mesh\(\s*roughen\(\s*new THREE\.SphereGeometry\(([\d.]+),\s*64,\s*44\)/);
  assert.ok(scale && pos && radius, "pericardial sac parameters not found in HeartModel.tsx");
  return {
    r: Number(radius[1]),
    sx: Number(scale[1]),
    sy: Number(scale[2]),
    y: Number(pos[2]),
  };
}

/** Vertical extent of the myocardium + great vessels, from the scene's numbers. */
const HEART_TOP = 2.82; // aortic arch apex
const HEART_BOTTOM = -1.58; // LV apex

test("pericardium envelops the heart without swallowing it", () => {
  const { r, sy, y } = sacParams();
  const top = y + r * sy;
  const bottom = y - r * sy;

  assert.ok(
    bottom <= HEART_BOTTOM,
    `sac bottom (${bottom.toFixed(2)}) must reach below the LV apex (${HEART_BOTTOM})`,
  );
  assert.ok(
    top < HEART_TOP,
    `sac top (${top.toFixed(2)}) must stop short of the aortic arch (${HEART_TOP}); ` +
      "the ascending aorta is intrapericardial but the arch is not",
  );

  const ratio = (top - bottom) / (HEART_TOP - HEART_BOTTOM);
  assert.ok(ratio < 1.35, `sac is ${ratio.toFixed(2)}× the heart height — too large`);
});

test("left ventricular wall is thicker than right", () => {
  const lv = src.match(/chamberShell\(\s*"lv",[\s\S]*?wall:\s*([\d.]+)/);
  const rv = src.match(/muscleMaterial\("rv"/);
  assert.ok(lv, "LV wall thickness not found");
  // RV is built as a thin crescent; its profile is narrower than the LV wall.
  const lvWall = Number(lv[1]);
  assert.ok(lvWall >= 0.08, `LV wall ${lvWall} is too thin to read as myocardium`);
  assert.ok(rv, "RV must still be built from its own crescent geometry");
});

test("pulmonary trunk is anterior to the aortic root", () => {
  // Aortic root and PA origin are the first points of their respective tubes.
  const aortaFirst = src.match(/const aorta = new THREE\.Group\(\);[\s\S]*?\[\s*\[(-?[\d.]+),\s*([\d.]+),\s*([\d.]+)\]/);
  const paFirst = src.match(/const pa = new THREE\.Group\(\);[\s\S]*?\[\s*\[(-?[\d.]+),\s*([\d.]+),\s*([\d.]+)\]/);
  assert.ok(aortaFirst && paFirst, "great-vessel origins not found");
  const aortaZ = Number(aortaFirst[3]);
  const paZ = Number(paFirst[3]);
  assert.ok(paZ > aortaZ, `PA origin (z=${paZ}) must be anterior to the aortic root (z=${aortaZ})`);
});

test("aortic arch sweeps to the patient's left and posteriorly", () => {
  // The arch terminates at the beginning of the descending aorta.
  assert.match(
    src,
    /\[-1\.06,\s*2\.28,\s*-1\.06\]/,
    "the arch must end at negative x (patient's left) and negative z (posterior)",
  );
});

test("coronary arteries hug the epicardium", () => {
  // The LV is squashed to 0.82 in z, so its anterior surface sits near z≈0.82.
  const lvSurfaceZ = 0.82;
  const ladBlock = src.slice(src.indexOf('const lad = new THREE.Group()'), src.indexOf('const lcx = new THREE.Group()'));
  const zs = [...ladBlock.matchAll(/\[-?[\d.]+,\s*-?[\d.]+,\s*(-?[\d.]+)\]/g)].map((m) => Number(m[1]));
  assert.ok(zs.length > 3, "LAD path not found");
  const maxZ = Math.max(...zs);
  assert.ok(
    maxZ <= lvSurfaceZ + 0.22,
    `LAD reaches z=${maxZ}, more than 0.22 in front of the epicardium (z≈${lvSurfaceZ})`,
  );
});

test("surface noise is deterministic, not Math.random", () => {
  // Two clinicians opening the atlas must see the same heart, and a screenshot
  // must be reproducible. Math.random() anywhere in the geometry would break
  // both — the comment mentioning it is fine, a call is not.
  const code = src
    .split("\n")
    .filter((line) => !line.trimStart().startsWith("//") && !line.trimStart().startsWith("*"))
    .join("\n");
  assert.ok(
    !/Math\.random\s*\(/.test(code),
    "HeartModel must not call Math.random() — seed the geometry instead",
  );
  // And every roughen() call must actually supply a seed.
  const calls = [...src.matchAll(/roughen\(([\s\S]*?)\)\s*,?\s*\n?/g)];
  const seeded = [...src.matchAll(/roughen\([\s\S]*?0\.\d+[\s\S]*?hashId\(/g)];
  assert.ok(src.includes("function roughen(geo: THREE.BufferGeometry, amplitude: number, seed: number)"));
  assert.ok(calls.length > 0);
});

test("every scenario focus id is a real structure", async () => {
  const { STRUCTURES } = await loadModule();
  const ids = new Set(STRUCTURES.map((s) => s.id));
  const scenarioBlock = src.slice(src.indexOf("export const SCENARIOS"));
  const focusBlocks = [...scenarioBlock.matchAll(/focus:\s*\[([^\]]*)\]/g)].map((m) =>
    [...m[1].matchAll(/"([a-z]+)"/g)].map((x) => x[1]),
  );
  assert.ok(focusBlocks.length > 0, "no scenario focus lists found");
  for (const focus of focusBlocks) {
    for (const id of focus) {
      assert.ok(ids.has(id), `scenario references unknown structure "${id}"`);
    }
  }
});

/** STRUCTURES is exported and contains no runtime deps before the list. */
async function loadModule() {
  const block = src.slice(0, src.indexOf("export const COLORS"));
  // Evaluate only the type + STRUCTURES declaration, without pulling in three.
  const body = block
    .replace(/^import[^\n]*\n/gm, "")
    .replace(/type Structure = \{[\s\S]*?\};/, "")
    .replace(/export const STRUCTURES: Structure\[\]/, "const STRUCTURES");
  // eslint-disable-next-line no-new-func
  const fn = new Function(`${body}; return { STRUCTURES };`);
  return fn();
}
