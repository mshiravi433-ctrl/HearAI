/**
 * Contract tests for the dermatology deep-dive layer.
 *
 * These do not check medicine — they check the two properties this layer could
 * silently lose and still *look* finished:
 *
 *   1. Provenance. Every claim renders with a source. A claim with no source and
 *      no declared gap is the failure mode that turns a sourced reference into a
 *      confident-looking wall of unsourced text.
 *   2. Honest gaps. Where no source was found the field is marked, not omitted.
 *      An omitted section reads as "nothing to say"; a marked one reads as
 *      "not yet sourced", which is the truthful state.
 *
 * They also enforce that CC BY / CC BY-SA images carry a licence link and that
 * a condition with no photograph of its own is never presented as having one.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const root = new URL("../../../", import.meta.url).pathname;
const deep = JSON.parse(readFileSync(root + "data/seed/dermatology-deep.json", "utf8"));
const images = JSON.parse(readFileSync(root + "data/seed/dermatology-images.json", "utf8"));
const diseases = JSON.parse(readFileSync(root + "data/seed/diseases.json", "utf8"));
const dermSlugs = diseases.filter((d) => /^d0(2[0-7])$/.test(d.id)).map((d) => d.slug);

const GROUPS = ["epidemiology", "histopathology", "tests", "treatment"];

function rowsOf(cond) {
  return GROUPS.flatMap((g) => cond[g] ?? []);
}

test("every dermatology condition in the atlas has a deep-dive entry", () => {
  const covered = new Set(deep.conditions.map((c) => c.slug));
  const missing = dermSlugs.filter((s) => !covered.has(s));
  assert.deepEqual(missing, [], `conditions with no deep dive: ${missing.join(", ")}`);
});

test("every deep-dive slug is a real disease", () => {
  const real = new Set(diseases.map((d) => d.slug));
  const orphaned = deep.conditions.map((c) => c.slug).filter((s) => !real.has(s));
  assert.deepEqual(orphaned, [], `deep-dive entries with no disease record: ${orphaned.join(", ")}`);
});

test("no claim is both unsourced and undeclared", () => {
  // The core invariant: a row either names a source, or admits it has none.
  const offenders = [];
  for (const cond of deep.conditions) {
    for (const row of rowsOf(cond)) {
      if (!row.source && row.verified !== false) {
        offenders.push(`${cond.slug}: ${row.claim_en ?? row.findings_en ?? row.role_en ?? row.line_en ?? "?"}`);
      }
    }
  }
  assert.deepEqual(offenders, [], `unsourced, undeclared claims:\n  ${offenders.join("\n  ")}`);
});

test("declared gaps carry an explanation, not an empty string", () => {
  // A gap is only useful to the reader if it says what is missing and why.
  for (const cond of deep.conditions) {
    for (const row of rowsOf(cond)) {
      if (row.verified === false) {
        const text = row.claim_en ?? row.findings_en ?? row.role_en ?? row.line_en ?? "";
        assert.ok(text.length > 40, `${cond.slug}: gap text is too thin to be informative`);
        assert.equal(row.source, null, `${cond.slug}: a gap must not claim a source`);
      }
    }
  }
});

test("sources point at resolvable identifiers, not bare domains", () => {
  // A citation the reader cannot follow is decoration. DOI or a specific page.
  for (const cond of deep.conditions) {
    for (const row of rowsOf(cond)) {
      if (!row.url) continue;
      const ok = /^https:\/\/doi\.org\/10\.\d{4,9}\/\S+$/.test(row.url) ||
                 /^https:\/\/www\.ncbi\.nlm\.nih\.gov\/books\/NBK\d+\/?$/.test(row.url) ||
                 /^https:\/\/europepmc\.org\/articles\/PMC\d+$/.test(row.url);
      assert.ok(ok, `${cond.slug}: source url is not a resolvable identifier: ${row.url}`);
    }
  }
});

test("both languages are present for every rendered string", () => {
  for (const cond of deep.conditions) {
    for (const row of rowsOf(cond)) {
      for (const suffix of ["en", "fa"]) {
        // Each row renders one body field per group; check the pair for that group.
        const pairs = [["claim_en", "claim_fa"], ["findings_en", "findings_fa"],
                       ["role_en", "role_fa"], ["detail_en", "detail_fa"]];
        for (const [en, fa] of pairs) {
          if (row[en] === undefined) continue;
          assert.ok(row[fa] && String(row[fa]).trim().length > 0,
            `${cond.slug}: ${en} has no ${fa} counterpart`);
        }
      }
    }
    if (cond.duration) {
      assert.ok(cond.duration.text_en && cond.duration.text_fa, `${cond.slug}: duration lacks a language`);
    }
  }
});

test("no Persian field is empty or left as latin filler", () => {
  for (const cond of deep.conditions) {
    for (const row of rowsOf(cond)) {
      const fa = row.claim_fa ?? row.findings_fa ?? row.role_fa ?? row.detail_fa;
      if (fa === undefined) continue;
      assert.ok(/[\u0600-\u06FF]/.test(fa), `${cond.slug}: Persian field contains no Persian characters`);
    }
  }
});

test("every image carries a licence, a licence link and a source page", () => {
  for (const img of images) {
    assert.ok(img.licence, `${img.file}: no licence`);
    assert.match(img.licence_url, /^https:\/\/creativecommons\.org\//,
      `${img.file}: licence link must point at the licence deed`);
    assert.match(img.page, /^https:\/\/commons\.wikimedia\.org\/wiki\/File:/,
      `${img.file}: must link to its Commons page`);
    assert.ok(img.artist && img.artist.trim().length > 0, `${img.file}: no attribution`);
  }
});

test("images are only filed under conditions that actually exist", () => {
  const real = new Set(diseases.map((d) => d.slug));
  for (const img of images) {
    assert.ok(real.has(img.slug), `${img.file}: filed under unknown slug ${img.slug}`);
  }
});

test("the four conditions without a real photo are acknowledged, not faked", async () => {
  // These are the documented content gap. The component must borrow *and label*
  // a related image rather than silently presenting it as the right disease.
  const lib = readFileSync(root + "apps/web/lib/derm-images.ts", "utf8");
  const uncovered = ["dyshidrotic-eczema", "nummular-eczema",
                     "irritant-contact-dermatitis", "drug-induced-dermatitis"];
  const haveOwn = new Set(images.map((i) => i.slug));
  for (const slug of uncovered) {
    assert.ok(!haveOwn.has(slug), `${slug} unexpectedly has an image — update the gap list`);
  }
  for (const slug of uncovered) {
    assert.ok(lib.includes(slug), `${slug}: no fallback declared in derm-images.ts`);
  }
});

test("image format is resolvable through the Commons file-path resolver", () => {
  // Special:FilePath needs the real filename; the format field only affects
  // the SVG case, where the resolver serves the PNG rendering.
  for (const img of images) {
    assert.match(img.file, /\.(jpe?g|png|svg)$/i, `${img.file}: unrecognised extension`);
    assert.ok(img.width > 0 && img.height > 0, `${img.file}: missing pixel dimensions`);
  }
  const svg = images.filter((i) => /\.svg$/i.test(i.file));
  for (const img of svg) {
    assert.equal(img.format, "png", `${img.file}: SVG must declare a raster format for the resolver`);
  }
});

test("the deep-dive never claims a dose", () => {
  // Dose text is only allowed where the repo already verified it. This layer is
  // deliberately dose-free so it cannot drift into unverified posology.
  const doseLike = /\b\d+(\.\d+)?\s?(mg|mcg|µg|g|ml|mL)\b(\/(kg|day|d))?/;
  for (const cond of deep.conditions) {
    for (const row of rowsOf(cond)) {
      const text = [row.claim_en, row.findings_en, row.role_en, row.detail_en].filter(Boolean).join(" ");
      assert.ok(!doseLike.test(text), `${cond.slug}: unverified dose in dossier text — "${text.slice(0, 80)}"`);
    }
  }
});
