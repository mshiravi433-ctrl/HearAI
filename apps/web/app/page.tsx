import { HomeClient, type Stats } from "./home-client";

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

export default async function HomePage() {
  return <HomeClient initialStats={await loadStats()} />;
}
