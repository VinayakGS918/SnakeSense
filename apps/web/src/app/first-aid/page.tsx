"use client";

import { useState } from "react";
import { AlertTriangle, CheckCircle2, PhoneCall, Square, Volume2, XCircle } from "lucide-react";
import { useApp } from "@/components/AppContext";
import staticGuidance from "@/content/guidance.v1.json";
import { UI_TEXT } from "@/i18n/translations";

export default function FirstAidPage() {
  const { lang, highContrast } = useApp();
  const t = UI_TEXT[lang];
  const [speaking, setSpeaking] = useState(false);

  const pick = (obj: Record<string, string>) => obj[lang] || obj.en;

  const handleReadAloud = () => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();

    const parts = [
      pick(staticGuidance.medical_disclaimer),
      t.dosTitle,
      ...staticGuidance.dos.map((d) => `${pick(d.title)}. ${pick(d.detail)}`),
      t.dontsTitle,
      ...staticGuidance.donts.map((d) => `${pick(d.title)}. ${pick(d.detail)}`),
    ];
    const utterance = new SpeechSynthesisUtterance(parts.join(" "));
    utterance.lang =
      lang === "kn" ? "kn-IN" : lang === "hi" ? "hi-IN" : lang === "ta" ? "ta-IN" : "en-IN";
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);
    setSpeaking(true);
    window.speechSynthesis.speak(utterance);
  };

  const handleStop = () => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setSpeaking(false);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold">{t.firstAidTitle}</h1>
          <p className={`text-xs sm:text-sm mt-1 ${highContrast ? "text-yellow-200" : "text-slate-600"}`}>
            {t.firstAidSub} | Standard: {staticGuidance.source_standard}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {!speaking ? (
            <button
              type="button"
              onClick={handleReadAloud}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-700 text-white font-bold text-sm hover:bg-blue-800 focus:outline-none focus:ring-2 focus:ring-blue-600"
            >
              <Volume2 className="w-4 h-4" aria-hidden="true" />
              <span>{t.readAloud}</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={handleStop}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-slate-800 text-white font-bold text-sm"
            >
              <Square className="w-4 h-4" aria-hidden="true" />
              <span>{t.stopReading}</span>
            </button>
          )}
          <a
            href="tel:108"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-red-700 text-white font-bold text-sm hover:bg-red-800"
          >
            <PhoneCall className="w-4 h-4" aria-hidden="true" />
            <span>108</span>
          </a>
        </div>
      </div>

      <div
        role="note"
        className="p-4 rounded-xl bg-blue-50 border border-blue-300 text-blue-950 font-medium text-sm"
      >
        {pick(staticGuidance.medical_disclaimer)}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <section
          aria-labelledby="dos-heading"
          className="rounded-xl p-5 bg-emerald-50 border border-emerald-300 text-emerald-950 space-y-3"
        >
          <h2 id="dos-heading" className="text-lg font-extrabold flex items-center gap-2">
            <CheckCircle2 className="w-5 h-5 text-emerald-700" aria-hidden="true" />
            <span>{t.dosTitle}</span>
          </h2>
          <ol className="space-y-3">
            {staticGuidance.dos.map((item) => (
              <li key={item.id} className="p-3 rounded-lg bg-white border border-emerald-200">
                <div className="font-bold text-sm">{pick(item.title)}</div>
                <p className="text-xs text-slate-700 mt-1">{pick(item.detail)}</p>
              </li>
            ))}
          </ol>
        </section>

        <section
          aria-labelledby="donts-heading"
          className="rounded-xl p-5 bg-red-50 border border-red-300 text-red-950 space-y-3"
        >
          <h2 id="donts-heading" className="text-lg font-extrabold flex items-center gap-2">
            <XCircle className="w-5 h-5 text-red-700" aria-hidden="true" />
            <span>{t.dontsTitle}</span>
          </h2>
          <ol className="space-y-3">
            {staticGuidance.donts.map((item) => (
              <li key={item.id} className="p-3 rounded-lg bg-white border border-red-200">
                <div className="font-bold text-sm">{pick(item.title)}</div>
                <p className="text-xs text-slate-700 mt-1">{pick(item.detail)}</p>
              </li>
            ))}
          </ol>
        </section>
      </div>

      <section
        aria-labelledby="redflags-heading"
        className="rounded-xl p-5 bg-amber-50 border border-amber-300 text-amber-950 space-y-3"
      >
        <h2 id="redflags-heading" className="text-lg font-extrabold flex items-center gap-2">
          <AlertTriangle className="w-5 h-5 text-amber-700" aria-hidden="true" />
          <span>{t.redFlagsTitle}</span>
        </h2>
        <ul className="space-y-2 list-disc list-inside text-sm font-medium">
          {staticGuidance.red_flag_symptoms.map((rf) => (
            <li key={rf.id}>{pick(rf.label)}</li>
          ))}
        </ul>
      </section>
    </div>
  );
}
