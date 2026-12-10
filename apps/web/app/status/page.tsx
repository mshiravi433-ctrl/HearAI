import { headers } from "next/headers";

export const dynamic = "force-dynamic";

/**
 * Deployment status page.
 *
 * Rendered on the server so it shows exactly what the Next.js runtime can reach.
 * If the client-side panels say "API offline" while this page reports ok, the
 * problem is the browser path; if this page also fails, it is the proxy target.
 */

async function probe(url: string) {
  const started = Date.now();
  try {
    const res = await fetch(url, { cache: "no-store", signal: AbortSignal.timeout(20000) });
    const text = await res.text();
    return {
      ok: res.ok,
      status: res.status,
      ms: Date.now() - started,
      body: text.slice(0, 400),
      contentType: res.headers.get("content-type") ?? "?",
    };
  } catch (err) {
    return {
      ok: false,
      status: 0,
      ms: Date.now() - started,
      body: err instanceof Error ? `${err.name}: ${err.message}` : String(err),
      contentType: "?",
    };
  }
}

export default async function StatusPage() {
  const apiUrl = (process.env.CARDIOAI_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
  const direct = await probe(`${apiUrl}/api/v1/health`);
  const h = await headers();
  const host = h.get("host") ?? "?";
  const self = await probe(`https://${host}/api/v1/health`);

  const row = (label: string, r: Awaited<ReturnType<typeof probe>>) => (
    <tr>
      <td>{label}</td>
      <td className={r.ok ? "ok" : "bad"}>{r.ok ? "ok" : "failed"}</td>
      <td>{r.status || "-"}</td>
      <td>{r.ms} ms</td>
      <td>
        <code>{r.contentType}</code>
      </td>
    </tr>
  );

  return (
    <main className="mx-auto max-w-3xl px-5 py-10">
      <h1 className="text-2xl font-bold">Deployment status</h1>
      <p className="mt-2 text-sm text-slate-500">
        Server-rendered probe. Shows what this Next.js deployment can reach.
      </p>
      <table className="mt-6 w-full text-sm">
        <thead>
          <tr className="text-left text-slate-500">
            <th>Probe</th>
            <th>Result</th>
            <th>HTTP</th>
            <th>Time</th>
            <th>Type</th>
          </tr>
        </thead>
        <tbody>
          {row("API directly (CARDIOAI_API_URL)", direct)}
          {row("Through this site's proxy", self)}
        </tbody>
      </table>
      <p className="mt-4 text-sm text-slate-500">
        Proxy target: <code>{apiUrl}</code>
      </p>
      <h2 className="mt-8 font-semibold">API response body</h2>
      <pre className="mt-2 overflow-x-auto rounded-lg bg-slate-100 p-4 text-xs dark:bg-slate-900">
        {direct.body}
      </pre>
      <h2 className="mt-6 font-semibold">Proxy response body</h2>
      <pre className="mt-2 overflow-x-auto rounded-lg bg-slate-100 p-4 text-xs dark:bg-slate-900">
        {self.body}
      </pre>
    </main>
  );
}
