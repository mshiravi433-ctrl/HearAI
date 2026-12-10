/** @type {import('next').NextConfig} */
const API_URL = process.env.CARDIOAI_API_URL ?? "http://127.0.0.1:8000";

const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // Keep production builds out of `.next` so `npm run build` cannot corrupt a
  // running dev server (NEXT_DIST_DIR lets CI override this).
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  // Browser-facing code must not call localhost directly (the browser is not
  // the sandbox). All API traffic is proxied through Next.js rewrites so the
  // client only ever uses relative /api/v1/... URLs.
  async rewrites() {
    return [
      { source: "/api/v1/:path*", destination: `${API_URL}/api/v1/:path*` },
      // Swagger UI + OpenAPI schema, also proxied so the browser never needs
      // to know the backend host.
      { source: "/api/docs", destination: `${API_URL}/api/docs` },
      { source: "/api/redoc", destination: `${API_URL}/api/redoc` },
      { source: "/api/openapi.json", destination: `${API_URL}/api/openapi.json` },
    ];
  },
};

export default nextConfig;
