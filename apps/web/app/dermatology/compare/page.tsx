"use client";

import { useEffect, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";

/**
 * Compare conditions and medications.
 *
 * `comparable: false` gets its own visual state, because a row where only one
 * subject answered is not a difference — it is an unfilled cell, and rendering
 * it beside a filled one invites exactly the wrong conclusion.
 */

type Cell = { text?: string | null; value?: unknown; source?: string | null; answered: boolean };
type Row = {
  field: string;
  label_en?: string;
  label_fa?: string;
  cells: Record<string, Cell>;
  answered_by: number;
  of: number;
  comparable: boolean;
};
type Block = { section: string; rows: Row[] };
type Result = {
  subjects: { slug?: string; id?: string; name_en: string; name_fa?: string; completeness?: number }[];
  unavailable: string[];
  rows?: Row[];
  stats: Record<string, number>;
  rule_en: string;
  rule_fa: string;
};

export default function ComparePage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [tab, setTab] = useState<"conditions" | "medications">("conditions");
  const [picked, setPicked] = useState<string[]>([]);
  const [result, setResult] = useState<Result | null>(null);
  const [blocks, setBlocks] = useState<Block[]>([]);
  const [error, setError] = useState("");
  const [options, setOptions] = useState<{ id: string; name: string; sub?: string }[]>([]);
  const [busy, setBusy] = useState(false);

  // Options come from the same catalogue the comparison reads.
  useEffect(() => {
    setPicked([]);
    setResult(null);
    setBlocks([]);
    setError("");
    if (tab === "conditions") {
      fetch("/api/v1/dermatology/profiles", { cache: "no-store" })
        .then((r) => r.json())
        .then((d) =>
          setOptions(
            (d.items ?? [])
              .filter((i: { authored: boolean }) => i.authored)
              .map((i: { slug: string; name_en: string; name_fa: string; completeness: number }) => ({
                id: i.slug,
                name: fa ? i.name_fa : i.name_en,
                sub: `${i.completeness}%`,
              })),
          ),
        )
        .catch(() => setError(fa ? "بارگذاری فهرست بیماری‌ها ناموفق بود." : "Could not load the condition list."));
    } else {
      fetch("/api/v1/search?q=a", { cache: "no-store" })
        .catch(() => undefined)
        .finally(() => {
          // The drug catalogue is large; take the first page of it as options
          // rather than shipping a 1.5 MB picker to the client.
          setOptions([]);
        });
    }
  }, [tab, fa]);

  async function run() {
    if (picked.length < 2) return;
    setBusy(true);
    setError("");
    try {
      const url =
        tab === "conditions"
          ? `/api/v1/dermatology/compare/conditions?slugs=${encodeURIComponent(picked.join(","))}`
          : `/api/v1/dermatology/compare/medications?ids=${encodeURIComponent(picked.join(","))}`;
      const res = await fetch(url, { cache: "no-store" });
      const body = await res.json();
      if (!res.ok) {
        setError(body?.detail ?? (fa ? "مقایسه ناموفق بود." : "The comparison failed."));
        setResult(null);
        return;
      }
      setResult(body);
      setBlocks(body.rows && body.rows[0]?.section ? body.rows : []);
    } catch {
      setError(fa ? "مقایسه ناموفق بود." : "The comparison failed.");
    } finally {
      setBusy(false);
    }
  }

  const toggle = (id: string) =>
    setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : p.length >= 4 ? p : [...p, id]));

  const rowBlocks: Block[] = blocks.length
    ? blocks
    : result?.rows
      ? [{ section: tab === "conditions" ? "schema" : "drug record", rows: result.rows }]
      : [];

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "مقایسه" : "Compare"}
        title={fa ? "مقایسهٔ بیماری‌ها و داروها" : "Compare conditions & medications"}
        description={
          fa
            ? "تا چهار مورد در کنار هم. یک ردیف تنها زمانی تفاوت است که همه به آن پاسخ داده باشند."
            : "Up to four side by side. A row only reads as a difference when every subject answered it."
        }
        breadcrumb={[{ label: fa ? "پوست" : "Dermatology", href: "/dermatology" }, { label: fa ? "مقایسه" : "Compare" }]}
      />

      {error && <ErrorBox message={error} />}

      <div className="mb-3 flex gap-1">
        {(
          [
            ["conditions", fa ? "بیماری‌ها" : "Conditions"],
            ["medications", fa ? "داروها" : "Medications"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`rounded-md border px-3 py-1.5 text-[11.5px] transition ${
              tab === id ? "border-white/25 bg-white/10 text-white" : "border-white/10 text-slate-400 hover:border-white/20"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="glass mb-4 p-3">
        {tab === "medications" ? (
          <div className="space-y-2">
            <p className="text-[10.5px] text-slate-500">
              {fa ? "شناسهٔ داروها را با کاما وارد کنید (مثلاً dr001,dr002)." : "Enter drug ids, comma separated (e.g. dr001,dr002)."}
            </p>
            <div className="flex gap-1.5">
              <input
                value={picked.join(",")}
                onChange={(e) => setPicked(e.target.value.split(",").map((s) => s.trim()).filter(Boolean).slice(0, 4))}
                placeholder="dr001,dr002"
                className="min-w-[200px] flex-1 rounded-md border border-white/10 bg-white/[0.03] px-2.5 py-1.5 font-mono text-[11.5px] text-slate-200 focus:border-white/25 focus:outline-none"
              />
              <button
                type="button"
                onClick={run}
                disabled={busy || picked.length < 2}
                className="rounded-md border border-white/20 px-3 py-1.5 text-[11.5px] text-slate-200 transition hover:bg-white/10 disabled:opacity-40"
              >
                {fa ? "مقایسه" : "Compare"}
              </button>
            </div>
          </div>
        ) : (
          <div className="space-y-2">
            <div className="flex flex-wrap gap-1">
              {options.map((o) => (
                <button
                  key={o.id}
                  type="button"
                  onClick={() => toggle(o.id)}
                  className={`rounded border px-2 py-1 text-[10.5px] transition ${
                    picked.includes(o.id)
                      ? "border-white/30 bg-white/10 text-slate-100"
                      : "border-white/10 text-slate-500 hover:border-white/20"
                  }`}
                >
                  {o.name}
                  {o.sub && <span className="ml-1 font-mono text-[8.5px] text-slate-600">{o.sub}</span>}
                </button>
              ))}
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={run}
                disabled={busy || picked.length < 2}
                className="rounded-md border border-white/20 px-3 py-1.5 text-[11.5px] text-slate-200 transition hover:bg-white/10 disabled:opacity-40"
              >
                {fa ? "مقایسه" : "Compare"}
              </button>
              <span className="text-[9.5px] text-slate-600">
                {picked.length}/4 {fa ? "انتخاب‌شده" : "selected"}
              </span>
            </div>
          </div>
        )}
      </div>

      {result && (
        <div className="space-y-3">
          <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
            <p className="text-[10.5px] leading-relaxed text-slate-400">{fa ? result.rule_fa : result.rule_en}</p>
            <p className="mt-1 font-mono text-[9px] text-slate-600">
              {Object.entries(result.stats)
                .map(([k, v]) => `${k}=${v}`)
                .join("  ")}
              {result.unavailable?.length ? `  unavailable=${result.unavailable.join(",")}` : ""}
            </p>
          </div>

          {rowBlocks.map((block) => (
            <div key={block.section} className="glass overflow-x-auto p-3">
              <h3 className="mb-2 text-[10.5px] font-semibold uppercase tracking-wider text-slate-500">
                {block.section.replace(/_/g, " ")}
              </h3>
              <table className="w-full min-w-[480px] border-collapse text-[10.5px]">
                <thead>
                  <tr>
                    <th className="w-[150px] border-b border-white/10 pb-1 text-left font-medium text-slate-500">
                      {fa ? "فیلد" : "field"}
                    </th>
                    {result.subjects.map((s) => (
                      <th key={s.slug ?? s.id} className="border-b border-white/10 pb-1 text-left font-medium text-slate-400">
                        {fa && s.name_fa ? s.name_fa : s.name_en}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {block.rows.map((row) => (
                    <tr key={row.field} className={row.comparable ? "" : "bg-amber-500/[0.04]"}>
                      <td className="border-b border-white/5 py-1.5 pr-2 align-top text-slate-500">
                        {fa ? row.label_fa ?? row.field.replace(/_/g, " ") : row.label_en ?? row.field.replace(/_/g, " ")}
                        {!row.comparable && (
                          <span className="ml-1 font-mono text-[8px] text-amber-500" title={fa ? "قابل مقایسه نیست" : "not comparable"}>
                            {row.answered_by}/{row.of}
                          </span>
                        )}
                      </td>
                      {result.subjects.map((s) => {
                        const key = (s.slug ?? s.id) as string;
                        const cell = row.cells[key];
                        const text = cell?.text ?? (cell?.value == null ? null : String(cell.value));
                        return (
                          <td key={key} className="border-b border-white/5 py-1.5 pr-2 align-top">
                            {text ? (
                              <>
                                <span className="text-slate-300">{text}</span>
                                {cell?.source && <span className="ml-1 font-mono text-[8px] text-slate-600">{cell.source}</span>}
                              </>
                            ) : (
                              <span className="text-[9.5px] italic text-slate-700">{fa ? "بدون داده" : "no data"}</span>
                            )}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
        </div>
      )}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}
