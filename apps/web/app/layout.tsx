import type { Metadata, Viewport } from "next";
import "./globals.css";
import { LangProvider } from "@/components/LangProvider";
import { ThemeProvider, THEME_SCRIPT } from "@/components/ThemeProvider";
import { Shell } from "@/components/Shell";

export const metadata: Metadata = {
  title: {
    default: "CardioAI — Medical Decision Support",
    template: "%s · CardioAI",
  },
  description:
    "CardioAI answers clinical questions in one chat: intent routing, 50 specialties, 24 deterministic calculators, cited evidence and red-flag escalation, in English and Persian. Every answer is assembled from cited sources — no model writes one on this deployment.",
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
