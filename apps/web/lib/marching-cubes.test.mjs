/**
 * Tests for the surface polygoniser.
 *
 * These are deliberately geometric rather than textual: the previous version of
 * this code looked right, type-checked, and produced a mesh with thousands of
 * open edges and a fifth of its triangles facing inward. Nothing short of
 * measuring the output catches that.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, writeFileSync, unlinkSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { transpile } from "typescript";

const here = dirname(fileURLToPath(import.meta.url));
let modulePromise;

/** Load the TypeScript module by transpiling it to a temporary file. */
function loadMarchingCubes() {
  if (!modulePromise) {
    const source = readFileSync(join(here, "marching-cubes.ts"), "utf8");
    const target = join(here, "_marching-cubes.generated.mjs");
    writeFileSync(target, transpile(source, { module: 99, target: 99 }));
    modulePromise = import(target).finally(() => {
      // Keep the file until the process exits; unlinking under an active module
      // import is platform-dependent.
    });
  }
  return modulePromise;
}

/** Every edge in a closed manifold is shared by exactly two triangles. */
function countEdgeUses(indices) {
  const uses = new Map();
  for (let i = 0; i < indices.length; i += 3) {
    const t = [indices[i], indices[i + 1], indices[i + 2]];
    for (let k = 0; k < 3; k += 1) {
      const a = t[k];
      const b = t[(k + 1) % 3];
      const key = a < b ? `${a}:${b}` : `${b}:${a}`;
      uses.set(key, (uses.get(key) ?? 0) + 1);
    }
  }
  return uses;
}

function audit(mesh) {
  const { positions, indices } = mesh;
  const uses = countEdgeUses(indices);
  let open = 0;
  let nonManifold = 0;
  for (const count of uses.values()) {
    if (count === 1) open += 1;
    else if (count > 2) nonManifold += 1;
  }

  let volume = 0;
  let degenerate = 0;
  for (let i = 0; i < indices.length; i += 3) {
    const a = indices[i] * 3;
    const b = indices[i + 1] * 3;
    const c = indices[i + 2] * 3;
    const ax = positions[a], ay = positions[a + 1], az = positions[a + 2];
    const bx = positions[b], by = positions[b + 1], bz = positions[b + 2];
    const cx = positions[c], cy = positions[c + 1], cz = positions[c + 2];
    // Signed volume of the tetrahedron with the origin.
    volume +=
      (ax * (by * cz - bz * cy) -
        ay * (bx * cz - bz * cx) +
        az * (bx * cy - by * cx)) / 6;
    const ux = bx - ax, uy = by - ay, uz = bz - az;
    const vx = cx - ax, vy = cy - ay, vz = cz - az;
    const nx = uy * vz - uz * vy;
    const ny = uz * vx - ux * vz;
    const nz = ux * vy - uy * vx;
    if (Math.hypot(nx, ny, nz) < 1e-12) degenerate += 1;
  }

  return { open, nonManifold, volume, degenerate, triangles: indices.length / 3 };
}

/** Fraction of triangles whose winding points away from a radial centre. */
function outwardFraction(mesh) {
  const { positions, indices } = mesh;
  let outward = 0;
  let total = 0;
  for (let i = 0; i < indices.length; i += 3) {
    const a = indices[i] * 3;
    const b = indices[i + 1] * 3;
    const c = indices[i + 2] * 3;
    const ux = positions[b] - positions[a];
    const uy = positions[b + 1] - positions[a + 1];
    const uz = positions[b + 2] - positions[a + 2];
    const vx = positions[c] - positions[a];
    const vy = positions[c + 1] - positions[a + 1];
    const vz = positions[c + 2] - positions[a + 2];
    const nx = uy * vz - uz * vy;
    const ny = uz * vx - ux * vz;
    const nz = ux * vy - uy * vx;
    const length = Math.hypot(nx, ny, nz);
    if (length < 1e-12) continue;
    const cx = (positions[a] + positions[b] + positions[c]) / 3;
    const cy = (positions[a + 1] + positions[b + 1] + positions[c + 1]) / 3;
    const cz = (positions[a + 2] + positions[b + 2] + positions[c + 2]) / 3;
    total += 1;
    if ((nx * cx + ny * cy + nz * cz) / length > 0) outward += 1;
  }
  return total === 0 ? 0 : outward / total;
}

const sphere = (x, y, z) => Math.hypot(x, y, z) - 1;
const torus = (x, y, z) => {
  const ring = Math.hypot(x, y) - 1;
  return Math.hypot(ring, z) - 0.4;
};
const peanut = (x, y, z) =>
  Math.min(Math.hypot(x - 0.55, y, z), Math.hypot(x + 0.55, y, z)) - 0.75;

test("polygonises a sphere into a closed, correctly wound mesh", async () => {
  const { marchingCubes } = await loadMarchingCubes();
  for (const steps of [16, 24, 32, 48]) {
    const mesh = marchingCubes(sphere, [-1.6, -1.6, -1.6], [1.6, 1.6, 1.6], steps);
    const result = audit(mesh);
    const label = `sphere @${steps}: ${result.triangles} triangles`;

    assert.equal(result.open, 0, `${label} — ${result.open} open edges, the surface has holes`);
    assert.equal(
      result.nonManifold,
      0,
      `${label} — ${result.nonManifold} non-manifold edges, the surface folds onto itself`,
    );
    assert.equal(result.degenerate, 0, `${label} — ${result.degenerate} zero-area triangles`);
    assert.ok(
      result.volume > 0,
      `${label} — signed volume ${result.volume.toFixed(3)} is negative, the mesh is inside out`,
    );
    // A tessellated sphere always under-estimates slightly; never by much.
    assert.ok(
      result.volume > 3.9 && result.volume < 4.19,
      `${label} — volume ${result.volume.toFixed(3)} should be near 4.189`,
    );
    assert.equal(
      outwardFraction(mesh),
      1,
      `${label} — some triangles face inward, they will render black`,
    );
  }
});

test("vertices lie on the surface they approximate", async () => {
  const { marchingCubes } = await loadMarchingCubes();
  for (const steps of [24, 48]) {
    const { positions } = marchingCubes(sphere, [-1.6, -1.6, -1.6], [1.6, 1.6, 1.6], steps);
    let worst = 0;
    for (let i = 0; i < positions.length; i += 3) {
      const r = Math.hypot(positions[i], positions[i + 1], positions[i + 2]);
      worst = Math.max(worst, Math.abs(r - 1));
    }
    // One grid cell is 3.2/steps wide, so a correct surface is within that.
    assert.ok(
      worst < (3.2 / steps) * 0.5,
      `@${steps}: a vertex sits ${worst.toFixed(4)} from the surface, more than half a cell`,
    );
  }
});

test("closes a surface with a hole through it", async () => {
  // A torus has genus one: marching cubes has to connect the four-crossing
  // faces consistently or the tunnel tears open along its length.
  const { marchingCubes } = await loadMarchingCubes();
  const mesh = marchingCubes(torus, [-1.8, -1.8, -0.8], [1.8, 1.8, 0.8], 40);
  const result = audit(mesh);
  assert.equal(result.open, 0, `${result.open} open edges along the tunnel`);
  assert.equal(result.nonManifold, 0, `${result.nonManifold} non-manifold edges`);
  assert.ok(result.volume > 0, "inside-out torus");
  assert.ok(
    Math.abs(result.volume - 3.158) < 0.25,
    `volume ${result.volume.toFixed(3)} should be near 3.158`,
  );
});

test("closes a shape that pinches, exercising the ambiguous faces", async () => {
  // Two overlapping spheres create many four-crossing faces, the case a naive
  // implementation resolves differently in neighbouring cells.
  const { marchingCubes } = await loadMarchingCubes();
  const mesh = marchingCubes(peanut, [-1.7, -1.7, -1.7], [1.7, 1.7, 1.7], 44);
  const result = audit(mesh);
  assert.equal(result.open, 0, `${result.open} open edges`);
  assert.equal(result.nonManifold, 0, `${result.nonManifold} non-manifold edges`);
  assert.ok(result.volume > 0, "inside-out mesh");
  assert.equal(outwardFraction(mesh), 1, "some triangles face inward");
});

test("handles an empty and a full region without producing geometry", async () => {
  const { marchingCubes } = await loadMarchingCubes();
  const empty = marchingCubes(() => 1, [-1, -1, -1], [1, 1, 1], 8);
  assert.equal(empty.triangleCount, 0, "a field with no surface must produce no triangles");
  const full = marchingCubes(() => -1, [-1, -1, -1], [1, 1, 1], 8);
  assert.equal(full.triangleCount, 0, "a field that is solid everywhere must produce no triangles");
});

test("the scene uses this polygoniser and not a private copy", () => {
  const scene = readFileSync(join(here, "..", "components", "HeartModel.tsx"), "utf8");
  assert.match(
    scene,
    /from\s+["']@\/lib\/marching-cubes["']/,
    "HeartModel must import the tested polygoniser",
  );
  // The wrapper may exist, but the sampling and table lookup must not: that is
  // what drifted when the two copies lived apart.
  for (const forbidden of ["const CASE_TABLE", "EDGE_AXIS", "CUBE_EDGES", "placeVertex"]) {
    assert.ok(
      !scene.includes(forbidden),
      `HeartModel still carries its own marching-cubes internals (${forbidden})`,
    );
  }
});
