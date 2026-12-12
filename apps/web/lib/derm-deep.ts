import raw from "../../../data/seed/dermatology-deep.json";

/**
 * Deep dermatology content: epidemiology, histopathology, tests, duration and
 * treatment protocol for the eight dermatology conditions in the atlas.
 *
 * Provenance contract — every entry carries `source` and, where one exists,
 * `url`. Entries with `verified: false` are *declared gaps*: the field was left
 * empty rather than filled with recalled text. The UI must show them as gaps,
 * not hide them, because a silently missing section reads as "nothing to say"
 * when it actually means "not yet sourced".
 */

export type SourcedRow = {
  claim_en?: string;
  claim_fa?: string;
  stage_en?: string;
  stage_fa?: string;
  findings_en?: string;
  findings_fa?: string;
  test_en?: string;
  test_fa?: string;
  role_en?: string;
  role_fa?: string;
  line_en?: string;
  line_fa?: string;
  detail_en?: string;
  detail_fa?: string;
  source: string | null;
  url: string | null;
  year?: number;
  verified?: boolean;
  caveat_en?: string;
  caveat_fa?: string;
};

export type DurationBlock = {
  text_en: string;
  text_fa: string;
  source: string;
  url: string | null;
  verified?: boolean;
};

export type DeepCondition = {
  slug: string;
  epidemiology?: SourcedRow[];
  histopathology?: SourcedRow[];
  tests?: SourcedRow[];
  duration?: DurationBlock;
  treatment?: SourcedRow[];
};

const DATA = raw as {
  version: string;
  verification_note_en: string;
  verification_note_fa: string;
  conditions: DeepCondition[];
};

export const DEEP_VERSION = DATA.version;
export const DEEP_NOTE_EN = DATA.verification_note_en;
export const DEEP_NOTE_FA = DATA.verification_note_fa;

const BY_SLUG = new Map(DATA.conditions.map((c) => [c.slug, c]));

export function deepFor(slug: string): DeepCondition | undefined {
  return BY_SLUG.get(slug);
}

export function deepSlugs(): string[] {
  return [...BY_SLUG.keys()];
}

/** Count of claims that carry a resolvable source — used by the coverage badge. */
export function sourcedCount(c: DeepCondition): number {
  let n = 0;
  for (const group of [c.epidemiology, c.histopathology, c.tests, c.treatment]) {
    for (const row of group ?? []) if (row.source) n += 1;
  }
  if (c.duration?.source) n += 1;
  return n;
}

/** Claims explicitly left blank because no source was found. */
export function gapCount(c: DeepCondition): number {
  let n = 0;
  for (const group of [c.epidemiology, c.histopathology, c.tests, c.treatment]) {
    for (const row of group ?? []) if (row.verified === false) n += 1;
  }
  if (c.duration?.verified === false) n += 1;
  return n;
}
