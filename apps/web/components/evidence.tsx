"use client";

/**
 * Evidence display primitives for the reference layer.
 *
 * The whole point of this file is that a medical claim never appears without the
 * thing that supports it. Four components, used everywhere a relationship or a
 * recommendation is shown:
 *
 *   <TierBadge>      how strongly the relationship is supported
 *   <CertaintyTag>   *how* it is supported — mechanism, cause, or correlation
 *   <CitationChip>   the actual document, linked to the publisher
 *   <EvidenceStack>  all of the above, for one claim
 *
 * The colours are deliberately muted. Established evidence should read as calm,
 * not as a green light: this is a reference work, not a scoreboard.
 */

import Link from "next/link";
import { useLang } from "@/components/LangProvider";
import type { GraphEvidenceDoc } from "@/lib/types";

/* ------------------------------------------------------------------ tiers */

export const TIER_ORDER = ["established", "supported", "emerging", "hypothesis"] as const;
export type Tier = (typeof TIER_ORDER)[number];

const TIER_STYLE: Record<string, { ring: string; text: string; bg: string; dot: string }> = {
  established: {
    ring: "border-emerald-400/30",
    text: "text-emerald-300",
    bg: "bg-emerald-400/10",
    dot: "#34d399",
  },
  supported: {
    ring: "border-sky-400/30",
    text: "text-sky-300",
    bg: "bg-sky-400/10",
    dot: "#38bdf8",
  },
  emerging: {
    ring: "border-amber-400/30",
    text: "text-amber-300",
    bg: "bg-amber-400/10",
    dot: "#fbbf24",
  },
  hypothesis: {
    ring: "border-rose-400/30",
    text: "text-rose-300",
    bg: "bg-rose-400/10",
    dot: "#fb7185",
  },
};

const TIER_LABEL: Record<string, { en: string; fa: string }> = {
  established: { en: "Established", fa: "مستند" },
  supported: { en: "Supported", fa: "پشتیبانی‌شده" },
  emerging: { en: "Emerging", fa: "در حال شکل‌گیری" },
  hypothesis: { en: "Hypothesis", fa: "فرضیه" },
};

export function TierBadge({ tier, size = "sm" }: { tier: string; size?: "sm" | "xs" }) {
  const { lang } = useLang();
  const style = TIER_STYLE[tier] ?? TIER_STYLE.hypothesis;
  const label = TIER_LABEL[tier] ?? { en: tier, fa: tier };
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border ${style.ring} ${style.bg} ${style.text} ${
        size === "xs" ? "px-1.5 py-[1px] text-[9.5px]" : "px-2 py-0.5 text-[10.5px]"
      } font-medium`}
      title={
        lang === "fa"
          ? "سطح شواهد برای این رابطه، نه اهمیت آن"
          : "Evidence for this relationship, not its importance"
      }
    >
      <span className="inline-block h-1 w-1 rounded-full" style={{ background: style.dot }} />
      {lang === "fa" ? label.fa : label.en}
    </span>
  );
}

/* -------------------------------------------------------------- certainty */

const CERTAINTY_LABEL: Record<string, { en: string; fa: string; hint: { en: string; fa: string } }> = {
  mechanistic: {
    en: "Mechanism",
    fa: "مکانیسم",
    hint: {
      en: "The causal pathway is understood in physiological terms.",
      fa: "مسیر علّی در سطح فیزیولوژی شناخته شده است.",
    },
  },
  causal: {
    en: "Causal",
    fa: "علّی",
    hint: {
      en: "Intervention studies show that changing the cause changes the outcome.",
      fa: "مطالعات مداخله‌ای نشان می‌دهند تغییر علت، پیامد را تغییر می‌دهد.",
    },
  },
  associational: {
    en: "Association",
    fa: "همبستگی",
    hint: {
      en: "They co-occur, but causation has not been established. Association is not causation.",
      fa: "هم‌زمان دیده می‌شوند، اما علیت اثبات نشده است. همبستگی به معنای علیت نیست.",
    },
  },
};

export function CertaintyTag({ certainty }: { certainty: string }) {
  const { lang } = useLang();
  const label = CERTAINTY_LABEL[certainty] ?? {
    en: certainty,
    fa: certainty,
    hint: { en: "", fa: "" },
  };
  const isAssoc = certainty === "associational";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded border px-1.5 py-[1px] font-mono text-[9.5px] uppercase tracking-wide ${
        isAssoc
          ? "border-amber-400/25 bg-amber-400/[0.07] text-amber-300/90"
          : "border-white/12 bg-white/[0.04] text-slate-400"
      }`}
      title={lang === "fa" ? label.hint.fa : label.hint.en}
    >
      {lang === "fa" ? label.fa : label.en}
    </span>
  );
}

/* -------------------------------------------------------------- citations */

export function CitationChip({ doc, compact }: { doc: GraphEvidenceDoc; compact?: boolean }) {
  const { lang } = useLang();
  const title = lang === "fa" ? doc.short_fa : doc.short_en;
  return (
    <a
      href={doc.url}
      target="_blank"
      rel="noopener noreferrer"
      className="group inline-flex max-w-full items-center gap-1.5 rounded-md border border-white/10 bg-white/[0.03] px-2 py-1 text-[10.5px] text-slate-300 transition hover:border-brand-cyan/40 hover:bg-white/[0.06] hover:text-white"
      title={`${doc.title_en} — ${doc.journal} ${doc.year}${doc.doi ? ` · doi:${doc.doi}` : ""}`}
    >
      <span
        className="inline-block h-1.5 w-1.5 shrink-0 rounded-full"
        style={{ background: doc.is_guideline ? "var(--accent-cyan)" : "var(--accent-violet)" }}
      />
      <span className="truncate">{title}</span>
      {!compact && (
        <span className="shrink-0 font-mono text-[9px] text-slate-600 group-hover:text-slate-400">
          {doc.year}
        </span>
      )}
    </a>
  );
}

/* ------------------------------------------------------------------- stack */

export function EvidenceStack({
  tier,
  certainty,
  documents,
  caveat,
}: {
  tier: string;
  certainty: string;
  documents: GraphEvidenceDoc[];
  caveat?: string;
}) {
  const { lang } = useLang();
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-1.5">
        <TierBadge tier={tier} size="xs" />
        <CertaintyTag certainty={certainty} />
      </div>
      {documents.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {documents.map((doc) => (
            <CitationChip key={doc.id} doc={doc} compact />
          ))}
        </div>
      )}
      {caveat && (
        <p className="text-[11px] leading-relaxed text-amber-300/80">
          <span className="mr-1 font-semibold">⚠</span>
          {caveat}
        </p>
      )}
      {documents.length === 0 && (
        <p className="text-[11px] text-rose-300/80">
          {lang === "fa"
            ? "هیچ سند تأییدشده‌ای برای این رابطه ثبت نشده است."
            : "No verified source is registered for this relationship."}
        </p>
      )}
    </div>
  );
}

/* ------------------------------------------------------------ full citation */

export function CitationCard({ doc }: { doc: GraphEvidenceDoc }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const title = fa ? doc.title_fa : doc.title_en;
  const notes = fa ? doc.notes_fa : doc.notes_en;

  const volumeIssue = [doc.volume, doc.issue].filter(Boolean).join("(");
  const where = `${doc.journal} ${doc.year}${volumeIssue ? `;${volumeIssue}${doc.issue ? ")" : ""}` : ""}${
    doc.pages ? `:${doc.pages}` : ""
  }`;

  return (
    <article className="glass p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <div className="mb-1 flex flex-wrap items-center gap-1.5">
            <span
              className={`rounded px-1.5 py-[1px] font-mono text-[9px] uppercase tracking-wider ${
                doc.is_guideline
                  ? "bg-brand-cyan/12 text-brand-cyan"
                  : "bg-brand-violet/12 text-brand-violet"
              }`}
            >
              {doc.type.replace(/_/g, " ")}
            </span>
            <span className="font-mono text-[9.5px] uppercase tracking-wider text-slate-600">
              {doc.society}
            </span>
            {doc.access === "free" && (
              <span className="rounded bg-emerald-400/10 px-1.5 py-[1px] font-mono text-[9px] text-emerald-300">
                {fa ? "دسترسی آزاد" : "open access"}
              </span>
            )}
          </div>
          <h3 className="text-[13.5px] font-medium leading-snug text-slate-100">{title}</h3>
          <p className="mt-1 text-[11.5px] text-slate-400">
            {doc.first_author}. {where}
          </p>
        </div>
        <a
          href={doc.url}
          target="_blank"
          rel="noopener noreferrer"
          className="shrink-0 rounded-lg border border-white/12 px-2.5 py-1 text-[10.5px] text-slate-300 transition hover:border-brand-cyan/40 hover:text-white"
        >
          {fa ? "ناشر ↗" : "Publisher ↗"}
        </a>
      </div>

      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
        {doc.doi && (
          <code className="rounded bg-white/[0.04] px-1.5 py-[1px] font-mono text-[9.5px] text-slate-400">
            doi:{doc.doi}
          </code>
        )}
        {doc.pmid && (
          <a
            href={`https://pubmed.ncbi.nlm.nih.gov/${doc.pmid}/`}
            target="_blank"
            rel="noopener noreferrer"
            className="rounded bg-white/[0.04] px-1.5 py-[1px] font-mono text-[9.5px] text-slate-400 transition hover:text-brand-cyan"
          >
            PMID {doc.pmid}
          </a>
        )}
        {!doc.pmid && (
          <span className="font-mono text-[9px] text-slate-600">
            {fa ? "PMID تأیید نشده" : "PMID not confirmed"}
          </span>
        )}
        {doc.has_corrigendum && (
          <span className="rounded bg-amber-400/10 px-1.5 py-[1px] font-mono text-[9px] text-amber-300/90">
            {fa ? "اصلاحیه دارد" : "has corrigendum"}
          </span>
        )}
        {doc.verified_on && (
          <span className="font-mono text-[9px] text-slate-600">
            {fa ? "تأیید شده" : "verified"} {doc.verified_on}
          </span>
        )}
      </div>

      {notes && (
        <p className="mt-2.5 border-l-2 border-brand-violet/30 pl-2.5 text-[11px] leading-relaxed text-slate-400">
          {notes}
        </p>
      )}
    </article>
  );
}

/* --------------------------------------------------------- authority notice */

export function AuthorityNotice() {
  const { lang } = useLang();
  const fa = lang === "fa";
  return (
    <div
      className="rounded-xl border p-3 text-[11.5px] leading-relaxed"
      style={{
        borderColor: "var(--glass-border)",
        background: "var(--glass-fill)",
        color: "var(--fg-muted)",
      }}
    >
      <strong className="text-slate-200">{fa ? "درباره شواهد" : "About the evidence"}</strong>
      <p className="mt-1.5">
        {fa
          ? "هر رابطه در این گراف به سندی پیوند دارد که پیش از ثبت، در برابر ناشر یا PubMed بررسی شده است. سطح شواهد، قدرت پشتیبانی از آن رابطه را نشان می‌دهد — نه اهمیت بالینی آن را. «همبستگی» به معنای علیت نیست. متن کامل اسناد محافظت‌شده بازنشر نمی‌شود؛ هر مدخل به ناشر پیوند دارد."
          : "Every relationship links to a document that was checked against the publisher or PubMed before it was recorded. The evidence tier describes how well the relationship is supported — not how important it is clinically. An association is not a cause. Copyrighted full text is never mirrored; each entry links to the publisher."}
      </p>
      <p className="mt-1.5">
        {fa
          ? "این پایگاه مرجع علمی است و جایگزین قضاوت بالینی نیست."
          : "This is a scientific reference. It does not replace clinical judgement."}
      </p>
    </div>
  );
}
