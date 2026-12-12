"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconSearch } from "@/components/Icons";
import { dermIntel, type Profile, type ProfileSummary, type TabInfo, type TreatmentDetail } from "@/lib/derm-intel-api";
import { GapBadge, StatusPill } from "@/components/DermIntel";

/**
 * Disease intelligence.
 *
 * The twelve tabs from the specification are rendered for every condition, and a
 * tab with no sourced content is *disabled with its reason* rather than hidden.
 * That is a deliberate inversion of the usual behaviour: hiding an empty tab
 * makes the profile look complete, and a clinician who does not see a
 * pathophysiology tab learns nothing. A disabled tab teaches them that the
 * platform has not yet sourced it.
 */

const TAB_ICON: Record<string, string> = {
  overview: "○", epidemiology: "◐", pathophysiology: "◇", histology: "▤",
  images: "▣", diagnosis: "◉", treatment: "◆", drugs: "■",
  interactions: "⇄", dosing: "▦", research: "⌕", references: "❏",
};

export default function ProfilesPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [items, setItems] = useState<ProfileSummary[] | null>(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState(false);
  const [active, setActive] = useState<string | null>(null);
  const [q, setQ] = useState("");

  useEffect(() => {
    dermIntel
      .profiles()
      .then((r) => {
        setItems(r.items);
        setNote(r.thin_note_en ?? "");
        if (r.items.length) setActive(r.items[0].slug);
      })
      .catch(() => setError(true));
  }, []);

  const shown = useMemo(() => {
    if (!items) return [];
    const n = q.trim().toLowerCase();
    return n ? items.filter((i) => `${i.name_en} ${i.name_fa} ${i.icd10 ?? ""} ${i.slug}`.toLowerCase().includes(n)) : items;
  }, [items, q]);

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "هوش پوست" : "Dermatology intelligence"}
        title={fa ? "بیماری‌ها و پروفایل" : "Diseases & profiles"}
        description={
          fa
            ? "هر بیماری در یک ساختار یکسان: هویت، نمای بالینی، هیستوپاتولوژی، تشخیص و درمان. هر ادعا منبع دارد و هر شکاف نام برده می‌شود."
            : "Every condition against one schema: identity, clinical overview, histopathology, diagnosis, treatment. Every claim sourced, every gap named."
        }
        breadcrumb={[{ label: fa ? "پوست" : "Dermatology", href: "/dermatology" }, { label: fa ? "پروفایل" : "Profiles" }]}
      />

      {error && <ErrorBox message="Profiles failed to load." />}

      <div className="relative mb-4">
        <IconSearch className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={fa ? "نام فارسی، انگلیسی، کد ICD…" : "Persian name, English name, ICD code…"}
          className="w-full rounded-lg border border-white/10 bg-white/[0.03] py-2 pl-9 pr-3 text-[12.5px] text-slate-200 placeholder:text-slate-600 focus:border-white/25 focus:outline-none"
        />
      </div>

      {!items && !error && <LoadingSkeleton rows={5} />}
      {items && shown.length === 0 && (
        <EmptyState title={fa ? "چیزی پیدا نشد." : "Nothing matched."} description={fa ? "جست‌وجو را تغییر دهید." : "Change the search."} />
      )}

      {items && shown.length > 0 && (
        <div className="grid gap-4 lg:grid-cols-[260px_1fr]">
          <div className="space-y-1">
            {shown.map((p) => (
              <button
                key={p.slug}
                type="button"
                onClick={() => setActive(p.slug)}
                className={`w-full rounded-md border px-2.5 py-2 text-left transition ${
                  active === p.slug ? "border-white/25 bg-white/[0.07]" : "border-white/5 bg-white/[0.015] hover:border-white/15"
                }`}
              >
                <div className="truncate text-[11.5px] font-medium text-slate-100">
                  {fa && p.name_fa ? p.name_fa : p.name_en}
                </div>
                <div className="mt-1 flex items-center gap-1.5">
                  <div className="h-1 flex-1 overflow-hidden rounded-full bg-white/10">
                    <div
                      className="h-full rounded-full bg-emerald-500/70"
                      style={{ width: `${Math.max(2, p.completeness)}%` }}
                    />
                  </div>
                  <span className="font-mono text-[9px] text-slate-500">{p.completeness}%</span>
                </div>
                <div className="mt-0.5 text-[9.5px] text-slate-600">
                  {p.declared_gaps} {fa ? "شکاف" : "gaps"} · {p.images} {fa ? "تصویر" : "images"}
                </div>
              </button>
            ))}
          </div>

          {active && <ProfileDetail slug={active} />}
        </div>
      )}

      {note && !fa && (
        <div className="mt-4 rounded-lg border border-white/10 bg-white/[0.02] p-3">
          <p className="text-[10.5px] leading-relaxed text-slate-500">{note}</p>
        </div>
      )}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}

function ProfileDetail({ slug }: { slug: string }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [profile, setProfile] = useState<Profile | null>(null);
  const [tabs, setTabs] = useState<TabInfo[]>([]);
  const [treatment, setTreatment] = useState<TreatmentDetail | null>(null);
  const [tab, setTab] = useState("overview");
  const [error, setError] = useState(false);

  useEffect(() => {
    setProfile(null);
    setError(false);
    setTab("overview");
    dermIntel.profile(slug).then((p) => setProfile(p as Profile)).catch(() => setError(true));
    dermIntel.tabs(slug).then((t) => setTabs(t.tabs)).catch(() => setTabs([]));
    dermIntel.treatmentDetail(slug).then(setTreatment).catch(() => setTreatment(null));
  }, [slug]);

  if (error) return <ErrorBox message="Profile failed to load." />;
  if (!profile) return <LoadingSkeleton rows={5} />;

  const current = tabs.find((t) => t.key === tab);
  const section = profile.sections?.[tab] as Record<string, unknown> | undefined;
  const audit = profile.audit;

  return (
    <div className="min-w-0 space-y-3">
      <div className="glass p-4">
        <div className="mb-1 flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="font-display text-[16px] font-semibold text-white">
            {(() => {
              const id = profile.sections?.identity as Record<string, unknown> | undefined;
              const n = fa ? (id?.name_fa as string) : (id?.name_en as string);
              return n ?? slug;
            })()}
          </h2>
          <div className="flex items-center gap-2">
            <span className="font-mono text-[10px] text-slate-500">
              {audit.filled_fields}/{audit.filled_fields + audit.declared_gaps} {fa ? "فیلد" : "fields"}
            </span>
            <StatusPill
              status={audit.completeness > 50 ? "api_reachable" : "requires_licence"}
              label={`${audit.completeness}%`}
            />
          </div>
        </div>
        <div className="mb-2 h-1 w-full overflow-hidden rounded-full bg-white/10">
          <div className="h-full rounded-full bg-emerald-500/70" style={{ width: `${Math.max(2, audit.completeness)}%` }} />
        </div>
        <p className="text-[10.5px] leading-relaxed text-slate-500">{fa ? profile.policy_fa : profile.policy_en}</p>
      </div>

      {/* Twelve tabs, disabled ones explain themselves. */}
      <div className="flex flex-wrap gap-1">
        {tabs.map((t) => (
          <button
            key={t.key}
            type="button"
            disabled={t.status === "gap"}
            onClick={() => setTab(t.key)}
            title={t.status === "gap" ? (fa ? t.note_fa : t.note_en) : undefined}
            className={`flex items-center gap-1 rounded-md border px-2 py-1 text-[11px] transition ${
              t.key === tab
                ? "border-white/25 bg-white/10 text-white"
                : t.status === "gap"
                  ? "cursor-not-allowed border-white/5 text-slate-600"
                  : "border-white/10 text-slate-400 hover:border-white/20 hover:text-slate-200"
            }`}
          >
            <span className="text-[9px] opacity-70">{TAB_ICON[t.key] ?? "○"}</span>
            {fa ? t.fa : t.en}
            {t.status === "gap" && <span className="text-[8px] opacity-60">∅</span>}
            {t.status === "partial" && <span className="text-[8px] text-amber-500">◐</span>}
          </button>
        ))}
      </div>

      {current?.status === "gap" && (
        <div className="rounded-lg border border-slate-600/30 bg-slate-600/[0.06] p-3">
          <GapBadge kind="not_covered" />
          <p className="mt-1.5 text-[11px] leading-relaxed text-slate-400">{fa ? current.note_fa : current.note_en}</p>
        </div>
      )}

      {tab === "treatment" && treatment && <TreatmentPanel data={treatment} />}
      {tab !== "treatment" && section && <SectionPanel section={tab} data={section} />}
      {tab !== "treatment" && !section && current?.status !== "gap" && (
        <div className="glass p-4">
          <GapBadge kind="declared_gap" />
          <p className="mt-2 text-[11px] leading-relaxed text-slate-400">
            {fa
              ? "این بخش در ساختار هست اما محتوای منبع‌داری برایش نگاشته نشده است."
              : "This section exists in the schema but no sourced content has been authored for it."}
          </p>
        </div>
      )}

      {audit.gap_fields.length > 0 && (
        <div className="glass p-3">
          <h4 className="mb-1.5 text-[10.5px] font-semibold uppercase tracking-wider text-slate-500">
            {fa ? "شکاف‌های اعلام‌شده" : "Declared gaps"} ({audit.declared_gaps})
          </h4>
          <div className="flex flex-wrap gap-1">
            {(fa ? audit.gap_labels_fa : audit.gap_labels_en).slice(0, 24).map((g) => (
              <span key={g} className="rounded border border-white/10 px-1.5 py-0.5 text-[9.5px] text-slate-500">
                {g}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function SectionPanel({ section, data }: { section: string; data: Record<string, unknown> }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const rows = Object.entries(data);

  return (
    <div className="glass p-4">
      <h3 className="mb-2 font-display text-[13px] font-semibold text-white">{section.replace(/_/g, " ")}</h3>
      <div className="space-y-2.5">
        {rows.map(([key, value]) => (
          <div key={key}>
            <div className="mb-0.5 text-[10px] uppercase tracking-wider text-slate-600">{key.replace(/_/g, " ")}</div>
            {Array.isArray(value) ? (
              <ul className="space-y-1.5">
                {(value as Record<string, unknown>[]).map((row, i) => (
                  <li key={i} className="rounded-md border border-white/5 bg-white/[0.015] p-2">
                    <p className="text-[11.5px] leading-relaxed text-slate-300">{String(fa ? row.text_fa : row.text_en)}</p>
                    {typeof row.source === "string" && (
                      <p className="mt-1 font-mono text-[9px] text-slate-600">
                        {row.year ? `${row.year} · ` : ""}
                        {row.source}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            ) : typeof value === "string" || typeof value === "number" ? (
              <p className="text-[11.5px] text-slate-300">{String(value)}</p>
            ) : null}
          </div>
        ))}
      </div>
    </div>
  );
}

function TreatmentPanel({ data }: { data: TreatmentDetail }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const CLASS_TONE: Record<string, string> = {
    standard: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
    conditional: "border-amber-500/30 bg-amber-500/10 text-amber-300",
    experimental: "border-violet-500/30 bg-violet-500/10 text-violet-300",
    off_label: "border-rose-500/30 bg-rose-500/10 text-rose-300",
  };

  return (
    <div className="space-y-2">
      {Object.entries(data.groups).map(([line, rows]) =>
        rows.length === 0 ? null : (
          <div key={line} className="glass p-4">
            <h3 className="mb-2 flex items-baseline gap-2 font-display text-[13px] font-semibold text-white">
              {line.replace(/_/g, " ")}
              <span className="text-[10px] font-normal text-slate-600">{rows.length}</span>
            </h3>
            <div className="space-y-2">
              {rows.map((r, i) => (
                <div key={i} className="rounded-md border border-white/5 bg-white/[0.015] p-2.5">
                  <div className="mb-1 flex flex-wrap items-center gap-1.5">
                    <span className={`rounded border px-1.5 py-0.5 text-[9px] ${CLASS_TONE[r.recommendation_class] ?? "border-white/10 text-slate-400"}`}>
                      {fa ? r.class_label_fa : r.class_label_en}
                    </span>
                    {r.source && <span className="font-mono text-[9px] text-slate-600">{r.source}</span>}
                  </div>
                  {r.text_en && <p className="text-[11.5px] leading-relaxed text-slate-300">{fa ? r.text_fa : r.text_en}</p>}
                  <p className="mt-1 text-[9px] italic text-slate-600">
                    {fa ? "مبنای درجه:" : "class basis:"} {r.class_basis_en}
                  </p>
                </div>
              ))}
            </div>
          </div>
        ),
      )}
      {data.not_covered.length > 0 && (
        <div className="glass p-3">
          <h4 className="mb-1.5 text-[10.5px] font-semibold uppercase tracking-wider text-slate-500">
            {fa ? "خطوطی که منبع ندارند" : "Lines with no sourced content"}
          </h4>
          <div className="flex flex-wrap gap-1">
            {data.not_covered.map((n) => (
              <span key={n} className="rounded border border-white/10 px-1.5 py-0.5 text-[9.5px] text-slate-500">
                {n.replace(/_/g, " ")}
              </span>
            ))}
          </div>
        </div>
      )}
      {data.declared_gaps.length > 0 && (
        <div className="rounded-lg border border-amber-500/25 bg-amber-500/[0.05] p-3">
          <GapBadge kind="declared_gap" />
          {data.declared_gaps.map((g, i) => (
            <p key={i} className="mt-1 text-[10.5px] text-amber-200/70">
              {g.line_en} — {g.text_en}
            </p>
          ))}
        </div>
      )}
    </div>
  );
}
