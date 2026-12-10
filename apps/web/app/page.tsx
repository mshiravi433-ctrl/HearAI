import { HomeClient, type Stats, type Aggregates } from "./home-client";

// Counts change when the knowledge base is reseeded, so never cache the page.
export const dynamic = "force-dynamic";

const API_URL = (process.env.CARDIOAI_API_URL ?? "http://127.0.0.1:8000").replace(
  /\/$/,
  "",
);

/**
 * Fetches the knowledge-base counts on the server.
 *
 * Rendering them into the HTML means the landing page states the real size of
 * the knowledge base even before hydration, and never shows a misleading zero
 * for a working deployment.
 */
async function loadStats(): Promise<Stats | null> {
  try {
    const res = await fetch(`${API_URL}/api/v1/health`, {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    if (!res.ok) return null;
    const body = (await res.json()) as { knowledge_base?: Stats };
    return body.knowledge_base ?? null;
  } catch {
    return null;
  }
}

/**
 * Knowledge-base aggregates for the dashboard charts (drug classes, interaction
 * severity, pregnancy risk). Server-rendered so the charts carry real numbers on
 * first paint; a failure here degrades to "no data", never to invented values.
 */
async function loadAggregates(): Promise<Aggregates | null> {
  try {
    const res = await fetch(`${API_URL}/api/v1/stats`, {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    if (!res.ok) return null;
    const body = (await res.json()) as Aggregates;
    return body.totals ? body : null;
  } catch {
    return null;
  }
}

export default async function HomePage() {
  const [initialStats, initialAggregates] = await Promise.all([loadStats(), loadAggregates()]);
  return <HomeClient initialStats={initialStats} initialAggregates={initialAggregates} />;
}
