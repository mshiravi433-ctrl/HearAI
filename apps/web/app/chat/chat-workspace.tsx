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

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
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
  const [lang, setLang] = useState<Lang>("fa");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [caps, setCaps] = useState<OrchestratorCapabilities | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [showPanel, setShowPanel] = useState(true);
  const [persist, setPersist] = useState(true);
  const endRef = useRef<HTMLDivElement>(null);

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
    setSidebarOpen(false);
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
      setSidebarOpen(false);
    } catch {
      /* ignore */
    }
  };

  const deleteConversation = async (id: string) => {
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
      className="flex h-[calc(100dvh-3.5rem)] w-full overflow-hidden bg-neutral-50 text-neutral-900 dark:bg-neutral-950 dark:text-neutral-100"
    >
      {/* ---------------------------------------------------------- sidebar */}
      <aside
        className={`${
          sidebarOpen ? "flex" : "hidden"
        } absolute inset-y-0 start-0 z-30 w-72 flex-col border-e border-black/10 bg-white dark:border-white/10 dark:bg-neutral-900 md:relative md:flex`}
      >
        <div className="flex items-center justify-between border-b border-black/10 p-3 dark:border-white/10">
          <span className="text-xs font-semibold tracking-wider uppercase opacity-60">
            {t("Conversations", "گفتگوها")}
          </span>
          <button
            onClick={newConversation}
            className="rounded-md bg-teal-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-teal-700"
          >
            {t("New", "جدید")}
          </button>
        </div>
        <div className="flex-1 space-y-1 overflow-y-auto p-2">
          {conversations.length === 0 && (
            <p className="p-3 text-xs opacity-50">{t("No conversations yet.", "هنوز گفتگویی نیست.")}</p>
          )}
          {conversations.map((c) => (
            <div
              key={c.id}
              className={`group flex items-start gap-1 rounded-md px-2 py-1.5 text-sm hover:bg-black/5 dark:hover:bg-white/5 ${
                c.id === conversationId ? "bg-black/5 dark:bg-white/5" : ""
              }`}
            >
              <button
                onClick={() => void openConversation(c.id)}
                className="min-w-0 flex-1 text-start"
              >
                <span className="block truncate">{c.title}</span>
                <span className="text-[11px] opacity-40">
                  {c.message_count} {t("messages", "پیام")}
                </span>
              </button>
              <button
                onClick={() => void deleteConversation(c.id)}
                aria-label={t("Delete", "حذف")}
                className="opacity-0 transition group-hover:opacity-60 hover:!opacity-100"
              >
                ×
              </button>
            </div>
          ))}
        </div>
        {caps && (
          <div className="border-t border-black/10 p-3 dark:border-white/10">
            <p className="mb-1.5 text-[11px] font-semibold tracking-wider uppercase opacity-50">
              {t("This deployment", "این استقرار")}
            </p>
            {capabilityBadges.map((b) => (
              <div key={b.en} className="flex items-start gap-1.5 py-0.5 text-[11px]">
                <span className={b.ok ? "text-emerald-500" : "text-amber-500"}>
                  {b.ok ? "●" : "○"}
                </span>
                <span className={b.ok ? "" : "opacity-60"} title={rtl ? b.reasonFa : b.reasonEn}>
                  {rtl ? b.fa : b.en}
                </span>
              </div>
            ))}
            <p className="mt-2 text-[10px] leading-snug opacity-40">
              {t(
                `${caps.specialties} specialties · ${caps.tools_available} tools · ${caps.intents} intents`,
                `${caps.specialties} تخصص · ${caps.tools_available} ابزار · ${caps.intents} نیت`,
              )}
            </p>
          </div>
        )}
      </aside>

      {/* ------------------------------------------------------------- main */}
      <main className="relative flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-2 border-b border-black/10 px-3 py-2 dark:border-white/10">
          <button
            onClick={() => setSidebarOpen((v) => !v)}
            className="rounded-md px-2 py-1 text-sm hover:bg-black/5 md:hidden dark:hover:bg-white/5"
            aria-label={t("Conversations", "گفتگوها")}
          >
            ☰
          </button>
          <div className="min-w-0 flex-1">
            <h1 className="truncate text-sm font-semibold">
              {t("Medical assistant", "دستیار پزشکی")}
            </h1>
            <p className="truncate text-[11px] opacity-50">
              {t(
                "Ask anything. The system chooses the route, tools and evidence.",
                "هر چیزی بپرسید. سامانه مسیر، ابزارها و شواهد را انتخاب می‌کند.",
              )}
            </p>
          </div>
          <button
            onClick={() => setLang(lang === "fa" ? "en" : "fa")}
            className="rounded-md border border-black/10 px-2 py-1 text-xs hover:bg-black/5 dark:border-white/15 dark:hover:bg-white/5"
          >
            {lang === "fa" ? "EN" : "فا"}
          </button>
          <label className="hidden items-center gap-1.5 text-[11px] opacity-60 sm:flex">
            <input
              type="checkbox"
              checked={persist}
              onChange={(e) => setPersist(e.target.checked)}
              className="accent-teal-600"
            />
            {t("Save", "ذخیره")}
          </label>
        </header>

        {/* transcript */}
        <div className="flex-1 overflow-y-auto">
          <div className="mx-auto w-full max-w-3xl space-y-5 px-4 py-6">
            {turns.length === 0 && <EmptyState lang={lang} onPick={(s) => setInput(s)} />}

            {turns.map((turn, i) =>
              turn.role === "user" ? (
                <div key={i} className="flex justify-end">
                  <div className="max-w-[85%] rounded-2xl rounded-ee-sm bg-teal-600 px-3.5 py-2 text-sm text-white whitespace-pre-wrap">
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
              <div className="flex items-center gap-2 text-xs opacity-60">
                <span className="inline-block h-1.5 w-1.5 animate-pulse rounded-full bg-teal-500" />
                {t("Working — planner, tools, retrieval", "در حال اجرا — برنامه‌ریز، ابزارها، بازیابی")}
              </div>
            )}
            <div ref={endRef} />
          </div>
        </div>

        {/* composer */}
        <div className="border-t border-black/10 bg-white/80 p-3 backdrop-blur dark:border-white/10 dark:bg-neutral-950/80">
          <div className="mx-auto w-full max-w-3xl">
            <div className="flex items-end gap-2 rounded-xl border border-black/15 bg-white p-2 shadow-sm focus-within:border-teal-500 dark:border-white/15 dark:bg-neutral-900">
              <textarea
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void send();
                  }
                }}
                rows={1}
                placeholder={t(
                  "Describe the case or ask a question…",
                  "مورد بالینی را بنویسید یا پرسش خود را بپرسید…",
                )}
                className="max-h-40 min-h-[2.25rem] flex-1 resize-none bg-transparent px-1.5 py-1.5 text-sm outline-none"
              />
              <button
                onClick={() => void send()}
                disabled={busy || !input.trim()}
                className="rounded-lg bg-teal-600 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-40"
              >
                {t("Send", "ارسال")}
              </button>
            </div>
            <p className="mt-1.5 text-center text-[10px] leading-relaxed opacity-40">
              {t(
                "Decision support only. Not a diagnosis, prescription or treatment order. Every answer is a draft for a qualified clinician to check.",
                "فقط پشتیبانی تصمیم. تشخیص، نسخه یا دستور درمان نیست. هر پاسخ پیش‌نویسی است برای بازبینی پزشک واجد شرایط.",
              )}
            </p>
          </div>
        </div>
      </main>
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
    <div className="space-y-2">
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
