"use client";

/**
 * Settings — the fourth item in the menu, and the only one that is not a
 * catalogue of clinical content.
 *
 * It exists because the menu names it. A menu item that leads nowhere, or that
 * leads to a placeholder saying "coming soon", is worse than no menu item: it
 * tells the reader that the interface was built to look finished. Everything
 * here is real — language, theme, whether answers are saved, and the API the
 * page is talking to.
 */

import { useEffect, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { useTheme } from "@/components/ThemeProvider";
import { API_BASE } from "@/lib/api";

function Row({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.06] py-4 last:border-0">
      <div className="min-w-0">
        <p className="text-[13.5px] font-medium text-[var(--fg-strong)]">{label}</p>
        {hint && <p className="mt-0.5 text-[11.5px] leading-relaxed text-[var(--fg-subtle)]">{hint}</p>}
      </div>
      <div className="shrink-0">{children}</div>
    </div>
  );
}

function Toggle({
  on,
  onClick,
  label,
}: {
  on: boolean;
  onClick: () => void;
  label: string;
}) {
  return (
    <button
      onClick={onClick}
      role="switch"
      aria-checked={on}
      aria-label={label}
      className={`relative h-6 w-11 rounded-full transition-colors duration-200 ${
        on ? "bg-[#1d9bf0]" : "bg-white/10"
      }`}
    >
      <span
        className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all duration-200 ${
          on ? "start-[22px]" : "start-0.5"
        }`}
      />
    </button>
  );
}

export default function SettingsPage() {
  const { lang, setLang } = useLang();
  const { theme, toggle } = useTheme();
  const fa = lang === "fa";
  const [persist, setPersist] = useState(false);

  useEffect(() => {
    try {
      setPersist(localStorage.getItem("cardioai.chat.persist") !== "false");
    } catch {
      setPersist(true);
    }
  }, []);

  const savePersist = (next: boolean) => {
    setPersist(next);
    try {
      localStorage.setItem("cardioai.chat.persist", String(next));
    } catch {
      /* storage unavailable — the toggle still shows the chosen state */
    }
  };

  return (
    <div className="mx-auto w-full max-w-2xl py-6">
      <h1 className="text-[22px] font-semibold tracking-tight text-[var(--fg-strong)]">
        {fa ? "تنظیمات" : "Settings"}
      </h1>
      <p className="mt-1 mb-7 text-[13px] text-[var(--fg-subtle)]">
        {fa
          ? "چهار چیز که رفتار برنامه را عوض می‌کنند، و محل اتصال آن."
          : "Four things that change how the app behaves, and where it is pointed."}
      </p>

      <Row
        label={fa ? "زبان" : "Language"}
        hint={fa ? "برچسب‌ها، پرسش‌ها و پاسخ‌ها به این زبان نوشته می‌شوند." : "Labels, prompts and answers follow this."}
      >
        <div className="flex gap-1 rounded-lg bg-white/[0.06] p-1">
          {(["fa", "en"] as const).map((l) => (
            <button
              key={l}
              onClick={() => setLang(l)}
              className={`rounded-md px-3 py-1 text-[12px] font-medium transition ${
                lang === l ? "bg-white/15 text-white" : "text-white/50 hover:text-white/80"
              }`}
            >
              {l === "fa" ? "فارسی" : "English"}
            </button>
          ))}
        </div>
      </Row>

      <Row
        label={fa ? "ظاهر" : "Appearance"}
        hint={fa ? "حالت تاریک پیش‌فرض است؛ برای کار روزانه روشن را انتخاب کنید." : "Dark is the default; light is there for daylight."}
      >
        <button
          onClick={toggle}
          className="rounded-lg border border-white/10 bg-white/[0.06] px-3 py-1.5 text-[12px] font-medium text-[var(--fg)] transition hover:bg-white/10"
        >
          {theme === "dark" ? (fa ? "روشن" : "Light") : fa ? "تاریک" : "Dark"}
        </button>
      </Row>

      <Row
        label={fa ? "ذخیرهٔ گفتگوها" : "Save conversations"}
        hint={
          fa
            ? "وقتی روشن است، هر گفتگو روی سرور نگه داشته می‌شود تا بعداً برگردید. خاموش، هیچ‌چیز ذخیره نمی‌شود."
            : "On: each conversation is kept on the server so you can return to it. Off: nothing is stored."
        }
      >
        <Toggle on={persist} onClick={() => savePersist(!persist)} label={fa ? "ذخیرهٔ گفتگوها" : "Save conversations"} />
      </Row>

      <Row
        label={fa ? "اتصال" : "Connection"}
        hint={fa ? "این برنامه به این نشانی صحبت می‌کند." : "The address this build talks to."}
      >
        <code className="rounded-md bg-white/[0.06] px-2 py-1 font-mono text-[11px] text-[var(--fg-muted)]">
          {API_BASE}
        </code>
      </Row>

      <p className="mt-8 rounded-xl border border-amber-400/20 bg-amber-400/[0.06] p-3.5 text-[11.5px] leading-relaxed text-amber-200/80">
        {fa
          ? "این نسخه پشتیبان تصمیم است، نه تشخیص. هیچ پاسخ یا عنوانی در این برنامه جای پزشک واجد شرایط را نمی‌گیرد."
          : "This build is decision support, not diagnosis. No answer or label in it replaces a qualified clinician."}
      </p>
    </div>
  );
}
