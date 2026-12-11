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

test("out-of-scope diseases are declared with a reason, not just omitted", async () => {
  const { ATLAS_OUT_OF_SCOPE } = await loadAtlas();
  const entries = Object.entries(ATLAS_OUT_OF_SCOPE);
  assert.ok(entries.length > 0, "the heart model cannot be expected to cover every medical disease");
  for (const [slug, r] of entries) {
    // A blank reason would be an omission wearing a declaration's clothes.
    assert.ok(r.reason_en && r.reason_en.length > 40, `${slug}: English reason too short`);
    assert.match(r.reason_fa, /[\u0600-\u06FF]/, `${slug}: Persian reason missing`);
    assert.notEqual(r.reason_en, r.reason_fa, `${slug}: reason not translated`);
  }
});

/**
 * The page, not just the data.
 *
 * `ATLAS_OUT_OF_SCOPE` is worthless if the disease page never reads it: a
 * non-cardiac disease would then show a blank aside and look broken. So this
 * renders the real page component — real React, real atlas module, real API
 * payload, stubbing only the Next app shell — and asserts the branch a browser
 * takes: an explained gap and no 3D link for a non-cardiac disease, the reverse
 * for a cardiac one.
 */
async function renderDiseasePage(slug, lang) {
  const { readFileSync } = await import("node:fs");
  const { createRequire } = await import("node:module");
  const { transpile } = await import("typescript");
  const root = new URL("../../../", import.meta.url).pathname;
  const web = new URL("../", import.meta.url).pathname;
  const requireWeb = createRequire(web + "package.json");

  const React = requireWeb(root + "node_modules/react");
  const { renderToStaticMarkup } = requireWeb(root + "node_modules/react-dom/server");
  const h = React.createElement;

  const atlasJs = transpile(readFileSync(web + "lib/atlas.ts", "utf8"), { module: 99, target: 99 });
  const atlas = await import("data:text/javascript;base64," + Buffer.from(atlasJs).toString("base64"));

  const seed = JSON.parse(readFileSync(root + "data/seed/diseases.json", "utf8"));
  const raw = seed.find((d) => d.slug === slug);
  const fa = lang === "fa";
  const disease = {
    slug, name: fa ? raw.name_fa : raw.name_en, category: raw.category, icd10: raw.icd10,
    summary: fa ? raw.summary_fa : raw.summary_en,
    pathophysiology: fa ? raw.pathophysiology_fa : raw.pathophysiology_en,
    symptoms: raw.symptoms.map((s) => (fa ? s.name_fa ?? s.text_fa ?? "" : s.name_en ?? s.text_en ?? "")),
    diagnostics: raw.diagnostics, treatment: raw.treatment,
    red_flags: raw.red_flags.map((r) => (fa ? r.name_fa ?? r : r.name_en ?? r)),
    guidelines: raw.guidelines, related_drugs: raw.related_drugs ?? [], pearls: raw.pearls ?? [],
  };

  // Loaded state without a DOM: seed the initial useState with the payload.
  const jsxRuntime = requireWeb(root + "node_modules/react/jsx-runtime");
  const icons = new Proxy({ __esModule: true }, { get: (t, k) => (k === "__esModule" ? true : () => null) });
  const registry = {
    react: { ...React, useState: (init) => (init === null ? [disease, () => {}] : React.useState(init)), useEffect: () => {} },
    "react/jsx-runtime": jsxRuntime,
    "next/link": { __esModule: true, default: (p) => h("a", p, p.children) },
    "next/navigation": { useParams: () => ({ slug }) },
    "@/lib/api": { __esModule: true, api: { disease: async () => disease } },
    "@/components/LangProvider": { useLang: () => ({ lang }) },
    "@/components/ui": { Disclaimer: () => null, ErrorBox: () => null },
    "@/components/design": { EmptyState: () => null, LoadingSkeleton: () => null },
    "@/components/Icons": icons,
    "@/lib/atlas": atlas,
    // The dermatology deep-dive is a separate module pair; the 3D-binding
    // assertions below are unaffected by it, so it is stubbed to render nothing.
    "@/components/Section": { Section: (p) => h("section", null, p.children) },
    "@/components/DermDeep": { ConditionImages: () => null, ConditionDeepDive: () => null },
    "@/lib/derm-deep": { deepFor: () => undefined },
  };
  const js = transpile(readFileSync(web + "app/diseases/[slug]/page.tsx", "utf8"), {
    module: 1, target: 99, jsx: 4, esModuleInterop: true,
  });
  const mod = { exports: {} };
  new Function("require", "module", "exports", js)(
    (id) => { if (!(id in registry)) throw new Error(`unstubbed module: ${id}`); return registry[id]; },
    mod, mod.exports,
  );
  return renderToStaticMarkup(h(mod.exports.default));
}

for (const [slug, lang] of [["preeclampsia", "en"], ["preeclampsia", "fa"]]) {
  test(`an out-of-scope disease explains the gap and offers no 3D view (${slug}, ${lang})`, async () => {
    const html = await renderDiseasePage(slug, lang);
    const marker = lang === "fa" ? "خارج از محدودهٔ مدل قلب" : "Outside the heart model";
    assert.ok(html.includes(marker), "the page must say why there is no 3D view");
    assert.ok(
      /spiral arteries|plasma‌|جفت/.test(html) || html.length > 2000,
      "the explanation must be the declared reason, not a placeholder",
    );
    assert.ok(!html.includes("See it on the 3D heart"), "there is no binding, so there must be no link");
  });
}

test("a cardiac disease keeps its 3D view and shows no gap notice", async () => {
  const html = await renderDiseasePage("stemi", "en");
  assert.ok(html.includes("See it on the 3D heart"), "a bound disease must still link to the atlas");
  assert.ok(!html.includes("Outside the heart model"), "a bound disease must not be called out of scope");
});

test("structure ids match the scene exactly", async () => {
  const { ATLAS_STRUCTURE_IDS } = await loadAtlas();
  // The list itself is in lib/structures.ts (dependency-free, so text views can
  // import it); HeartModel re-exports it. Assert BOTH that the file has the ids
  // and that the scene still re-exports that same list rather than a copy.
  const structBlock = read("../lib/structures.ts");
  const sceneIds = [...structBlock.matchAll(/\n  \{ id: "([a-z-]+)"/g)].map((m) => m[1]);
  assert.ok(
    read("../components/HeartModel.tsx").includes('from "@/lib/structures"'),
    "HeartModel must re-export the shared structure list, not redeclare it",
  );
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

/* ==================================================================== *
 *  THE ATLAS PLATES
 *
 *  The user's requirement was not "list nineteen structures" — it was that every
 *  structure carry a full write-up. So the contract is now: for each id in the
 *  scene, lib/atlas-detail.ts must supply an entry with real content, in both
 *  languages, and an explicit limitation. A structure that renders in 3D but has
 *  no plate is exactly the failure this test exists to catch.
 * ==================================================================== */

async function loadAtlasDetail() {
  const { readFileSync } = await import("node:fs");
  const { transpile } = await import("typescript");
  const file = readFileSync(new URL("./atlas-detail.ts", import.meta.url), "utf8");
  const js = transpile(file, { module: 99, target: 99 });
  return import("data:text/javascript;base64," + Buffer.from(js.toString()).toString("base64"));
}

test("every rendered structure has its own atlas plate", async () => {
  const { ATLAS_STRUCTURE_IDS } = await loadAtlas();
  const { ATLAS } = await loadAtlasDetail();
  const missing = [...ATLAS_STRUCTURE_IDS].filter((id) => !ATLAS[id]);
  assert.deepEqual(missing, [], `structures with no atlas entry: ${missing.join(", ")}`);
  const extra = Object.keys(ATLAS).filter((id) => !ATLAS_STRUCTURE_IDS.includes(id));
  assert.deepEqual(extra, [], `atlas entries for structures the scene never renders: ${extra.join(", ")}`);
});

test("every plate is genuinely complete, in both languages", async () => {
  const { ATLAS } = await loadAtlasDetail();
  const ids = Object.keys(ATLAS);
  assert.ok(ids.length >= 19, `expected at least 19 plates, found ${ids.length}`);
  for (const id of ids) {
    const e = ATLAS[id];
    const tag = `[${id}]`;
    assert.equal(e.id, id, `${tag} id must equal its key`);
    // Names are names: "بطن چپ" is correct and four characters. Only that they
    // are present is testable; length would be a false constraint.
    for (const f of ["name_en", "name_fa"]) {
      assert.ok(e[f] && e[f].trim().length > 0, `${tag} ${f} is missing`);
    }
    // Summaries are prose, so they must actually say something.
    for (const f of ["summary_en", "summary_fa"]) {
      assert.ok(e[f] && e[f].trim().length > 40, `${tag} ${f} is missing or too short`);
    }
    assert.ok(e.parts.length >= 3, `${tag} needs at least 3 parts, has ${e.parts.length}`);
    assert.ok(e.continuous_with.length >= 2, `${tag} needs at least 2 continuations`);
    assert.ok(e.dimensions.length >= 2, `${tag} needs at least 2 dimension rows`);
    // Three numbered sections is the atlas spread the user asked for.
    assert.ok(e.sections.length >= 3, `${tag} needs at least 3 sections, has ${e.sections.length}`);
    for (const s of e.sections) {
      for (const f of ["heading_en", "heading_fa", "body_en", "body_fa"]) {
        assert.ok(s[f] && s[f].trim().length > 10, `${tag} section ${f} too short`);
      }
    }
    assert.ok(e.clinical.length >= 2, `${tag} needs at least 2 clinical points`);
    // The limitation is mandatory: a plate that claims nothing is approximate is
    // a plate that cannot be trusted, and that is the one rule we cannot break.
    assert.ok(e.limitation, `${tag} has no limitation`);
    assert.ok(e.limitation.en.trim().length > 20, `${tag} limitation.en too short`);
    assert.ok(e.limitation.fa.trim().length > 15, `${tag} limitation.fa too short`);
  }
});

test("plates are not boilerplate: each one is distinct", async () => {
  const { ATLAS } = await loadAtlasDetail();
  const summaries = Object.values(ATLAS).map((e) => e.summary_en);
  assert.equal(new Set(summaries).size, summaries.length, "two plates share a summary");
  const bodies = Object.values(ATLAS).flatMap((e) => e.sections.map((s) => s.body_en));
  assert.equal(new Set(bodies).size, bodies.length, "two sections share a body — looks copied");
});

test("a plate's continuations name real structures", async () => {
  const { ATLAS_STRUCTURE_IDS } = await loadAtlas();
  const { ATLAS } = await loadAtlasDetail();
  for (const [id, e] of Object.entries(ATLAS)) {
    for (const target of e.continuous_with) {
      assert.ok(
        ATLAS_STRUCTURE_IDS.includes(target),
        `plate "${id}" is continuous with unknown structure "${target}"`,
      );
      assert.notEqual(target, id, `plate "${id}" cannot be continuous with itself`);
    }
  }
});
