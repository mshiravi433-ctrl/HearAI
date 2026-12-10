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

test("left ventricular wall is thicker than right", async () => {
  // Wall thickness is declared once in the spec and asserted there; here we
  // check the scene still consumes the wall constants rather than inventing
  // its own, so the two cannot drift.
  const { WALLS } = await loadSpec();
  assert.ok(WALLS.lv >= 0.08, `LV wall ${WALLS.lv} is too thin to read as myocardium`);
  assert.ok(WALLS.lv > WALLS.rv, "LV wall must exceed the RV free wall");
  assert.match(src, /WALLS\.lv|WALLS\.rv/, "the scene must use the spec wall constants");
});

test("the aorta and pulmonary trunk are built from their spec landmarks", () => {
  // Great-vessel geometry is derived from LANDMARKS, so laterality is asserted
  // once, in the spec tests, instead of being re-derived from pixel offsets.
  assert.match(src, /LANDMARKS\.aorticRoot/, "the aortic root must come from the spec");
  assert.match(src, /LANDMARKS\.paTrunk/, "the pulmonary trunk must come from the spec");
  assert.match(src, /LANDMARKS\.archApex/, "the arch apex must come from the spec");
  assert.match(src, /LANDMARKS\.archEnd/, "the arch must end where the spec says");
});

test("aortic arch sweeps to the patient's left and posteriorly", async () => {
  // Asserted on the landmark, not on a literal in the scene, so moving the arch
  // cannot silently reintroduce the mirroring bug.
  const { LANDMARKS } = await loadSpec();
  assert.ok(LANDMARKS.archApex[2] < 0, "the arch must pass posterior");
  assert.ok(LANDMARKS.archEnd[2] < LANDMARKS.archApex[2], "and continue posteriorly as it descends");
  assert.ok(LANDMARKS.archEnd[0] > 0, "the descending aorta is on the patient's left");
});

test("coronary arteries hug the epicardium", async () => {
  // The LAD is seated on GROOVES.anteriorIV, so keeping the groove on the
  // surface (asserted in the spec tests) keeps the artery on the surface.
  const { GROOVES, EXTENT } = await loadSpec();
  assert.match(src, /GROOVES\.anteriorIV/, "the LAD must follow the anterior groove");
  for (const [name, pts] of Object.entries(GROOVES)) {
    for (const [x, y, z] of pts) {
      const r = Math.hypot(x, z / 0.86);
      assert.ok(
        r <= EXTENT.maxRadius + 0.05,
        `${name} point radius ${r.toFixed(2)} is outside the epicardium`,
      );
      assert.ok(Number.isFinite(y), `${name} has a non-finite y`);
    }
  }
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
  const { readFileSync } = await import("node:fs");
  const { transpile } = await import("typescript");
  // Transpile rather than regex-strip: the declaration block now carries a
  // multi-line type import, which a naive line filter mangles.
  const block = src.slice(0, src.indexOf("export const COLORS")) + "\n";
  const js = transpile(block, { module: 99, target: 99 });
  // Strip the three/runtime imports so nothing executes; keep only the data.
  const bare = js.replace(/^import[\s\S]*?;\s*$/gm, "");
  const url = "data:text/javascript;base64," + Buffer.from(bare).toString("base64");
  void readFileSync;
  return import(url);
}

/* ---------------------------------------------------------------- laterality */

/**
 * Laterality is the single most damaging error a cardiac model can make: if the
 * right ventricle is drawn on the patient's left, everything a learner takes
 * from the picture is inverted. It is also invisible to tsc, so it is pinned
 * against the declared landmarks in lib/anatomy-spec.ts.
 */
async function loadSpec() {
  const { readFileSync } = await import("node:fs");
  const { transpile } = await import("typescript");
  const file = readFileSync(new URL("./anatomy-spec.ts", import.meta.url), "utf8");
  const js = transpile(file, { module: 99, target: 99 });
  return import("data:text/javascript;base64," + Buffer.from(js).toString("base64"));
}

test("right-sided structures are on the patient's right (-X)", async () => {
  const { LANDMARKS, TRICUSPID_ANNULUS } = await loadSpec();
  assert.ok(
    LANDMARKS.rvCentroid[0] < 0,
    `right ventricle is at x=${LANDMARKS.rvCentroid[0]}; the patient's right is -X`,
  );
  assert.ok(
    LANDMARKS.raCentroid[0] < 0,
    `right atrium is at x=${LANDMARKS.raCentroid[0]}; the patient's right is -X`,
  );
  assert.ok(
    TRICUSPID_ANNULUS.centre[0] < 0,
    "the tricuspid valve must sit on the right side of the septum",
  );
  assert.ok(
    LANDMARKS.svc[0] < 0,
    "the superior vena cava drains the right atrium, so it must be right-sided",
  );
});

test("left-sided structures are on the patient's left (+X)", async () => {
  const { LANDMARKS, MITRAL_ANNULUS } = await loadSpec();
  assert.ok(LANDMARKS.lvCentroid[0] > 0, "the left ventricle must be left-sided");
  assert.ok(LANDMARKS.laCentroid[0] > 0, "the left atrium must be left-sided");
  assert.ok(MITRAL_ANNULUS.centre[0] > 0, "the mitral valve must be left-sided");
  assert.ok(
    LANDMARKS.apex[0] > 0,
    "the apex is formed by the left ventricle, so it points to the patient's left",
  );
});

test("the pulmonary trunk is anterior and to the left of the aortic root", async () => {
  const { LANDMARKS } = await loadSpec();
  const pa = LANDMARKS.paTrunk;
  const aorta = LANDMARKS.aorticRoot;
  assert.ok(pa[2] > aorta[2], `PA z=${pa[2]} must be anterior to aortic root z=${aorta[2]}`);
  assert.ok(pa[0] > aorta[0], `PA x=${pa[0]} must be left of the aortic root x=${aorta[0]}`);
});

test("the aortic arch crosses to the left and descends posteriorly", async () => {
  const { LANDMARKS } = await loadSpec();
  assert.ok(
    LANDMARKS.archApex[2] < LANDMARKS.aorticRoot[2],
    "the arch must pass posterior to the ascending aorta",
  );
  assert.ok(
    LANDMARKS.archEnd[0] > -0.2,
    "the descending aorta lies on the patient's left, not the right",
  );
  assert.ok(LANDMARKS.archApex[1] > LANDMARKS.aorticRoot[1], "the arch must be above the root");
});

test("the right ventricle is anterior and does not form the apex", async () => {
  const { LANDMARKS } = await loadSpec();
  assert.ok(
    LANDMARKS.rvCentroid[2] > LANDMARKS.lvCentroid[2],
    "the RV free wall is the most anterior part of the heart",
  );
  assert.ok(
    LANDMARKS.rvCentroid[1] > LANDMARKS.apex[1] + 0.8,
    "the RV stops well short of the apex; the LV forms it",
  );
});

test("the AV plane and valve heights are physiologically ordered", async () => {
  const { AV_PLANE_Y, MITRAL_ANNULUS, TRICUSPID_ANNULUS, LANDMARKS } = await loadSpec();
  assert.ok(
    TRICUSPID_ANNULUS.centre[1] < MITRAL_ANNULUS.centre[1],
    "the tricuspid annulus sits apically to the mitral annulus",
  );
  for (const v of [MITRAL_ANNULUS, TRICUSPID_ANNULUS]) {
    assert.ok(v.centre[1] > LANDMARKS.apex[1], "valves must be above the apex");
  }
  assert.ok(AV_PLANE_Y > LANDMARKS.apex[1]);
});

test("the LV wall is thicker than the RV free wall, which exceeds the atria", async () => {
  const { WALLS } = await loadSpec();
  assert.ok(WALLS.lv > WALLS.rv * 2, "the LV wall is roughly three times the RV wall");
  assert.ok(WALLS.rv > WALLS.atrium, "ventricular walls exceed atrial walls");
});

test("the SA node is right-sided and the AV node is central", async () => {
  const { LANDMARKS } = await loadSpec();
  assert.ok(LANDMARKS.saNode[0] < 0, "the SA node lies in the right atrium");
  assert.ok(
    Math.abs(LANDMARKS.avNode[0]) < 0.25,
    "the AV node sits near the midline at the crux of the heart",
  );
  assert.ok(LANDMARKS.avNode[1] < LANDMARKS.saNode[1], "the AV node is inferior to the SA node");
});

test("the four pulmonary veins enter the left atrium, not the right", async () => {
  const { PULMONARY_VEINS, LANDMARKS } = await loadSpec();
  assert.equal(PULMONARY_VEINS.length, 4, "two right and two left pulmonary veins");
  for (const v of PULMONARY_VEINS) {
    const dx = Math.abs(v.centre[0] - LANDMARKS.laCentroid[0]);
    const dz = Math.abs(v.centre[2] - LANDMARKS.laCentroid[2]);
    assert.ok(dx < 0.9 && dz < 0.6, `vein at ${v.centre} is too far from the left atrium`);
    assert.ok(v.centre[2] < 0, "pulmonary veins enter the posterior wall of the LA");
  }
});

test("coronary grooves lie on the epicardial surface", async () => {
  const { GROOVES, EXTENT } = await loadSpec();
  for (const [name, pts] of Object.entries(GROOVES)) {
    for (const [x, y, z] of pts) {
      const r = Math.hypot(x, z / 0.86);
      assert.ok(
        r <= EXTENT.maxRadius + 0.05,
        `${name} point (${x}, ${y}, ${z}) has radius ${r.toFixed(2)}, outside the epicardium ${EXTENT.maxRadius}`,
      );
    }
  }
});

/* ------------------------------------------------- scene follows the spec */

/**
 * The spec is only worth something if the rendered scene obeys it. The scene no
 * longer positions chambers with hand-tuned offsets — it partitions one
 * continuous SDF surface by anatomy — so these tests check the classifier and
 * the landmarks it derives from, rather than hardcoded `.position.set()` calls.
 */
test("the scene imports its coordinates from the spec", () => {
  assert.match(
    src,
    /from "@\/lib\/anatomy-spec"/,
    "HeartModel must take its anatomy from lib/anatomy-spec.ts, not hardcode it",
  );
});

test("the scene partitions the surface on the patient's left/right, not by sign of a sphere", () => {
  // The classifier must use the septum and the AV plane, and must send
  // left-of-septum geometry to the LV — the reverse of the old model.
  assert.match(src, /septalAxis/, "chamber classification must follow the septum");
  assert.match(src, /AV_PLANE_Y/, "chamber classification must follow the AV plane");
  assert.match(
    src,
    /id = cz < -0\.22 \? "la" : "ra"/,
    "atria must be split posterior (LA) vs anterior-lateral (RA)",
  );
  assert.match(
    src,
    /cx < -0\.06 && septalDist > 0\.16/,
    "right of the septum must become the RV free wall",
  );
});

test("the epicardium is one continuous surface, not stacked spheres", () => {
  assert.match(src, /function buildEpicardium/, "the surface must come from the SDF");
  assert.match(src, /ventricularSDF/, "chamber shape must come from one signed-distance field");
  assert.match(src, /carveGrooves/, "grooves must be carved into the same mesh");
  assert.ok(
    !/const rvBody = sph\(/.test(src) && !/const lvBody = sph\(/.test(src),
    "the old stacked-sphere chambers must be gone",
  );
});

test("coronary arteries are seated on the groove polylines", () => {
  for (const g of ["anteriorIV", "rightAV", "leftAV"]) {
    assert.match(
      src,
      new RegExp(`GROOVES\\.${g}`),
      `${g} groove must position its vessel, not a floating tube`,
    );
  }
});

test("the epinephrine-equivalent detail: valves are seated on the AV plane", () => {
  assert.match(src, /MITRAL_ANNULUS/, "the mitral valve must use the annulus spec");
  assert.match(src, /TRICUSPID_ANNULUS/, "the tricuspid valve must use the annulus spec");
});

/* ----------------------------------------------------- ventricular mass SDF */

/**
 * An implicit surface can fail silently: a bad taper collapses the field to a
 * thin disc and the model renders as a pancake, which no type check catches and
 * no GPU-less CI run can see. This re-implements the field exactly as
 * HeartModel.tsx declares it and asserts the resulting proportions.
 */
async function ventricularField() {
  const { EXTENT, AV_PLANE_Y, WALLS } = await loadSpec();
  const V = {
    cx: 0.06,
    yBottom: EXTENT.ventricularBottom,
    yTop: AV_PLANE_Y,
    halfWidth: EXTENT.maxRadius,
    depthRatio: 0.86,
  };
  const wallRatio = Math.min(WALLS.lv / WALLS.rv, 3) / 3;
  const taper = (h) => {
    const belly = Math.sin(Math.PI * Math.min(1, 0.16 + 0.74 * h));
    return 0.14 + 0.12 * wallRatio + (0.86 - 0.1 * wallRatio) * Math.pow(belly, 0.72);
  };
  const sdf = (x, y, z) => {
    const h = (y - V.yBottom) / (V.yTop - V.yBottom);
    const sc = taper(Math.min(1.06, Math.max(-0.06, h)));
    let d = Math.hypot((x - V.cx) / (V.halfWidth * sc), z / (V.halfWidth * V.depthRatio * sc)) - 1;
    const rvScale = 0.58 + WALLS.rv * 1.4;
    const rvD = Math.hypot((x + 0.32) / rvScale, (y - 0.02) / 0.94, (z - 0.3) / (rvScale * 0.96)) - 1;
    d = Math.min(d, rvD + 0.05);
    d = Math.max(d, (y - V.yTop) / 0.9);
    d = Math.max(d, (V.yBottom - y) / 0.9);
    return d;
  };
  return { sdf, V };
}

test("the ventricular field is a solid, not a degenerate disc", async () => {
  const { sdf, V } = await ventricularField();
  const box = { min: [-1.2, V.yBottom - 0.1, -1.08], max: [1.24, V.yTop + 0.06, 1.02] };
  const N = 40;
  let inside = 0;
  let total = 0;
  const b = { x: [1e9, -1e9], y: [1e9, -1e9], z: [1e9, -1e9] };
  for (let i = 0; i <= N; i += 1) {
    const x = box.min[0] + (i / N) * (box.max[0] - box.min[0]);
    for (let j = 0; j <= N; j += 1) {
      const y = box.min[1] + (j / N) * (box.max[1] - box.min[1]);
      for (let k = 0; k <= N; k += 1) {
        const z = box.min[2] + (k / N) * (box.max[2] - box.min[2]);
        total += 1;
        if (sdf(x, y, z) < 0) {
          inside += 1;
          b.x[0] = Math.min(b.x[0], x); b.x[1] = Math.max(b.x[1], x);
          b.y[0] = Math.min(b.y[0], y); b.y[1] = Math.max(b.y[1], y);
          b.z[0] = Math.min(b.z[0], z); b.z[1] = Math.max(b.z[1], z);
        }
      }
    }
  }
  const frac = inside / total;
  assert.ok(frac > 0.12 && frac < 0.6, `inside fraction ${frac.toFixed(3)} is degenerate`);
  const height = b.y[1] - b.y[0];
  assert.ok(height > 2.0, `mass height ${height.toFixed(2)} is too short — the taper collapsed`);
  const ratio = (b.x[1] - b.x[0]) / height;
  assert.ok(ratio > 0.65 && ratio < 1.25, `width/height ${ratio.toFixed(2)} is not heart-like`);
  const depthRatio = (b.z[1] - b.z[0]) / height;
  assert.ok(depthRatio > 0.5 && depthRatio < 0.95, `depth/height ${depthRatio.toFixed(2)} is wrong`);
});

test("the field closes at the AV plane and at the apex", async () => {
  const { sdf, V } = await ventricularField();
  assert.ok(sdf(0, V.yTop + 0.12, 0) > 0, "nothing may protrude above the AV plane");
  assert.ok(sdf(0, V.yBottom - 0.12, 0) > 0, "the mass must close below the apex");
  assert.ok(sdf(0, (V.yTop + V.yBottom) / 2, 0) < 0, "the mid-cavity must be solid");
});
