"use client";

import { useLang } from "./LangProvider";
import { Section } from "./Section";
import {
  imageSrc,
  imagesFor,
  hasOwnImage,
  IMAGE_FALLBACK,
  type DermImage,
} from "@/lib/derm-images";
import {
  deepFor,
  gapCount,
  sourcedCount,
  DEEP_NOTE_EN,
  DEEP_NOTE_FA,
  type SourcedRow,
} from "@/lib/derm-deep";

/**
 * Clinical images for a condition.
 *
 * Two rules this component exists to enforce:
 *  1. Attribution is rendered *with* the image, not in a footer somewhere. CC BY
 *     and CC BY-SA both require it, and a credit the reader never scrolls to is
 *     not a credit.
 *  2. A condition with no genuine photo says so. It must not quietly borrow a
 *     neighbour's picture and let the reader assume it is the right disease —
 *     especially in dermatology, where the image is most of the diagnosis.
 */
export function ConditionImages({ slug }: { slug: string }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const own = imagesFor(slug);
  const fallbackSlug = IMAGE_FALLBACK[slug];
  const shown = own.length > 0 ? own : fallbackSlug ? imagesFor(fallbackSlug) : [];
  const isBorrowed = own.length === 0 && shown.length > 0;

  if (shown.length === 0) return null;

  return (
    <Section
      title={fa ? "تصاویر بالینی" : "Clinical images"}
      hint={
        fa
          ? "از ویکی‌مدیا کامانز، با مجوز آزاد و ارجاع اجباری"
          : "Wikimedia Commons, free licence, attribution required"
      }
    >
      {isBorrowed && (
        <div className="mb-3 rounded-lg border border-amber-400/25 bg-amber-400/[0.06] px-3 py-2">
          <p className="text-[12px] leading-relaxed text-amber-200/90">
            {fa
              ? "برای این تشخیص هنوز عکس با مجوز آزاد پیدا نشده است. تصویر زیر مربوط به الگوی اگزمایی نزدیک است، نه خود این بیماری — آن را با تشخیص قطعی اشتباه نگیرید. عکس‌ها فقط با ذکر منبع نمایش داده می‌شوند."
              : "No licence-cleared photograph of this diagnosis has been found yet. The image below shows a related eczematous pattern, not this disease itself — do not read it as confirmatory. Images are only shown with full attribution."}
          </p>
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-2">
        {shown.map((img) => (
          <figure key={img.page} className="overflow-hidden rounded-lg border border-white/[0.06] bg-white/[0.02]">
            {/* Hotlinked via Commons Special:FilePath — the build sandbox has no
                egress to upload.wikimedia.org, so bytes cannot be vendored. */}
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={imageSrc(img, 640)}
              alt={fa ? img.caption_fa : img.caption_en}
              width={img.width}
              height={img.height}
              loading="lazy"
              className="aspect-[4/3] w-full bg-slate-900/40 object-contain"
            />
            <figcaption className="space-y-1.5 px-3 py-2.5">
              <p className="text-[12px] leading-relaxed text-slate-300">
                {fa ? img.caption_fa : img.caption_en}
              </p>
              <Attribution img={img} fa={fa} />
            </figcaption>
          </figure>
        ))}
      </div>

      <p className="mt-2.5 text-[11px] leading-relaxed text-slate-500">
        {fa
          ? "توصیف تصویر فقط بر پایهٔ توضیح خود فایل در کامانز نوشته شده است؛ دقت تصویری به‌طور مستقل تأیید نشده است. در محیط پیش‌نمایش بدون شبکه، تصویر بارگذاری نمی‌شود اما ارجاع و مجوز نمایش داده می‌شود."
          : "Captions reflect each file's own Commons description; visual accuracy was not independently verified. In the offline preview the picture will not load, but the attribution and licence still render."}
      </p>
    </Section>
  );
}

function Attribution({ img, fa }: { img: DermImage; fa: boolean }) {
  return (
    <p className="text-[10.5px] leading-relaxed text-slate-500">
      {fa ? "اثر" : "By"} {img.artist}
      {" · "}
      <a
        href={img.licence_url}
        target="_blank"
        rel="noopener noreferrer license"
        className="text-cyan-400/80 underline decoration-dotted underline-offset-2 transition hover:text-cyan-300"
      >
        {img.licence}
      </a>
      {" · "}
      <a
        href={img.page}
        target="_blank"
        rel="noopener noreferrer"
        className="text-slate-400 underline decoration-dotted underline-offset-2 transition hover:text-slate-300"
      >
        {fa ? "صفحهٔ فایل" : "file page"}
      </a>
      {" · "}
      {fa ? "بدون تغییر" : "no changes made"}
    </p>
  );
}

/**
 * The sourced deep-dive sections: epidemiology, histopathology, tests, duration
 * and treatment protocol.
 *
 * Every row discloses its citation inline. The provenance note at the top is not
 * decoration — it states that claims were checked against fetched abstracts and
 * that blank fields are gaps rather than omissions.
 */
export function ConditionDeepDive({ slug }: { slug: string }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const deep = deepFor(slug);
  if (!deep) return null;

  const sourced = sourcedCount(deep);
  const gaps = gapCount(deep);

  return (
    <>
      <div className="rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="chip font-mono">
            {sourced} {fa ? "ادعای منبع‌دار" : "sourced claims"}
          </span>
          {gaps > 0 && (
            <span className="chip border-amber-400/30 font-mono text-amber-300/90">
              {gaps} {fa ? "شکاف اعلام‌شده" : "declared gap"}
            </span>
          )}
        </div>
        <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
          {fa ? DEEP_NOTE_FA : DEEP_NOTE_EN}
        </p>
      </div>

      <Rows
        title={fa ? "اپیدمیولوژی" : "Epidemiology"}
        rows={deep.epidemiology}
        enKey="claim_en"
        faKey="claim_fa"
        fa={fa}
      />
      <Rows
        title={fa ? "آسیب‌شناسی بافتی" : "Histopathology"}
        rows={deep.histopathology}
        enKey="findings_en"
        faKey="findings_fa"
        stageEn="stage_en"
        stageFa="stage_fa"
        fa={fa}
      />
      <Rows
        title={fa ? "آزمایش‌ها و بررسی" : "Tests and work-up"}
        rows={deep.tests}
        enKey="role_en"
        faKey="role_fa"
        stageEn="test_en"
        stageFa="test_fa"
        fa={fa}
      />

      {deep.duration && (
        <Section title={fa ? "مدت و سیر بیماری" : "Duration and course"}>
          <div className="rounded-lg border border-white/[0.06] bg-white/[0.02] p-3">
            <p className="text-[12.5px] leading-relaxed text-slate-300">
              {fa ? deep.duration.text_fa : deep.duration.text_en}
            </p>
            <Citation source={deep.duration.source} url={deep.duration.url} fa={fa} />
          </div>
        </Section>
      )}

      <Rows
        title={fa ? "پروتکل درمان" : "Treatment protocol"}
        rows={deep.treatment}
        enKey="detail_en"
        faKey="detail_fa"
        stageEn="line_en"
        stageFa="line_fa"
        fa={fa}
      />

      <p className="rounded-lg border border-amber-400/20 bg-amber-400/[0.04] px-3 py-2.5 text-[11.5px] leading-relaxed text-amber-200/80">
        {fa
          ? "این بخش جمع‌بندی منابع آزاد است، نه بازتولید کتاب درسی. دوزها تنها وقتی نمایش داده می‌شوند که در مخزن تأیید شده باشند؛ در غیر این صورت «تأییدنشده — برچسب محصول را بخوانید» علامت می‌خورد. هیچ‌کدام از این محتوا جایگزین قضاوت بالینی نیست."
          : "This section synthesises open sources; it does not reproduce any textbook. Doses appear only where already verified in the repository — otherwise they carry an \u201cunverified, read the product label\u201d tag. None of this substitutes for clinical judgement."}
      </p>
    </>
  );
}

function Rows({
  title,
  rows,
  enKey,
  faKey,
  stageEn,
  stageFa,
  fa,
}: {
  title: string;
  rows?: SourcedRow[];
  enKey: keyof SourcedRow;
  faKey: keyof SourcedRow;
  stageEn?: keyof SourcedRow;
  stageFa?: keyof SourcedRow;
  fa: boolean;
}) {
  if (!rows || rows.length === 0) return null;

  return (
    <Section title={title}>
      <div className="space-y-2">
        {rows.map((row, i) => {
          const isGap = row.verified === false;
          const body = (fa ? row[faKey] : row[enKey]) as string | undefined;
          const heading = stageEn
            ? ((fa ? row[stageFa!] : row[stageEn]) as string | undefined)
            : undefined;

          if (isGap) {
            return (
              <div
                key={i}
                className="rounded-lg border border-dashed border-amber-400/30 bg-amber-400/[0.04] p-3"
              >
                <p className="text-[12px] font-semibold text-amber-300/90">
                  {fa ? "شکاف: منبع آزادی یافت نشد" : "Gap: no open source found"}
                </p>
                <p className="mt-1 text-[12px] leading-relaxed text-amber-200/70">{body}</p>
              </div>
            );
          }

          return (
            <div key={i} className="rounded-lg border border-white/[0.06] bg-white/[0.02] p-3">
              {heading && (
                <p className="text-[12px] font-semibold uppercase tracking-wider text-mint-400/90">
                  {heading}
                </p>
              )}
              <p className={`text-[12.5px] leading-relaxed text-slate-300 ${heading ? "mt-1" : ""}`}>
                {body}
              </p>
              {row.caveat_en && (
                <p className="mt-1.5 text-[11px] leading-relaxed text-slate-500">
                  {fa ? row.caveat_fa : row.caveat_en}
                </p>
              )}
              <Citation source={row.source} url={row.url} fa={fa} />
            </div>
          );
        })}
      </div>
    </Section>
  );
}

function Citation({
  source,
  url,
  fa,
}: {
  source: string | null;
  url: string | null;
  fa: boolean;
}) {
  if (!source) return null;
  return (
    <p className="mt-1.5 text-[10.5px] leading-relaxed text-slate-500">
      <span className="text-slate-600">{fa ? "منبع: " : "Source: "}</span>
      {url ? (
        <a
          href={url}
          target="_blank"
          rel="noopener noreferrer"
          className="underline decoration-dotted underline-offset-2 transition hover:text-slate-300"
        >
          {source}
        </a>
      ) : (
        source
      )}
    </p>
  );
}
