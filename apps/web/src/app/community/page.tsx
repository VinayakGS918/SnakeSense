"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  Bell,
  BookOpenCheck,
  CheckCircle2,
  ClipboardCheck,
  HeartPulse,
  PhoneCall,
  Share2,
  ShieldAlert,
  Square,
  Volume2,
  XCircle,
} from "lucide-react";
import { useApp } from "@/components/AppContext";
import preventionData from "@/content/prevention_recovery.v1.json";
import { fetchVerifiedRescuers, subscribeSeasonalAlerts, unsubscribeSeasonalAlerts } from "@/lib/api";
import type { Language, RescuerDirectoryResponse } from "@/lib/types";

export default function CommunityPreventionPage() {
  const { lang, highContrast } = useApp();
  const [districtFilter, setDistrictFilter] = useState("");
  const [rescuerData, setRescuerData] = useState<RescuerDirectoryResponse | null>(null);
  const [speaking, setSpeaking] = useState(false);
  const [shareFeedback, setShareFeedback] = useState("");

  // Myth quiz answers map
  const [quizAnswers, setQuizAnswers] = useState<Record<string, number>>({});

  // Seasonal alerts opt-in / opt-out form
  const [alertPhone, setAlertPhone] = useState("");
  const [alertDistrict, setAlertDistrict] = useState("Ramanagara");
  const [alertConsent, setAlertConsent] = useState(false);
  const [alertStatus, setAlertStatus] = useState("");

  const pick = (obj: Record<string, string>, code: Language) => obj[code] || obj.en;

  const loadRescuers = async (district?: string) => {
    try {
      const data = await fetchVerifiedRescuers(district);
      setRescuerData(data);
    } catch {
      // Keep UI safe even offline
    }
  };

  useEffect(() => {
    loadRescuers();
  }, []);

  const handlePlayHealerAudio = () => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(pick(preventionData.healer_redirection.audio_script, lang));
    u.lang = lang === "kn" ? "kn-IN" : lang === "hi" ? "hi-IN" : lang === "ta" ? "ta-IN" : "en-IN";
    u.onend = () => setSpeaking(false);
    u.onerror = () => setSpeaking(false);
    setSpeaking(true);
    window.speechSynthesis.speak(u);
  };

  const handleStopAudio = () => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setSpeaking(false);
  };

  const shareText = `${pick(preventionData.healer_redirection.share_template, lang)}${
    typeof window !== "undefined" ? `${window.location.origin}/` : "https://snakesense.local/"
  }`;
  const whatsappHref = `https://wa.me/?text=${encodeURIComponent(shareText)}`;

  const handleCopyShare = async () => {
    try {
      await navigator.clipboard.writeText(shareText);
      setShareFeedback("Hospital-first link copied to clipboard.");
    } catch {
      setShareFeedback("Share link ready above.");
    }
  };

  const handleSubscribe = async (e: React.FormEvent) => {
    e.preventDefault();
    setAlertStatus("");
    try {
      await subscribeSeasonalAlerts({
        phone: alertPhone,
        district: alertDistrict,
        preferred_language: lang,
        consent_given: alertConsent,
      });
      setAlertStatus(`Subscribed ${alertPhone} to monsoon alerts for ${alertDistrict}.`);
    } catch (err) {
      setAlertStatus(err instanceof Error ? err.message : "Could not subscribe.");
    }
  };

  const handleUnsubscribe = async () => {
    if (!alertPhone.trim()) return;
    await unsubscribeSeasonalAlerts(alertPhone);
    setAlertStatus(`Opted out ${alertPhone} from seasonal alerts (DPDP preference saved).`);
  };

  const cardCls = highContrast
    ? "rounded-xl p-5 border border-yellow-400 bg-zinc-900 space-y-3"
    : "rounded-xl p-5 border border-slate-200 bg-white shadow-sm space-y-3 text-slate-900";

  return (
    <div className="space-y-8">
      {/* 1. Traditional Healer Redirection ("Send to Hospital Now") */}
      <section className="rounded-2xl p-6 bg-red-700 text-white border-2 border-red-900 space-y-3 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-6 h-6 shrink-0" aria-hidden="true" />
            <h1 className="text-xl sm:text-2xl font-extrabold">
              {pick(preventionData.healer_redirection.title, lang)}
            </h1>
          </div>
          <Link
            href="/"
            className="min-h-[48px] inline-flex items-center gap-2 px-4 rounded-lg bg-white text-red-800 font-extrabold text-sm hover:bg-red-50"
          >
            <PhoneCall className="w-4 h-4" aria-hidden="true" />
            <span>Open Emergency Hospital Finder</span>
          </Link>
        </div>

        <p className="text-sm leading-relaxed text-red-50">
          {pick(preventionData.healer_redirection.audio_script, lang)}
        </p>

        <div className="flex flex-wrap gap-2 pt-1">
          {!speaking ? (
            <button
              type="button"
              onClick={handlePlayHealerAudio}
              className="min-h-[48px] inline-flex items-center gap-2 px-4 rounded-lg bg-slate-900 text-white font-bold text-sm hover:bg-slate-800"
            >
              <Volume2 className="w-4 h-4" aria-hidden="true" />
              <span>Play Urgent Audio Message ({lang.toUpperCase()})</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={handleStopAudio}
              className="min-h-[48px] inline-flex items-center gap-2 px-4 rounded-lg bg-amber-300 text-slate-950 font-bold text-sm"
            >
              <Square className="w-4 h-4" aria-hidden="true" />
              <span>Stop Audio</span>
            </button>
          )}

          <a
            href={whatsappHref}
            target="_blank"
            rel="noopener noreferrer"
            className="min-h-[48px] inline-flex items-center gap-2 px-4 rounded-lg bg-emerald-600 text-white font-bold text-sm hover:bg-emerald-700"
          >
            <Share2 className="w-4 h-4" aria-hidden="true" />
            <span>Share on WhatsApp</span>
          </a>

          <button
            type="button"
            onClick={handleCopyShare}
            className="min-h-[48px] inline-flex items-center gap-2 px-4 rounded-lg bg-white/15 text-white font-bold text-sm hover:bg-white/25"
          >
            <span>Copy Direct Link</span>
          </button>
        </div>
        {shareFeedback && <p className="text-xs font-bold text-amber-200">{shareFeedback}</p>}
      </section>

      {/* 2. Verified Wildlife Rescuer Directory ("Snake Still Inside Home/School?") */}
      <section className={cardCls} aria-labelledby="rescuer-heading">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 id="rescuer-heading" className="text-xl font-extrabold">
              Snake Still Inside Home, Farm, or School? — Verified Wildlife Rescuers
            </h2>
            <p className="text-xs text-slate-600 mt-0.5">
              Only admin-verified wildlife responders appear here. Never attempt untrained capture.
            </p>
          </div>
          <div className="flex gap-2">
            <input
              type="text"
              value={districtFilter}
              onChange={(e) => setDistrictFilter(e.target.value)}
              placeholder="Filter district (e.g. Mandya)"
              className="min-h-[44px] rounded-lg border border-slate-300 px-3 text-xs bg-white text-slate-900"
            />
            <button
              type="button"
              onClick={() => loadRescuers(districtFilter)}
              className="min-h-[44px] px-4 rounded-lg bg-slate-900 text-white font-bold text-xs"
            >
              Search
            </button>
          </div>
        </div>

        <div className="p-3 rounded-lg bg-amber-100 border border-amber-300 text-amber-950 text-xs font-bold">
          {rescuerData?.hospital_first_notice ||
            "MEDICAL EMERGENCY FIRST: Bite victims must go to a hospital immediately and call 108 — never wait for a snake rescuer."}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {(rescuerData?.rescuers || []).map((r) => (
            <div key={r.id} className="p-3.5 rounded-xl border border-slate-200 bg-slate-50 text-slate-900 flex flex-wrap items-center justify-between gap-2">
              <div className="space-y-0.5 text-xs">
                <div className="font-extrabold text-sm flex items-center gap-1.5">
                  <span>{r.full_name}</span>
                  <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-900 text-[10px] font-bold">
                    VERIFIED
                  </span>
                </div>
                <div className="text-slate-700 font-medium">
                  {r.organization} ({r.district}, {r.state})
                </div>
                {r.authorization_id && (
                  <div className="font-mono text-[11px] text-slate-500">Auth ID: {r.authorization_id}</div>
                )}
              </div>
              <a
                href={`tel:${r.phone}`}
                className="min-h-[48px] inline-flex items-center gap-1.5 px-4 rounded-lg bg-blue-700 text-white font-bold text-xs hover:bg-blue-800"
              >
                <PhoneCall className="w-4 h-4" aria-hidden="true" />
                <span>Call {r.phone}</span>
              </a>
            </div>
          ))}
          {rescuerData && rescuerData.rescuers.length === 0 && (
            <p className="text-xs text-slate-500">No verified rescuers matched this district filter.</p>
          )}
        </div>
      </section>

      {/* 3. Localized Prevention Micro-Guides + Myth Quiz */}
      <section className={cardCls} aria-labelledby="prevention-heading">
        <div className="flex items-center gap-2">
          <BookOpenCheck className="w-5 h-5 text-emerald-700" aria-hidden="true" />
          <h2 id="prevention-heading" className="text-xl font-extrabold">
            Localized Farm, Household &amp; School Bite Prevention
          </h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {preventionData.prevention_modules.map((mod) => (
            <div key={mod.id} className="p-4 rounded-xl border border-slate-200 bg-slate-50 text-slate-900 space-y-2">
              <div className="text-[11px] uppercase font-extrabold text-emerald-800">{mod.audience}</div>
              <h3 className="font-bold text-sm">{pick(mod.title, lang)}</h3>
              <ul className="list-disc list-inside text-xs space-y-1.5 text-slate-700">
                {mod.items.map((item, idx) => (
                  <li key={idx}>{pick(item, lang)}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        <div className="pt-2 space-y-3">
          <h3 className="font-extrabold text-base">Quick School &amp; Community Safety Quiz</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {preventionData.myth_quiz.map((q) => {
              const chosen = quizAnswers[q.id];
              const isCorrect = chosen === q.correct_index;
              return (
                <div key={q.id} className="p-4 rounded-xl border border-slate-200 bg-white text-slate-900 space-y-2.5">
                  <div className="font-bold text-xs">{pick(q.question, lang)}</div>
                  <div className="space-y-1.5">
                    {q.options.map((opt, idx) => (
                      <button
                        key={idx}
                        type="button"
                        onClick={() => setQuizAnswers((prev) => ({ ...prev, [q.id]: idx }))}
                        className={`w-full min-h-[48px] px-3 py-2 rounded-lg border text-left text-xs font-semibold ${
                          chosen === idx
                            ? idx === q.correct_index
                              ? "bg-emerald-100 border-emerald-500 text-emerald-950"
                              : "bg-red-100 border-red-400 text-red-950"
                            : "bg-slate-50 border-slate-200 hover:bg-slate-100"
                        }`}
                      >
                        {pick(opt, lang)}
                      </button>
                    ))}
                  </div>
                  {chosen !== undefined && (
                    <div className={`text-[11px] p-2 rounded flex items-start gap-1.5 ${isCorrect ? "bg-emerald-50 text-emerald-900" : "bg-amber-50 text-amber-950"}`}>
                      {isCorrect ? (
                        <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
                      ) : (
                        <XCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
                      )}
                      <span>{pick(q.explanation, lang)}</span>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* 4. Post-Discharge Recovery & Rehab Checklist */}
      <section className={cardCls} aria-labelledby="recovery-heading">
        <div className="flex items-center gap-2">
          <HeartPulse className="w-5 h-5 text-rose-700" aria-hidden="true" />
          <h2 id="recovery-heading" className="text-xl font-extrabold">
            {pick(preventionData.recovery_checklist.title, lang)}
          </h2>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {preventionData.recovery_checklist.sections.map((sec) => (
            <div key={sec.id} className="p-4 rounded-xl border border-rose-200 bg-rose-50/50 text-slate-900 space-y-1.5">
              <div className="flex items-center gap-1.5 font-bold text-sm">
                <ClipboardCheck className="w-4 h-4 text-rose-700 shrink-0" aria-hidden="true" />
                <span>{pick(sec.title, lang)}</span>
              </div>
              <p className="text-xs text-slate-700 leading-relaxed">{pick(sec.detail, lang)}</p>
            </div>
          ))}
        </div>
      </section>

      {/* 5. Seasonal High-Risk SMS Alert Opt-In / Opt-Out (DPDP Compliant) */}
      <section className={cardCls} aria-labelledby="seasonal-alerts-heading">
        <div className="flex items-center gap-2">
          <Bell className="w-5 h-5 text-blue-700" aria-hidden="true" />
          <h2 id="seasonal-alerts-heading" className="text-xl font-extrabold">
            Pre-Monsoon &amp; Seasonal High-Risk Village Alerts (SMS Opt-In / Opt-Out)
          </h2>
        </div>
        <form onSubmit={handleSubscribe} className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
          <div>
            <label className="block text-xs font-bold mb-1">Phone Number</label>
            <input
              type="tel"
              required
              value={alertPhone}
              onChange={(e) => setAlertPhone(e.target.value)}
              placeholder="+91..."
              className="w-full min-h-[48px] rounded-lg border border-slate-300 px-3 text-sm bg-white text-slate-900"
            />
          </div>
          <div>
            <label className="block text-xs font-bold mb-1">District</label>
            <select
              value={alertDistrict}
              onChange={(e) => setAlertDistrict(e.target.value)}
              className="w-full min-h-[48px] rounded-lg border border-slate-300 px-3 text-sm bg-white text-slate-900"
            >
              <option value="Bengaluru Urban">Bengaluru Urban</option>
              <option value="Ramanagara">Ramanagara</option>
              <option value="Mandya">Mandya</option>
              <option value="Mysuru">Mysuru</option>
              <option value="Tumakuru">Tumakuru</option>
            </select>
          </div>
          <label className="flex items-center gap-2 text-xs font-medium min-h-[48px] cursor-pointer">
            <input
              type="checkbox"
              checked={alertConsent}
              onChange={(e) => setAlertConsent(e.target.checked)}
              className="w-4 h-4 accent-blue-700"
            />
            <span>Opt-in to seasonal SMS alerts (DPDP)</span>
          </label>
          <div className="flex gap-2">
            <button
              type="submit"
              className="flex-1 min-h-[48px] px-4 rounded-lg bg-blue-700 text-white font-bold text-xs hover:bg-blue-800"
            >
              Subscribe
            </button>
            <button
              type="button"
              onClick={handleUnsubscribe}
              className="min-h-[48px] px-3 rounded-lg border border-slate-300 text-xs font-bold hover:bg-slate-100"
            >
              Opt Out
            </button>
          </div>
        </form>
        {alertStatus && (
          <p role="status" className="text-xs font-bold text-blue-800">
            {alertStatus}
          </p>
        )}
      </section>
    </div>
  );
}
