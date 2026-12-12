/**
 * Provider registry client.
 *
 * Same contract as the other clients: relative URLs, proxied by the Next.js
 * rewrite. Nothing here is cached, because the whole point of the page is the
 * *current* state of each source — a cached "CONNECTED" is the lie this registry
 * exists to prevent.
 */

import type { ProviderCoverage, ProviderRegistry } from "./types";

const BASE = "/api/v1/providers";

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`providers ${path}: ${res.status} ${body.slice(0, 200)}`);
  }
  return (await res.json()) as T;
}

export const providersApi = {
  list: (params?: { layer?: string; status?: string; section?: string; specialty?: string }) => {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(params ?? {})) {
      if (v) q.set(k, v);
    }
    const qs = q.toString();
    return get<ProviderRegistry>(`${qs ? `?${qs}` : ""}`);
  },
  summary: () =>
    get<Omit<ProviderRegistry, "count" | "providers" | "note_en" | "note_fa">>("/summary"),
  coverage: () => get<ProviderCoverage>("/coverage"),
};
