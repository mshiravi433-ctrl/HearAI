"use client";

import { Suspense, useEffect, useState } from "react";
import dynamic from "next/dynamic";
import { useSearchParams } from "next/navigation";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Disclaimer } from "@/components/ui";
import { Spinner } from "@/components/ui";
import { atlasFor } from "@/lib/atlas";

const HeartModel = dynamic(() => import("@/components/HeartModel").then((m) => m.HeartModel), {
  ssr: false,
  loading: () => (
    <div className="card grid h-[480px] place-items-center">
      <Spinner label="Preparing 3D scene…" />
    </div>
  ),
});

export default function AnatomyPage() {
  // useSearchParams must sit under a Suspense boundary or the static export
  // fails at build time.
  return (
    <Suspense fallback={<div className="card grid h-[480px] place-items-center"><Spinner /></div>}>
      <AnatomyView />
    </Suspense>
  );
}

function AnatomyView() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const params = useSearchParams();

  // Deep link from a disease page: /anatomy?disease=af — the binding comes from
  // lib/atlas.ts, so the 3D view shows the anatomy that disease actually damages.
  const diseaseSlug = params.get("disease");
  const binding = diseaseSlug ? atlasFor(diseaseSlug) : undefined;
  const [label, setLabel] = useState<string | null>(null);

  useEffect(() => {
    if (!diseaseSlug) {
      setLabel(null);
      return;
    }
    // Prefer the disease's own name from the API; fall back to the slug.
    let cancelled = false;
    import("@/lib/api")
      .then(({ api }) => api.disease(diseaseSlug, lang))
      .then((d) => !cancelled && setLabel(d.name))
      .catch(() => !cancelled && setLabel(diseaseSlug.replaceAll("-", " ")));
    return () => {
      cancelled = true;
    };
  }, [diseaseSlug, lang]);

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "اطلس سه‌بعدی" : "3D atlas"}
        title={fa ? "قلب تعاملی" : "Interactive Heart"}
        description={
          binding
            ? lang === "fa"
              ? binding.rationale_fa
              : binding.rationale_en
            : fa
              ? "چرخش، انتخاب ساختار، پنهان‌سازی و نمای مقطعی. ساختارهای کلیدی از جمله سیستم هدایت و شریان LAD."
              : "Rotate, select structures, hide layers and switch to a section view — including the conduction system and the LAD."
        }
      />
      <HeartModel
        key={diseaseSlug ?? "default"}
        lang={lang}
        initialScenario={binding?.scenario ?? null}
        initialFocus={binding?.focus ?? null}
        initialLabel={label}
      />
      <Disclaimer />
    </div>
  );
}
