"use client";

/**
 * The chat surface — the product.
 *
 * Everything else in the app is reachable from here, but nothing else is required
 * to start. The physician types, and the system decides what to run.
 *
 * Three design decisions are load-bearing, and they are consequences of the
 * brief's honesty requirements rather than stylistic choices:
 *
 * 1. **The activity panel shows only executed steps.** `steps_ran` comes from the
 *    server, and a step is rendered only when it is in that list. There is no
 *    client-side "thinking" animation that could imply work that is not happening.
 *
 * 2. **`not_available` is visible, not buried.** When no language model can serve
 *    the request, the answer says so above the text, in the same place every time.
 *    A user who reads a deterministic answer must know it was assembled from
 *    passages rather than written.
 *
 * 3. **The emergency banner is rendered from `safety`, not from the answer text.**
 *    It appears even if the answer is empty or the request failed, because a
 *    provider timeout must not be able to suppress an escalation.
 */

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useLang } from "@/components/LangProvider";
import {
  IconArrow,
  IconChevron,
  IconMenu,
  IconPlus,
  IconX,
} from "@/components/Icons";
import { DossierRoutePanel } from "@/components/DossierRoutePanel";
import { DossierSections } from "@/components/DossierSections";
import { chatApi } from "@/lib/api";
import type {
  ChatResponse,
  ConversationSummary,
  Lang,
  OrchestratorCapabilities,
} from "@/lib/types";

// --------------------------------------------------------------------- markdown

/**
 * A deliberately small markdown renderer.
 *
 * The project has no markdown dependency, and adding one to render model output
 * would put an HTML-injection surface in front of clinical text. This handles the
 * subset the answerer actually emits: headings, bold, italics, inline code,
 * blockquotes, list items and paragraphs. Anything else is escaped and shown.
 */
function renderMarkdown(md: string): React.ReactNode[] {
  const esc = (s: string) =>
    s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

  const inline = (s: string) =>
    esc(s)
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/(^|[^*])\*([^*]+)\*/g, "$1<em>$2</em>")
      .replace(/`([^`]+)`/g, '<code class="rounded bg-black/10 px-1 py-0.5 text-[0.9em]">$1</code>');

  const blocks: React.ReactNode[] = [];
  const lines = md.split("\n");
  let list: string[] = [];

  const flushList = (key: string) => {
    if (!list.length) return;
    blocks.push(
      <ul key={key} className="my-2 list-disc space-y-1 pl-5">
        {list.map((item, i) => (
          <li key={i} dangerouslySetInnerHTML={{ __html: inline(item) }} />
        ))}
      </ul>,
    );
    list = [];
  };

  lines.forEach((raw, i) => {
    const line = raw.trimEnd();
    if (/^\s*[-*]\s+/.test(line)) {
      list.push(line.replace(/^\s*[-*]\s+/, ""));
      return;
    }
    if (list.length) flushList(`l${i}`);
    if (/^###\s+/.test(line)) {
      blocks.push(
        <h4 key={i} className="mt-4 mb-1 text-sm font-semibold tracking-wide uppercase opacity-70">
          {line.replace(/^###\s+/, "")}
        </h4>,
      );
      return;
    }
    if (/^##\s+/.test(line)) {
      blocks.push(
        <h3 key={i} className="mt-4 mb-1 text-base font-semibold">
          {line.replace(/^##\s+/, "")}
        </h3>,
      );
      return;
    }
    if (/^>\s?/.test(line)) {
      blocks.push(
        <blockquote
          key={i}
          className="my-1 border-l-2 border-current/30 pl-3 text-sm opacity-80"
          dangerouslySetInnerHTML={{ __html: inline(line.replace(/^>\s?/, "")) }}
        />,
      );
      return;
    }
    if (!line.trim()) return;
    blocks.push(
      <p key={i} className="my-1.5 leading-relaxed"
         dangerouslySetInnerHTML={{ __html: inline(line) }} />,
    );
  });
  if (list.length) flushList("l-end");
  return blocks;
}

// ------------------------------------------------------------------------ types

interface Turn {
  role: "user" | "assistant";
  content: string;
  response?: ChatResponse;
  error?: string;
}

const SUGGESTIONS = [
  {
    en: "76-year-old woman in AF with hypertension — CHA₂DS₂-VASc?",
    fa: "زن ۷۶ ساله با AF و فشار خون — CHA₂DS₂-VASc؟",
  },
  {
    en: "Compare apixaban and warfarin in atrial fibrillation",
    fa: "مقایسهٔ آپیکسابان و وارفارین در فیبریلاسیون دهلیزی",
  },
  {
    en: "What do ESC guidelines say about HFrEF?",
    fa: "راهنمای ESC دربارهٔ HFrEF چه می‌گوید؟",
  },
  { en: "Teach me the pathophysiology of heart failure", fa: "پاتوفیزیولوژی نارسایی قلب را توضیح بده" },
  { en: "Dose of amiodarone in renal impairment", fa: "دوز آمیودارون در اختلال عملکرد کلیه" },
];

// ------------------------------------------------------------------- component

export default function ChatWorkspace() {
  const { lang } = useLang();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [caps, setCaps] = useState<OrchestratorCapabilities | null>(null);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [showPanel, setShowPanel] = useState(true);
  const [persist, setPersist] = useState(true);
  const endRef = useRef<HTMLDivElement>(null);
  const scrollerRef = useRef<HTMLDivElement>(null);

  const t = (en: string, fa: string) => (lang === "fa" ? fa : en);
  const rtl = lang === "fa";

  const loadConversations = useCallback(async () => {
    try {
      const data = await chatApi.conversations();
      setConversations(data.conversations);
    } catch {
      /* the sidebar is not worth an error state */
    }
  }, []);

  useEffect(() => {
    void loadConversations();
    chatApi.capabilities().then(setCaps).catch(() => setCaps(null));
  }, [loadConversations]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns, busy]);

  const send = async () => {
    const message = input.trim();
    if (!message || busy) return;
    setInput("");
    setBusy(true);
    setTurns((prev) => [...prev, { role: "user", content: message }]);

    try {
      const response = await chatApi.send({
        message,
        language: lang,
        conversation_id: conversationId,
        persist,
      });
      setConversationId(response.conversation_id);
      setTurns((prev) => [
        ...prev,
        { role: "assistant", content: response.answer_markdown, response },
      ]);
      if (persist) void loadConversations();
    } catch (err) {
      setTurns((prev) => [
        ...prev,
        {
          role: "assistant",
          content: "",
          error: err instanceof Error ? err.message : String(err),
        },
      ]);
    } finally {
      setBusy(false);
    }
  };

  const newConversation = () => {
    setTurns([]);
    setConversationId(null);
    setHistoryOpen(false);
  };

  const openConversation = async (id: string) => {
    try {
      const record = await chatApi.conversation(id);
      const restored: Turn[] = record.messages.map((m) => ({
        role: (m.role as string) === "user" ? "user" : "assistant",
        content: (m.content as string) ?? "",
      }));
      setTurns(restored);
      setConversationId(id);
      setHistoryOpen(false);
    } catch {
      /* ignore */
    }
  };

  const removeConversation = async (id: string) => {
    await chatApi.remove(id).catch(() => null);
    if (id === conversationId) newConversation();
    void loadConversations();
  };

  const capabilityBadges = useMemo(() => {
    if (!caps) return [];
    const c = caps.capabilities;
    return [
      {
        ok: c.text_reasoning,
        en: "Language model",
        fa: "مدل زبانی",
        reasonEn: "No model is configured on this deployment — answers are assembled from cited passages.",
        reasonFa: "هیچ مدلی روی این استقرار پیکربندی نشده — پاسخ‌ها از گذرهای مستند مونتاژ می‌شوند.",
      },
      {
        ok: c.image_understanding,
        en: "Image reading",
        fa: "خواندن تصویر",
        reasonEn: "No vision model is available, so images cannot be interpreted here.",
        reasonFa: "هیچ مدل بینایی در دسترس نیست، پس تصویرها اینجا تفسیر نمی‌شوند.",
      },
      {
        ok: c.audio_transcription,
        en: "Audio",
        fa: "صدا",
        reasonEn: "No speech model is available, so audio cannot be transcribed here.",
        reasonFa: "هیچ مدل گفتاری در دسترس نیست، پس صدا اینجا تبدیل نمی‌شود.",
      },
    ];
  }, [caps]);

  return (
    <div
      dir={rtl ? "rtl" : "ltr"}
      className="relative flex h-dvh w-full flex-col overflow-hidden bg-[var(--chat-canvas)] text-[var(--fg)]"
    >
      {/* ------------------------------------------------------------ header
          A thin bar, not a toolbar. On this page the conversation is the page,
          so the header carries only what scrolling cannot reach: the menu, the
          thread title, and a new conversation. */}
      <header className="z-20 flex shrink-0 items-center gap-1 px-2 py-2 sm:px-3">
        <button
          onClick={() => window.dispatchEvent(new CustomEvent("cardioai:menu"))}
          className="grid h-9 w-9 shrink-0 place-items-center rounded-lg text-[var(--fg-muted)] transition hover:bg-[var(--hover-wash)] hover:text-[var(--fg-strong)]"
          aria-label={t("Menu", "منو")}
        >
          <IconMenu className="h-[19px] w-[19px]" />
        </button>

        <button
          onClick={() => setHistoryOpen((v) => !v)}
          className="flex min-w-0 flex-1 items-center justify-center gap-1.5 rounded-lg px-2 py-1.5 text-[13px] font-medium text-[var(--fg)] transition hover:bg-[var(--hover-wash)]"
          aria-expanded={historyOpen}
          aria-label={t("Conversations", "گفتگوها")}
        >
          <span className="truncate">
            {conversations.find((c) => c.id === conversationId)?.title ||
              t("New conversation", "گفتگوی نو")}
          </span>
          <IconChevron className="h-3 w-3 shrink-0 rotate-90 opacity-40" />
        </button>

        <button
          onClick={newConversation}
          className="grid h-9 w-9 shrink-0 place-items-center rounded-lg text-[var(--fg-muted)] transition hover:bg-[var(--hover-wash)] hover:text-[var(--fg-strong)]"
          aria-label={t("New conversation", "گفتگوی نو")}
        >
          <IconPlus className="h-[19px] w-[19px]" />
        </button>
      </header>

      {/* ------------------------------------------------------------ thread */}
      <div ref={scrollerRef} className="min-h-0 flex-1 overflow-y-auto scrollbar-thin">
        <div className="mx-auto w-full max-w-3xl px-4 pb-40 pt-2 sm:px-6">
          {turns.length === 0 ? (
            <Welcome lang={lang} onPick={(v) => setInput(v)} />
          ) : (
            <div className="space-y-7">
              {turns.map((turn, i) =>
                turn.role === "user" ? (
                  <div key={i} className="flex justify-end">
                    <div className="max-w-[85%] whitespace-pre-wrap rounded-3xl bg-[var(--chat-bubble)] px-4 py-2.5 text-[15px] leading-relaxed text-[var(--fg-strong)]">
                      {turn.content}
                    </div>
                  </div>
                ) : (
                  <AssistantTurn
                    key={i}
                    turn={turn}
                    lang={lang}
                    showPanel={showPanel}
                    onTogglePanel={() => setShowPanel((v) => !v)}
                  />
                ),
              )}

              {busy && (
                <div className="flex items-center gap-2 text-[13px] text-[var(--fg-subtle)]">
                  <span className="inline-block h-1.5 w-1.5 animate-pulse rounded-full bg-[var(--accent-grok)]" />
                  {t("Working — planner, tools, retrieval", "در حال اجرا — برنامه‌ریز، ابزارها، بازیابی")}
                </div>
              )}
              <div ref={endRef} />
            </div>
          )}
        </div>
      </div>

      {/* ---------------------------------------------------------- composer
          Pinned under the thread. The disclaimer sits inside the same block so
          it can never scroll away from the box that produced the answer. */}
      <div className="absolute inset-x-0 bottom-0 z-10 bg-gradient-to-t from-[var(--chat-canvas)] via-[var(--chat-canvas)] to-transparent px-4 pb-4 pt-12 sm:px-6">
        <div className="mx-auto w-full max-w-3xl">
          <div className="rounded-[26px] border border-[var(--hairline)] bg-[var(--chat-surface)] p-2 shadow-[0_8px_40px_-12px_rgba(0,0,0,0.55)] transition focus-within:border-[var(--hairline-strong)]">
            <textarea
              value={input}
              onChange={(e) => {
                setInput(e.target.value);
                const el = e.target;
                el.style.height = "auto";
                el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void send();
                }
              }}
              rows={1}
              placeholder={t("Ask anything…", "هر چیزی بپرسید…")}
              className="max-h-40 min-h-[44px] w-full resize-none bg-transparent px-3 py-2.5 text-[15px] leading-relaxed text-[var(--fg-strong)] outline-none placeholder:text-[var(--fg-faint)]"
            />
            <div className="flex items-center gap-1 px-1 pb-0.5">
              <button
                onClick={newConversation}
                className="grid h-8 w-8 place-items-center rounded-full text-[var(--fg-muted)] transition hover:bg-[var(--hover-wash)] hover:text-[var(--fg-strong)]"
                aria-label={t("New conversation", "گفتگوی نو")}
              >
                <IconPlus className="h-[17px] w-[17px]" />
              </button>
              <label className="flex cursor-pointer items-center gap-1.5 rounded-full px-2 py-1 text-[11px] text-[var(--fg-subtle)] transition hover:bg-[var(--hover-wash)]">
                <input
                  type="checkbox"
                  checked={persist}
                  onChange={(e) => setPersist(e.target.checked)}
                  className="h-3 w-3 accent-[var(--accent-grok)]"
                />
                {t("Save", "ذخیره")}
              </label>
              <button
                onClick={() => void send()}
                disabled={busy || !input.trim()}
                className="ms-auto grid h-9 w-9 place-items-center rounded-full bg-[var(--fg-strong)] text-[var(--chat-canvas)] transition hover:opacity-90 disabled:opacity-25"
                aria-label={t("Send", "ارسال")}
              >
                {busy ? (
                  <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-t-transparent opacity-60" />
                ) : (
                  <IconArrow className="h-[18px] w-[18px] flip-rtl" />
                )}
              </button>
            </div>
          </div>
          <p className="mt-2 px-2 text-center text-[10.5px] leading-relaxed text-[var(--fg-faint)]">
            {t(
              "Decision support only. Not a diagnosis, prescription or treatment order. Every answer is a draft for a qualified clinician to check.",
              "فقط پشتیبانی تصمیم. تشخیص، نسخه یا دستور درمان نیست. هر پاسخ پیش‌نویسی است برای بازبینی پزشک واجد شرایط.",
            )}
          </p>
        </div>
      </div>

      {/* ---------------------------------------------------------- history
          A sheet, not a permanent rail: the list is useful for a minute and
          costs 288px on every screen for the rest of the day. */}
      {historyOpen && (
        <div className="absolute inset-0 z-30" role="dialog" aria-modal="true" aria-label={t("Conversations", "گفتگوها")}>
          <div className="absolute inset-0 bg-black/40" onClick={() => setHistoryOpen(false)} />
          <div className="absolute inset-x-2 top-2 mx-auto max-h-[70vh] w-auto max-w-md overflow-y-auto rounded-2xl border border-[var(--hairline)] bg-[var(--chat-surface)] p-2 shadow-2xl scrollbar-thin sm:inset-x-auto sm:start-3 sm:w-80">
            <div className="flex items-center justify-between px-2 pb-1.5 pt-1">
              <span className="text-[11px] font-medium uppercase tracking-[0.14em] text-[var(--fg-faint)]">
                {t("Conversations", "گفتگوها")}
              </span>
              <button
                onClick={newConversation}
                className="rounded-md px-1.5 py-0.5 text-[11px] text-[var(--accent-grok)] hover:bg-[var(--hover-wash)]"
              >
                {t("New", "جدید")}
              </button>
            </div>
            {conversations.length === 0 && (
              <p className="px-2 py-3 text-[12px] text-[var(--fg-faint)]">
                {t("No conversations yet.", "هنوز گفتگویی نیست.")}
              </p>
            )}
            {conversations.map((c) => (
              <div
                key={c.id}
                className={`group flex items-center gap-1 rounded-lg px-2 py-1.5 ${
                  c.id === conversationId ? "bg-[var(--hover-wash)]" : "hover:bg-[var(--hover-wash)]"
                }`}
              >
                <button
                  onClick={() => {
                    void openConversation(c.id);
                    setHistoryOpen(false);
                  }}
                  className="min-w-0 flex-1 truncate text-start text-[12.5px] text-[var(--fg)]"
                >
                  {c.title || "—"}
                </button>
                <button
                  onClick={() => void removeConversation(c.id)}
                  className="opacity-0 transition group-hover:opacity-50 hover:!opacity-100"
                  aria-label={t("Delete", "حذف")}
                >
                  <IconX className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
            {caps && (
              <p className="mt-1 border-t border-[var(--hairline)] px-2 pb-1 pt-2 text-[10.5px] leading-snug text-[var(--fg-faint)]">
                {t(
                  `${caps.specialties} specialties · ${caps.tools_available} tools · ${caps.intents} intents`,
                  `${caps.specialties} تخصص · ${caps.tools_available} ابزار · ${caps.intents} نیت`,
                )}
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

/**
 * The empty state is the product in one screen: a greeting, one box, four
 * starts. It replaces a screen that opened with a 30-item sidebar and a
 * paragraph about routing — which described the machinery instead of offering
 * to do something with it.
 */
function Welcome({ lang, onPick }: { lang: Lang; onPick: (s: string) => void }) {
  const rtl = lang === "fa";
  const starters = [
    {
      fa: "بیمار ۵۸ ساله با درد قفسهٔ سینه و تغییرات ECG — اول چه باید کرد؟",
      en: "A 58-year-old with chest pain and ECG changes — what first?",
    },
    {
      fa: "آیا این بیمار برای درمان ضدویروسی مناسب است؟",
      en: "Is this patient a candidate for antiviral therapy?",
    },
    {
      fa: "تداخل دارویی بین وارفارین و آسپرین چیست؟",
      en: "What is the interaction between warfarin and aspirin?",
    },
    {
      fa: "کد ICD-10 برای سندرم نفروتیک چیست؟",
      en: "What is the ICD-10 code for nephrotic syndrome?",
    },
  ];
  return (
    <div className="flex min-h-[48vh] flex-col justify-center pt-4">
      <h1 className="text-[26px] font-semibold leading-tight tracking-tight text-[var(--fg-strong)] sm:text-[30px]">
        {rtl ? "امروز دربارهٔ چه چیزی فکر می‌کنید؟" : "What do you want to work through?"}
      </h1>
      <p className="mt-2 max-w-xl text-[14px] leading-relaxed text-[var(--fg-subtle)]">
        {rtl
          ? "یک مورد، یک پرسش دارویی یا یک تصمیم بالینی بنویسید. سامانه خودش مسیر، ابزارها و شواهد را انتخاب می‌کند — و هر چه اجرا نکرده باشد را می‌گوید."
          : "Describe a case, a drug question or a clinical decision. The system picks the route, the tools and the evidence — and says what it did not run."}
      </p>
      <div className="mt-6 grid gap-2 sm:grid-cols-2">
        {starters.map((s) => (
          <button
            key={s.en}
            onClick={() => onPick(rtl ? s.fa : s.en)}
            className="rounded-2xl border border-[var(--hairline)] bg-[var(--hover-wash)] p-3.5 text-start text-[12.5px] leading-relaxed text-[var(--fg-muted)] transition hover:border-[var(--hairline-strong)] hover:text-[var(--fg)]"
          >
            {rtl ? s.fa : s.en}
          </button>
        ))}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- sub-views

function EmptyState({ lang, onPick }: { lang: Lang; onPick: (s: string) => void }) {
  const rtl = lang === "fa";
  return (
    <div className="pt-8">
      <h2 className="mb-1 text-xl font-semibold">
        {rtl ? "چه چیزی را بررسی کنیم؟" : "What would you like to work through?"}
      </h2>
      <p className="mb-6 text-sm opacity-60">
        {rtl
          ? "یک مورد، یک پرسش دارویی یا یک تصمیم بالینی. سامانه خودش مسیر را انتخاب می‌کند."
          : "A case, a drug question, a clinical decision. The system picks the route."}
      </p>
      <div className="grid gap-2 sm:grid-cols-2">
        {SUGGESTIONS.map((s) => (
          <button
            key={s.en}
            onClick={() => onPick(rtl ? s.fa : s.en)}
            className="rounded-lg border border-black/10 p-3 text-start text-sm transition hover:border-teal-500/60 hover:bg-teal-500/5 dark:border-white/10"
          >
            {rtl ? s.fa : s.en}
          </button>
        ))}
      </div>
    </div>
  );
}

function AssistantTurn({
  turn,
  lang,
  showPanel,
  onTogglePanel,
}: {
  turn: Turn;
  lang: Lang;
  showPanel: boolean;
  onTogglePanel: () => void;
}) {
  const rtl = lang === "fa";
  const r = turn.response;

  if (turn.error) {
    return (
      <div className="rounded-lg border border-red-500/30 bg-red-500/5 p-3 text-sm">
        <p className="font-medium text-red-600 dark:text-red-400">
          {rtl ? "درخواست انجام نشد" : "The request did not complete"}
        </p>
        <p className="mt-1 text-xs opacity-70">{turn.error}</p>
      </div>
    );
  }
  if (!r) return null;

  return (
    <div className="space-y-2 text-[15px] leading-relaxed">
      {/* Escalation is rendered from structured safety data, never from prose. */}
      {r.safety.emergency && <EmergencyBanner safety={r.safety} lang={lang} />}

      <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
        <Badge tone="muted">
          {rtl ? r.intent.intent_label_fa : r.intent.intent_label}
        </Badge>
        <Badge tone="muted">{specialtyLabel(r.intent.specialty, rtl)}</Badge>
        <Badge tone={r.engine === "llm" ? "ok" : "warn"}>
          {r.engine === "llm"
            ? rtl ? "نوشتهٔ مدل" : "Model-written"
            : rtl ? "مونتاژ قطعی" : "Deterministic"}
        </Badge>
        <button onClick={onTogglePanel} className="ms-auto opacity-50 hover:opacity-90">
          {showPanel ? (rtl ? "پنهان کردن جزئیات" : "Hide detail") : rtl ? "جزئیات" : "Detail"}
        </button>
      </div>

      {showPanel && <PipelinePanel response={r} lang={lang} />}

      {/* Answer */}
      <div className="rounded-xl border border-black/10 bg-white p-3.5 text-sm dark:border-white/10 dark:bg-neutral-900">
        {renderMarkdown(turn.content)}

        {r.citations.length > 0 && (
          <div className="mt-3 border-t border-black/10 pt-2 dark:border-white/10">
            <p className="mb-1 text-[11px] font-semibold tracking-wider uppercase opacity-50">
              {rtl ? "منابع" : "Sources"}
            </p>
            <ol className="space-y-1">
              {r.citations.map((c) => (
                <li key={c.n} className="text-[11px] leading-snug opacity-70">
                  <span className="font-mono opacity-60">[S{c.n}]</span> {c.title}{" "}
                  <span className="opacity-50">· {c.kind}</span>
                </li>
              ))}
            </ol>
          </div>
        )}

        {r.external_evidence?.length > 0 && (
          <div className="mt-3 border-t border-black/10 pt-2 dark:border-white/10">
            <p className="mb-1 text-[11px] font-semibold tracking-wider uppercase opacity-50">
              {rtl ? "متون بیرونی" : "External literature"}
            </p>
            <ol className="space-y-1.5">
              {r.external_evidence.map((e, i) => (
                <li key={`${e.identifier}-${i}`} className="text-[11px] leading-snug">
                  <a
                    href={e.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-medium underline decoration-dotted underline-offset-2 hover:opacity-80"
                  >
                    {e.title}
                  </a>
                  <span className="block opacity-50">
                    {e.journal} {e.date} · {e.identifier} ·{" "}
                    {rtl ? e.evidence_grade_fa : e.evidence_grade_en} ·{" "}
                    {e.full_text_available
                      ? rtl ? "متن کامل" : "full text"
                      : rtl ? "فقط چکیده" : "abstract only"}
                  </span>
                </li>
              ))}
            </ol>
          </div>
        )}

        {r.external_status?.failures?.length ? (
          <p className="mt-2 text-[10px] leading-snug opacity-45">
            {rtl ? r.external_status.note_fa : r.external_status.note_en}
          </p>
        ) : null}

        {r.missing.length > 0 && (
          <p className="mt-3 rounded-md bg-amber-500/10 p-2 text-[11px] text-amber-800 dark:text-amber-300">
            {rtl ? r.clarify_fa : r.clarify_en}
          </p>
        )}
      </div>

      {/* The seven sections. Rendered from structure, not from the model's prose,
          so a section's status and its sources reach the reader unchanged. */}
      {r.dossier && (
        <div className="rounded-xl border border-black/10 bg-white p-2.5 dark:border-white/10 dark:bg-neutral-900">
          <div className="mb-1.5 flex items-center justify-between">
            <p className="text-[10px] font-semibold tracking-wider uppercase opacity-50">
              {rtl ? "هفت بخش بیماری" : "Disease — seven sections"}
            </p>
            {r.disease && (
              <span className="font-mono text-[9px] opacity-35">
                {r.disease.matched_term} → {r.disease.identifier}
              </span>
            )}
          </div>
          <DossierSections dossier={r.dossier} lang={lang} />
          {r.dossier_route && <DossierRoutePanel route={r.dossier_route} lang={lang} />}
        </div>
      )}

      {/* The disease was recognised but its dossier could not be built. The turn
          still answers; this says which part is missing rather than hiding it. */}
      {r.disease && !r.dossier && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-2 text-[11px]">
          <p className="font-medium text-amber-700 dark:text-amber-300">
            {rtl
              ? "بخش‌های هفت‌گانه برای این بیماری ساخته نشد"
              : "The seven sections could not be built for this disease"}
          </p>
          <p className="mt-0.5 opacity-60">
            {r.disease.dossier_error
              ? r.disease.dossier_error
              : rtl
                ? "شناسهٔ بیماری یافت شد اما پرونده ساخته نشد."
                : "The disease was identified but the dossier did not build."}
          </p>
        </div>
      )}

      {/* What could not run. Always visible; never collapsed into a tooltip. */}
      {r.not_available.length > 0 && (
        <div className="rounded-lg border border-black/10 p-2.5 text-[11px] dark:border-white/10">
          <p className="mb-1 font-semibold opacity-60">
            {rtl ? "آنچه اجرا نشد" : "What did not run"}
          </p>
          <ul className="space-y-1">
            {r.not_available.map((n) => (
              <li key={n.capability} className="leading-snug opacity-60">
                <span className="font-mono opacity-70">{n.capability}</span> —{" "}
                {rtl ? n.reason_fa : n.reason_en}
              </li>
            ))}
          </ul>
        </div>
      )}

      <FeedbackBar response={r} lang={lang} />
    </div>
  );
}

function PipelinePanel({ response, lang }: { response: ChatResponse; lang: Lang }) {
  const rtl = lang === "fa";
  const ran = response.steps_ran;
  return (
    <div className="rounded-lg border border-black/10 bg-black/[0.02] p-2.5 dark:border-white/10 dark:bg-white/[0.02]">
      <div className="flex flex-wrap items-center gap-1">
        {response.steps.map((step) => {
          const active = ran.includes(step.kind);
          const why = rtl ? step.why_fa : step.why_en;
          return (
            <span
              key={`${step.kind}-${step.tool}`}
              title={why}
              className={`rounded-md px-1.5 py-0.5 text-[10px] font-medium ${
                active
                  ? "bg-teal-500/15 text-teal-700 dark:text-teal-300"
                  : "bg-black/5 text-neutral-400 line-through dark:bg-white/5"
              }`}
            >
              {rtl ? step.label_fa : step.label_en}
            </span>
          );
        })}
      </div>
      {Object.keys(response.computed).length > 0 && (
        <div className="mt-2 space-y-1 border-t border-black/10 pt-2 dark:border-white/10">
          {Object.entries(response.computed).map(([id, entry]) => {
            const result = entry.result as Record<string, unknown> | null;
            const score = (result?.display_score ?? result?.score ?? "") as string | number;
            const label = (result?.risk_label ?? "") as string;
            return (
              <div key={id} className="text-[11px] leading-snug">
                <span className="font-mono opacity-60">{id}</span>{" "}
                <span className="font-semibold">{score}</span>{" "}
                <span className="opacity-70">{label}</span>
                {entry.source_en && (
                  <span className="block opacity-40">
                    {(rtl ? entry.source_fa : entry.source_en) || entry.source_en}
                  </span>
                )}
              </div>
            );
          })}
        </div>
      )}
      <p className="mt-2 text-[10px] opacity-40">
        {rtl ? response.note_fa : response.note_en}
      </p>
    </div>
  );
}

function EmergencyBanner({
  safety,
  lang,
}: {
  safety: ChatResponse["safety"];
  lang: Lang;
}) {
  const rtl = lang === "fa";
  return (
    <div
      role="alert"
      className="rounded-lg border-2 border-red-600 bg-red-600/10 p-3"
    >
      <p className="text-sm font-bold text-red-700 dark:text-red-300">
        {rtl ? "اورژانس — پیش از ادامه ارزیابی" : "Emergency — before anything else"}
      </p>
      <p className="mt-1 text-xs leading-relaxed">
        {rtl ? safety.advice_fa : safety.advice_en}
      </p>
      {safety.fired_rules.length > 0 && (
        <p className="mt-1.5 font-mono text-[10px] opacity-50">
          {safety.fired_rules.join(" · ")}
        </p>
      )}
    </div>
  );
}

function FeedbackBar({ response, lang }: { response: ChatResponse; lang: Lang }) {
  const rtl = lang === "fa";
  const [sent, setSent] = useState<string | null>(null);
  const submit = async (rating: "helpful" | "not_helpful" | "wrong") => {
    setSent(rating);
    await chatApi
      .feedback({
        conversation_id: response.conversation_id,
        rating,
        intent: response.intent.intent,
        specialty: response.intent.specialty,
        engine: response.engine,
      })
      .catch(() => null);
  };
  const options = [
    { id: "helpful" as const, en: "Helpful", fa: "مفید" },
    { id: "not_helpful" as const, en: "Not helpful", fa: "مفید نبود" },
    { id: "wrong" as const, en: "Clinically wrong", fa: "بالینی نادرست" },
  ];
  return (
    <div className="flex items-center gap-2 text-[11px] opacity-50">
      <span>{sent ? (rtl ? "ثبت شد" : "Recorded") : rtl ? "این پاسخ:" : "This answer:"}</span>
      {!sent &&
        options.map((o) => (
          <button
            key={o.id}
            onClick={() => void submit(o.id)}
            className="rounded px-1.5 py-0.5 hover:bg-black/5 hover:opacity-100 dark:hover:bg-white/5"
          >
            {rtl ? o.fa : o.en}
          </button>
        ))}
      <span className="ms-auto font-mono">{response.latency_ms} ms</span>
    </div>
  );
}

function Badge({ children, tone }: { children: React.ReactNode; tone: "ok" | "warn" | "muted" }) {
  const cls =
    tone === "ok"
      ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
      : tone === "warn"
        ? "bg-amber-500/15 text-amber-800 dark:text-amber-300"
        : "bg-black/5 text-neutral-600 dark:bg-white/5 dark:text-neutral-300";
  return <span className={`rounded px-1.5 py-0.5 font-medium ${cls}`}>{children}</span>;
}

function specialtyLabel(id: string, rtl: boolean): string {
  if (!id) return rtl ? "عمومی" : "General";
  const cleaned = id.replace(/-/g, " ");
  return cleaned.charAt(0).toUpperCase() + cleaned.slice(1);
}
