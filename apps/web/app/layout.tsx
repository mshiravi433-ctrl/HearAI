import type { Metadata, Viewport } from "next";
import "./globals.css";
import { LangProvider } from "@/components/LangProvider";
import { ThemeProvider, THEME_SCRIPT } from "@/components/ThemeProvider";
import { Shell } from "@/components/Shell";

export const metadata: Metadata = {
  title: {
    default: "CardioAI — Cardiovascular Intelligence Platform",
    template: "%s · CardioAI",
  },
  description:
    "CardioAI combines a cardiology knowledge base, deterministic clinical calculators, drug-interaction checking, ECG rule analysis and a multi-agent orchestrator in one bilingual (English/Persian) platform.",
  applicationName: "CardioAI",
  robots: { index: false, follow: false }, // demo build
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#060b14" },
    { media: "(prefers-color-scheme: light)", color: "#f6f8fc" },
  ],
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fa" dir="rtl" data-theme="dark" suppressHydrationWarning>
      <head>
        {/* Applies the stored theme before first paint — no flash of wrong theme. */}
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body>
        <ThemeProvider>
          <LangProvider>
            <Shell>{children}</Shell>
          </LangProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
