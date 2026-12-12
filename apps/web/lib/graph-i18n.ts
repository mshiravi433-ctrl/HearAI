/**
 * Bilingual labels for the knowledge-graph layer.
 *
 * Kept in one file rather than scattered through components so that the Persian
 * and English wording stay in step, and so a clinical reviewer can read all the
 * interface copy in one place.
 */

import type { Lang } from "./types";

type Pair = { en: string; fa: string };

export const GRAPH_TEXT = {
  navKnowledgeGraph: { en: "Knowledge graph", fa: "گراف دانش" },
  navEvidence: { en: "Evidence centre", fa: "مرکز شواهد" },

  graphEyebrow: { en: "Medical knowledge engine", fa: "موتور دانش پزشکی" },
  graphTitle: { en: "Cardiovascular knowledge graph", fa: "گراف دانش قلب‌و‌عروق" },
  graphDescription: {
    en: "How cardiovascular concepts actually connect — mechanisms, pathways, findings and treatments, each edge carrying the document that supports it.",
    fa: "این‌که مفاهیم قلب‌و‌عروق واقعاً چگونه به هم متصل‌اند — مکانیسم‌ها، مسیرها، یافته‌ها و درمان‌ها؛ هر یال سندی دارد که آن را پشتیبانی می‌کند.",
  },

  searchPlaceholder: {
    en: "Search a concept — hypertension, HFpEF, MYBPC3, mitral valve…",
    fa: "جستجوی یک مفهوم — فشار خون، HFpEF، MYBPC3، دریچه میترال…",
  },
  searchHint: {
    en: "Search works in Persian and English.",
    fa: "جستجو در هر دو زبان فارسی و انگلیسی کار می‌کند.",
  },

  mechanismExplorer: { en: "Mechanism explorer", fa: "کاوشگر مکانیسم" },
  mechanismExplorerDesc: {
    en: "Trace how one entity leads to another. The engine prefers the route that explains the mechanism over the shortest route.",
    fa: "مسیر رسیدن یک مفهوم به مفهوم دیگر را دنبال کنید. موتور مسیری را ترجیح می‌دهد که مکانیسم را توضیح می‌دهد، نه کوتاه‌ترین مسیر.",
  },
  from: { en: "From", fa: "از" },
  to: { en: "To", fa: "به" },
  trace: { en: "Trace the mechanism", fa: "ترسیم مکانیسم" },
  tracing: { en: "Tracing…", fa: "در حال ترسیم…" },
  hops: { en: "steps", fa: "گام" },
  weakestLink: { en: "weakest link", fa: "ضعیف‌ترین حلقه" },
  modeMechanism: { en: "Mechanism", fa: "مکانیسم" },
  modeShortest: { en: "Shortest", fa: "کوتاه‌ترین" },
  noPath: {
    en: "No chain of recorded relationships connects these two within the step limit.",
    fa: "هیچ زنجیره‌ای از روابط ثبت‌شده این دو را در محدوده گام‌ها به هم متصل نمی‌کند.",
  },
  noPathNote: {
    en: "A missing path is reported as missing rather than synthesised.",
    fa: "مسیر ناموجود به‌عنوان ناموجود گزارش می‌شود و ساخته نمی‌شود.",
  },

  neighbourhood: { en: "Neighbourhood", fa: "همسایگی" },
  depth: { en: "Depth", fa: "عمق" },
  selectConcept: {
    en: "Select any node in the graph, or search above, to inspect its connections.",
    fa: "هر گره‌ای را در گراف انتخاب کنید یا بالا جستجو کنید تا اتصالات آن را ببینید.",
  },
  relationships: { en: "relationships", fa: "رابطه" },
  outgoing: { en: "Leads to", fa: "منجر می‌شود به" },
  incoming: { en: "Led to by", fa: "ناشی از" },
  noRelationships: {
    en: "This concept has no recorded relationships.",
    fa: "برای این مفهوم رابطه‌ای ثبت نشده است.",
  },

  graphStats: { en: "Graph coverage", fa: "پوشش گراف" },
  nodes: { en: "concepts", fa: "مفهوم" },
  edges: { en: "relationships", fa: "رابطه" },
  documents: { en: "verified sources", fa: "سند تأییدشده" },
  guidelines: { en: "guidelines", fa: "راهنمای بالینی" },

  tierLegend: { en: "What the evidence tiers mean", fa: "معنای سطوح شواهد" },

  evidenceEyebrow: { en: "Provenance", fa: "منشأ" },
  evidenceTitle: { en: "Evidence centre", fa: "مرکز شواهد" },
  evidenceDescription: {
    en: "Every source registered in CardioAI, verified against the publisher or PubMed, with the relationships it supports.",
    fa: "همه منابع ثبت‌شده در CardioAI، تأییدشده در برابر ناشر یا PubMed، همراه با روابطی که پشتیبانی می‌کنند.",
  },
  registeredSources: { en: "Registered sources", fa: "منابع ثبت‌شده" },
  gapsTitle: { en: "What this platform does not yet cover", fa: "آنچه این پلتفرم هنوز پوشش نمی‌دهد" },
  gapsLead: {
    en: "A reference work that cannot list its own holes should not be trusted about its contents.",
    fa: "مرجعی که نتواند حفره‌های خودش را فهرست کند، درباره محتوایش قابل اعتماد نیست.",
  },
  accessFree: { en: "Open access", fa: "دسترسی آزاد" },
  accessSubscription: { en: "Subscription", fa: "اشتراکی" },

  reviewStatusLabel: { en: "Content status", fa: "وضعیت محتوا" },
  reviewStatusNote: {
    en: "This graph is seeded from published guidelines and has not yet been signed off by a clinical review board. Treat it as a structured bibliography, not as settled clinical policy.",
    fa: "این گراف از راهنماهای منتشرشده ساخته شده و هنوز به تأیید هیئت بازبینی بالینی نرسیده است. آن را یک کتاب‌شناسی ساختاریافته بدانید، نه سیاست بالینی نهایی.",
  },
} as const;

export function t(key: keyof typeof GRAPH_TEXT, lang: Lang): string {
  return GRAPH_TEXT[key][lang];
}
