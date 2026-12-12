"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import type { Patient } from "@/lib/types";
import { PageHeader, Disclaimer, ErrorBox } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconCheck, IconDownload, IconPulse, IconUsers, IconX } from "@/components/Icons";

const empty = { name: "", age: 50, sex: "male" as "male" | "female", conditions: "", medications: "", allergies: "", notes: "" };

export default function PatientsPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [patients, setPatients] = useState<Patient[]>([]);
  const [form, setForm] = useState(empty);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const load = () => {
    setState("loading");
    api.patients().then((p) => { setPatients(p); setState("ready"); }).catch(() => setState("error"));
  };
  useEffect(load, []);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.name.trim()) return;
    setBusy(true);
    setMsg(null);
    try {
      const created = await api.createPatient({
        name: form.name,
        age: Number(form.age),
        sex: form.sex,
        conditions: form.conditions.split(",").map((s) => s.trim()).filter(Boolean),
        medications: form.medications.split(",").map((s) => s.trim()).filter(Boolean),
        allergies: form.allergies.split(",").map((s) => s.trim()).filter(Boolean),
        notes: form.notes,
      });
      setPatients((p) => [created, ...p]);
      setForm(empty);
      setMsg(fa ? "بیمار ثبت شد" : "Patient created");
    } catch {
      setMsg(fa ? "ثبت ناموفق بود" : "Create failed");
    } finally {
      setBusy(false);
    }
  };

  const downloadReport = async (p: Patient) => {
    try {
      const blob = await api.reportPdf({
        patient_id: p.id,
        lang,
        title: fa ? "گزارش بالینی CardioAI" : "CardioAI Clinical Report",
        sections: [
          {
            title: fa ? "خلاصه" : "Summary",
            content: `${p.name}, ${p.age}${fa ? " سال" : "y"} — ${p.conditions.join(", ") || "—"}`,
          },
        ],
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `cardioai-${p.name.replace(/\s+/g, "-").toLowerCase()}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      setMsg(fa ? "تولید گزارش ناموفق بود" : "Report generation failed");
    }
  };

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "بیماران" : "Patients" },
        ]}
        eyebrow={fa ? "Clinical workspace" : "Clinical workspace"}
        title={fa ? "پرونده بیماران" : "Patient Records"}
        description={
          fa
            ? "ثبت ساختاریافته بیمار با خروجی PDF دوزبانه. در نسخه نمایشی داده‌ها محلی ذخیره می‌شوند؛ در محیط واقعی رمزنگاری و کنترل دسترسی الزامی است."
            : "Structured patient entry with bilingual PDF export. The demo stores data locally; production requires encryption and role-based access."
        }
      />

      <div className="grid gap-4 lg:grid-cols-12">
        <form onSubmit={create} className="glass h-fit p-5 lg:col-span-5">
          <h2 className="text-[13px] font-semibold text-white">{fa ? "بیمار جدید" : "New patient"}</h2>
          <div className="mt-3 space-y-3">
            <div>
              <label className="label">{fa ? "نام" : "Name"}</label>
              <input className="field" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label className="label">{fa ? "سن" : "Age"}</label>
                <input className="field" type="number" min={0} max={120} value={form.age} onChange={(e) => setForm({ ...form, age: Number(e.target.value) })} />
              </div>
              <div>
                <label className="label">{fa ? "جنسیت" : "Sex"}</label>
                <select className="field" value={form.sex} onChange={(e) => setForm({ ...form, sex: e.target.value as "male" | "female" })}>
                  <option value="male">{fa ? "مرد" : "Male"}</option>
                  <option value="female">{fa ? "زن" : "Female"}</option>
                </select>
              </div>
            </div>
            <div>
              <label className="label">{fa ? "بیماری‌ها (با کاما جدا کنید)" : "Conditions (comma-separated)"}</label>
              <input className="field" value={form.conditions} onChange={(e) => setForm({ ...form, conditions: e.target.value })} placeholder="hfref, af" />
            </div>
            <div>
              <label className="label">{fa ? "داروها" : "Medications"}</label>
              <input className="field" value={form.medications} onChange={(e) => setForm({ ...form, medications: e.target.value })} placeholder="apixaban, bisoprolol" />
            </div>
            <div>
              <label className="label">{fa ? "حساسیت‌ها" : "Allergies"}</label>
              <input className="field" value={form.allergies} onChange={(e) => setForm({ ...form, allergies: e.target.value })} />
            </div>
            <button type="submit" className="btn-primary w-full" disabled={busy}>
              {busy ? (fa ? "ثبت…" : "Saving…") : fa ? "ثبت بیمار" : "Create patient"}
            </button>
            {msg && <p className="text-center text-[11.5px] text-slate-400">{msg}</p>}
          </div>
        </form>

        <div className="space-y-3 lg:col-span-7">
          {state === "loading" && <LoadingSkeleton rows={3} />}
          {state === "error" && (
        <EmptyState
          title={fa ? "خطا در دریافت پرونده‌ها" : "Failed to load patients"}
          description={fa ? "اتصال به API برقرار نشد." : "The API could not be reached."}
          action={
            <button onClick={load} className="btn-ghost !py-1.5 !text-xs">
              {fa ? "تلاش دوباره" : "Try again"}
            </button>
          }
        />
      )}
          {state === "ready" && patients.length === 0 && (
            <div className="glass flex min-h-52 flex-col items-center justify-center p-8 text-center">
              <IconUsers className="h-8 w-8 text-slate-700" />
              <p className="mt-3 text-sm text-slate-500">{fa ? "هنوز بیماری ثبت نشده است." : "No patients yet."}</p>
            </div>
          )}
          {patients.map((p) => (
            <article key={p.id} className="glass p-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="text-[14px] font-semibold text-white">
                    <Link href={`/patients/${p.id}`} className="transition hover:text-brand-cyan">
                      {p.name}
                    </Link>
                  </h3>
                  <p className="text-[11.5px] text-slate-500">
                    {p.age} {fa ? "سال" : "y"} · {p.sex === "male" ? (fa ? "مرد" : "male") : fa ? "زن" : "female"} · {new Date(p.created_at).toLocaleDateString(fa ? "fa-IR" : "en-GB")}
                  </p>
                </div>
                <div className="flex gap-1.5">
                  <Link
                    href={`/patients/${p.id}`}
                    className="btn-ghost !p-2"
                    title={fa ? "پرونده طولی" : "Longitudinal record"}
                  >
                    <IconPulse className="h-3.5 w-3.5" />
                  </Link>
                  <button onClick={() => downloadReport(p)} className="btn-ghost !p-2" title={fa ? "گزارش PDF" : "PDF report"}>
                    <IconDownload className="h-4 w-4" />
                  </button>
                  <button
                    onClick={async () => {
                      await api.deletePatient(p.id).catch(() => null);
                      setPatients((list) => list.filter((x) => x.id !== p.id));
                    }}
                    className="btn-ghost !p-2 hover:border-coral-500/40 hover:text-coral-400"
                    title={fa ? "حذف" : "Delete"}
                  >
                    <IconX className="h-4 w-4" />
                  </button>
                </div>
              </div>
              <div className="mt-2.5 flex flex-wrap gap-1.5">
                {p.conditions.map((c) => <span key={c} className="chip">{c}</span>)}
                {p.medications.map((m) => <span key={m} className="chip border-mint-400/20 text-mint-300/90">{m}</span>)}
                {p.allergies.map((a) => <span key={a} className="chip border-coral-500/30 text-coral-400">{a}</span>)}
              </div>
            </article>
          ))}
        </div>
      </div>
      <Disclaimer />
    </div>
  );
}
