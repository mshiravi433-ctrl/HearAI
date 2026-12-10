import Link from "next/link";

export function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <Link href="/" className="group flex items-center gap-2.5" aria-label="CardioAI home">
      <span className="relative grid h-9 w-9 place-items-center rounded-xl bg-mint-500/15 ring-1 ring-mint-400/30">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="text-mint-400">
          <path d="M3 12h4l2-5 4 10 2-5h6" />
        </svg>
      </span>
      {!compact && (
        <span className="leading-tight">
          <span className="block font-display text-[17px] font-semibold tracking-tight text-white">CardioAI</span>
          <span className="block text-[10px] font-medium uppercase tracking-[0.18em] text-slate-500">Cardiovascular Intelligence</span>
        </span>
      )}
    </Link>
  );
}
