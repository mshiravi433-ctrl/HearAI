import type { Config } from "tailwindcss";

/**
 * CardioAI design tokens.
 *
 * Theming strategy: semantic CSS variables (`--fg`, `--surface`, …) hold the
 * palette; the Tailwind colours below resolve *through* those variables. That
 * means every existing `text-slate-300` / `bg-white/[0.02]` utility in the app
 * automatically follows the active theme — no page had to be rewritten to
 * support light mode, and none can drift.
 *
 * Accents (mint / sky / coral / violet) stay fixed across themes because they
 * carry clinical meaning (mint = normal, coral = critical). Their *usage* is
 * constrained by the safety rules in globals.css.
 */
const config: Config = {
  darkMode: ["class", '[data-theme="dark"]'],
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "../../packages/shared/src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Base surfaces
        ink: {
          950: "var(--ink-950)",
          900: "var(--ink-900)",
          800: "var(--ink-800)",
          700: "var(--ink-700)",
          600: "var(--ink-600)",
        },

        // ---- semantic foreground ramp -------------------------------------
        // slate-200..600 are the workhorses of the existing markup; remapping
        // them to variables is what makes light mode possible without a rewrite.
        white: "var(--fg-strong)",
        slate: {
          100: "var(--fg-strong)",
          200: "var(--fg-strong)",
          300: "var(--fg)",
          400: "var(--fg-muted)",
          500: "var(--fg-subtle)",
          600: "var(--fg-faint)",
          700: "var(--fg-faint)",
          800: "var(--fg-faint)",
        },

        // Glass borders / fills used as `border-white/[0.06]` etc.
        glass: {
          border: "var(--glass-border)",
          "border-strong": "var(--glass-border-strong)",
          fill: "var(--glass-fill)",
          "fill-strong": "var(--glass-fill-strong)",
        },

        // ---- accents (stable across themes) ------------------------------
        mint: { 300: "#0f9d76", 400: "#12b886", 500: "#0ca678", 600: "#099268" },
        // dark theme uses brighter bioluminescent accents; overridden per theme
        brand: {
          cyan: "var(--accent-cyan)",
          blue: "var(--accent-blue)",
          violet: "var(--accent-violet)",
          teal: "var(--accent-teal)",
        },
        coral: { 300: "#ff8a7a", 400: "#f2594b", 500: "#d93b2b", 600: "#b32b1e" },
        amberish: { 300: "#ffd08a", 400: "#c77f14", 500: "#a86a0f" },
        sky: { 300: "#38bdf8", 400: "#0ea5e9", 500: "#0284c7" },
        violet: { 300: "#a78bfa", 400: "#8b5cf6", 500: "#7c3aed" },
        teal: { 300: "#5eead4", 400: "#2dd4bf", 500: "#14b8a6" },
      },
      fontFamily: {
        sans: ["var(--font-ui)", "system-ui", "sans-serif"],
        display: ["var(--font-display)", "var(--font-ui)", "system-ui", "sans-serif"],
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      borderRadius: {
        xl: "0.875rem",
        "2xl": "1.125rem",
        "3xl": "1.5rem",
        "4xl": "2rem",
      },
      boxShadow: {
        card: "var(--shadow-card)",
        glass: "var(--shadow-glass)",
        float: "var(--shadow-float)",
        glow: "0 0 0 1px var(--accent-glow-ring), 0 8px 32px -8px var(--accent-glow)",
      },
      backdropBlur: { xs: "2px", glass: "18px" },
      keyframes: {
        "fade-up": {
          "0%": { opacity: "0", transform: "translateY(8px)" },
          "100%": { opacity: "1", transform: "none" },
        },
        "fade-in": { "0%": { opacity: "0" }, "100%": { opacity: "1" } },
        "scale-in": {
          "0%": { opacity: "0", transform: "scale(.97)" },
          "100%": { opacity: "1", transform: "none" },
        },
        shimmer: { "0%": { transform: "translateX(-100%)" }, "100%": { transform: "translateX(100%)" } },
        // Slow, deliberate glow — never fast enough to distract at a glance.
        breathe: {
          "0%,100%": { opacity: "0.55", transform: "scale(1)" },
          "50%": { opacity: "1", transform: "scale(1.04)" },
        },
        "pulse-ring": {
          "0%": { transform: "scale(.85)", opacity: "0.7" },
          "100%": { transform: "scale(1.9)", opacity: "0" },
        },
        "slide-in-start": {
          "0%": { opacity: "0", transform: "translateX(-12px)" },
          "100%": { opacity: "1", transform: "none" },
        },
        "sheen": {
          "0%": { backgroundPosition: "200% 0" },
          "100%": { backgroundPosition: "-200% 0" },
        },
      },
      animation: {
        "fade-up": "fade-up .4s cubic-bezier(.22,.61,.36,1) both",
        "fade-in": "fade-in .3s ease-out both",
        "scale-in": "scale-in .25s cubic-bezier(.22,.61,.36,1) both",
        shimmer: "shimmer 1.6s infinite",
        breathe: "breathe 4s ease-in-out infinite",
        "pulse-ring": "pulse-ring 2.4s ease-out infinite",
        "slide-in-start": "slide-in-start .35s cubic-bezier(.22,.61,.36,1) both",
        sheen: "sheen 3s linear infinite",
      },
      transitionTimingFunction: {
        smooth: "cubic-bezier(.22,.61,.36,1)",
      },
    },
  },
  plugins: [],
};
export default config;
