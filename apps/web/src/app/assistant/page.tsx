"use client";

import Link from "next/link";
import { useState } from "react";
import { Hospital, Mic, PhoneCall, Search, ShieldCheck, Volume2 } from "lucide-react";
import { useApp } from "@/components/AppContext";
import staticFaq from "@/content/guidance_assistant_faq.v1.json";
import type { Language } from "@/lib/types";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

interface AssistantResult {
  matched: boolean;
  is_uncertain: boolean;
  answer: string;
  matched_question: string | null;
  source_standard: string;
  retrieval_only: boolean;
  offline_fallback?: boolean;
}

function localOfflineRetrieve(query: string, lang: Language): AssistantResult {
  const q = query.trim().toLowerCase();
  if (/(dose|dosage|vial|ml|mg|prescribe|inject|ಡೋಸ್|ಪ್ರಮಾಣ|खुराक|शीशी|மருந்தளவு|குப்பி|ஊசி)/i.test(q)) {
    const refusalMap = staticFaq.dosage_refusal_message as Record<string, string>;
    return {
      matched: false,
      is_uncertain: true,
      matched_question: null,
      answer: refusalMap[lang] || refusalMap.en,
      source_standard: staticFaq.source_standard,
      retrieval_only: true,
      offline_fallback: true,
    };
  }
  let bestEntry: (typeof staticFaq.entries)[number] | null = null;
  let bestHits = 0;
  for (const entry of staticFaq.entries) {
    const hits = entry.keywords.filter((kw) => {
      const k = kw.toLowerCase();
      if (/^[\x00-\x7F]+$/.test(k)) {
        const escaped = k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
        return new RegExp(`\\b${escaped}\\b`, "i").test(q);
      }
      return q.includes(k);
    }).length;
    if (hits > bestHits) {
      bestHits = hits;
      bestEntry = entry;
    }
  }
  if (!bestEntry || bestHits === 0) {
    const fallbackMap = staticFaq.fallback_emergency_message as Record<string, string>;
    return {
      matched: false,
      is_uncertain: true,
      matched_question: null,
      answer: fallbackMap[lang] || fallbackMap.en,
      source_standard: staticFaq.source_standard,
      retrieval_only: true,
      offline_fallback: true,
    };
  }
  const questionMap = bestEntry.question as Record<string, string>;
  const answerMap = bestEntry.answer as Record<string, string>;
  return {
    matched: true,
    is_uncertain: false,
    matched_question: questionMap[lang] || questionMap.en,
    answer: answerMap[lang] || answerMap.en,
    source_standard: staticFaq.source_standard,
    retrieval_only: true,
    offline_fallback: true,
  };
}

export default function GuidanceAssistantPage() {
  const { lang, highContrast } = useApp();
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [listening, setListening] = useState(false);
  const [result, setResult] = useState<AssistantResult | null>(null);

  const runQuery = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed) return;
    setLoading(true);
    try {
      const resp = await fetch(`${API_BASE}/assistant/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: trimmed, lang }),
      });
      if (!resp.ok) throw new Error("API unavailable");
      const data = (await resp.json()) as AssistantResult;
      setResult(data);
    } catch {
      // Offline / weak-network retrieval over bundled approved static JSON
      setResult(localOfflineRetrieve(trimmed, lang));
    } finally {
      setLoading(false);
    }
  };

  const handleVoiceInput = () => {
    if (typeof window === "undefined") return;
    const SpeechRec =
      (window as unknown as { SpeechRecognition?: new () => unknown; webkitSpeechRecognition?: new () => unknown })
        .SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => unknown }).webkitSpeechRecognition;
    if (!SpeechRec) return;

    const rec = new SpeechRec() as {
      lang: string;
      interimResults: boolean;
      onresult: (ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
      onerror: () => void;
      onend: () => void;
      start: () => void;
    };
    rec.lang = lang === "kn" ? "kn-IN" : lang === "hi" ? "hi-IN" : lang === "ta" ? "ta-IN" : "en-IN";
    rec.interimResults = false;
    rec.onresult = (ev) => {
      const transcript = ev.results?.[0]?.[0]?.transcript || "";
      setQuery(transcript);
      runQuery(transcript);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    setListening(true);
    rec.start();
  };

  const speakAnswer = (text: string) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = lang === "kn" ? "kn-IN" : lang === "hi" ? "hi-IN" : lang === "ta" ? "ta-IN" : "en-IN";
    window.speechSynthesis.speak(u);
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      {/* Persistent Call Hospital / Helpline Strip */}
      <div className="p-4 rounded-xl bg-red-700 text-white flex flex-wrap items-center justify-between gap-3">
        <div className="text-sm font-extrabold">
          Need urgent help? Never wait for Q&amp;A. Contact a hospital or emergency helpline now.
        </div>
        <div className="flex flex-wrap gap-2">
          <a
            href="tel:108"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-md bg-white text-red-800 font-bold text-xs hover:bg-red-50"
          >
            <PhoneCall className="w-4 h-4" aria-hidden="true" />
            <span>Call 108 Helpline</span>
          </a>
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-md bg-slate-900 text-white font-bold text-xs hover:bg-slate-800"
          >
            <Hospital className="w-4 h-4" aria-hidden="true" />
            <span>Find Nearest Hospital</span>
          </Link>
        </div>
      </div>

      <div>
        <h1 className="text-2xl font-extrabold">Approved Guidance Assistant (Retrieval Only)</h1>
        <p className={`text-xs mt-1 ${highContrast ? "text-yellow-200" : "text-slate-600"}`}>
          Retrieves only clinician-reviewed WHO/MoHFW passages in English, Kannada, Hindi, and Tamil (works offline). Never generates free-form medical advice.
        </p>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          runQuery(query);
        }}
        className="bg-white rounded-xl border border-slate-200 p-4 space-y-3 text-slate-900"
      >
        <label htmlFor="assistant-query" className="block text-xs font-bold">
          Ask a first-aid question
        </label>
        <div className="flex flex-wrap gap-2">
          <input
            id="assistant-query"
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g., Should I tie a rope? / ಹಗ್ಗ ಕಟ್ಟಬಹುದೇ? / क्या रस्सी बांधनी चाहिए?"
            className="flex-1 min-w-[220px] rounded-md border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="button"
            onClick={handleVoiceInput}
            title="Voice input"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-md border border-slate-300 text-xs font-bold hover:bg-slate-100"
          >
            <Mic className="w-4 h-4" aria-hidden="true" />
            <span>{listening ? "Listening..." : "Voice"}</span>
          </button>
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-blue-700 text-white text-xs font-bold hover:bg-blue-800"
          >
            <Search className="w-4 h-4" aria-hidden="true" />
            <span>{loading ? "Searching..." : "Retrieve Approved Answer"}</span>
          </button>
        </div>

        <div className="flex flex-wrap gap-1.5 pt-1">
          {staticFaq.entries.map((entry) => {
            const qText = entry.question[lang] || entry.question.en;
            return (
              <button
                key={entry.id}
                type="button"
                onClick={() => {
                  setQuery(qText);
                  runQuery(qText);
                }}
                className="px-2.5 py-1 rounded-full bg-slate-100 hover:bg-slate-200 text-xs text-slate-800 font-medium text-left"
              >
                {qText}
              </button>
            );
          })}
        </div>
      </form>

      {result && (
        <section
          aria-live="polite"
          className={`rounded-xl p-5 border space-y-3 text-slate-900 ${
            result.is_uncertain ? "bg-amber-50 border-amber-300" : "bg-emerald-50 border-emerald-300"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-extrabold uppercase">
              <ShieldCheck className="w-4 h-4" aria-hidden="true" />
              <span>
                {result.is_uncertain
                  ? "Uncertain / Redirecting to Hospital Care"
                  : "Matched Approved WHO/MoHFW Guidance"}
                {result.offline_fallback ? " (Offline Bundle)" : ""}
              </span>
            </span>
            <button
              type="button"
              onClick={() => speakAnswer(result.answer)}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-white border border-slate-300 text-xs font-bold"
            >
              <Volume2 className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Listen</span>
            </button>
          </div>

          {result.matched_question && (
            <div className="text-xs font-bold text-slate-700">{result.matched_question}</div>
          )}
          <p className="text-sm sm:text-base font-semibold">{result.answer}</p>
          <div className="text-[11px] text-slate-600">
            Source: {result.source_standard} | Policy: Retrieval-only (no LLM generation)
          </div>
        </section>
      )}
    </div>
  );
}
