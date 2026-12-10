"use client";

import dynamic from "next/dynamic";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Disclaimer } from "@/components/ui";
import { Spinner } from "@/components/ui";

const HeartModel = dynamic(() => import("@/components/HeartModel").then((m) => m.HeartModel), {
  ssr: false,
  loading: () => (
    <div className="card grid h-[480px] place-items-center">
      <Spinner label="Preparing 3D scene…" />
    </div>
  ),
});

export default function AnatomyPage() {
  const { lang } = useLang();
  const fa = lang === "fa";

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "اطلس سه‌بعدی" : "3D atlas"}
        title={fa ? "قلب تعاملی" : "Interactive Heart"}
        description={
          fa
            ? "چرخش، انتخاب ساختار، پنهان‌سازی و نمای مقطعی. ساختارهای کلیدی از جمله سیستم هدایت و شریان LAD."
            : "Rotate, select structures, hide layers and switch to a section view — including the conduction system and the LAD."
        }
      />
      <HeartModel lang={lang} />
      <Disclaimer />
    </div>
  );
}
