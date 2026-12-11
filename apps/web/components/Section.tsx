import type { ReactNode } from "react";

/**
 * The card-with-heading used throughout the disease detail view.
 *
 * Shared rather than duplicated: the dermatology deep-dive and the base disease
 * page both render sections side by side, and two copies would drift apart the
 * first time the padding or heading scale changes.
 */
export function Section({
  title,
  hint,
  children,
}: {
  title: string;
  /** Optional small note rendered opposite the heading. */
  hint?: string;
  children: ReactNode;
}) {
  return (
    <section className="glass p-5">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-display text-base font-semibold text-white">{title}</h2>
        {hint && <span className="text-[10.5px] text-slate-500">{hint}</span>}
      </div>
      {children}
    </section>
  );
}
