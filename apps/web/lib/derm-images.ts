import raw from "../../../data/seed/dermatology-images.json";

/**
 * Clinical images for the dermatology vertical.
 *
 * Licence policy — every image here comes from Wikimedia Commons and is
 * reusable, but the licences are not uniform:
 *   - CC BY / CC BY-SA  → attribution, licence name + link, and an indication
 *     that no changes were made, are all required.
 *   - CC0               → no condition is imposed; we credit anyway.
 *
 * Images are hotlinked through Commons' Special:FilePath resolver rather than
 * vendored, because the build environment has no egress to upload.wikimedia.org.
 * That means the preview iframe (no network) will show the attribution block
 * without the picture — an accepted, documented limitation, not a bug.
 *
 * Captions describe only what each file's own Commons description states. The
 * photo itself was never visually verified in this environment.
 */

export type DermImage = {
  slug: string;
  file: string;
  caption_en: string;
  caption_fa: string;
  artist: string;
  licence: string;
  licence_url: string;
  page: string;
  width: number;
  height: number;
  format?: string;
};

const IMAGES = raw as DermImage[];

/** Commons' own thumbnail resolver — permitted for hotlinking. */
export function imageSrc(img: DermImage, width = 640): string {
  const name = img.file.replaceAll(" ", "_");
  return `https://commons.wikimedia.org/wiki/Special:FilePath/${encodeURIComponent(name)}?width=${width}`;
}

export function imagesFor(slug: string): DermImage[] {
  return IMAGES.filter((i) => i.slug === slug);
}

/** Slug → slug of the nearest condition that does have a licence-cleared photo. */
export const IMAGE_FALLBACK: Record<string, string> = {
  "dyshidrotic-eczema": "atopic-dermatitis",
  "nummular-eczema": "atopic-dermatitis",
  "irritant-contact-dermatitis": "allergic-contact-dermatitis",
  "drug-induced-dermatitis": "allergic-contact-dermatitis",
};

/** Conditions for which no genuine photo exists yet — say so, do not substitute silently. */
export function hasOwnImage(slug: string): boolean {
  return imagesFor(slug).length > 0;
}

export const IMAGE_SLUGS = [...new Set(IMAGES.map((i) => i.slug))];
