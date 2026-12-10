import type { Metadata, Viewport } from "next";
import "./globals.css";
import { LangProvider } from "@/components/LangProvider";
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
  themeColor: "#070d16",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fa" dir="rtl">
      <body>
        <LangProvider>
          <Shell>{children}</Shell>
        </LangProvider>
      </body>
    </html>
  );
}
