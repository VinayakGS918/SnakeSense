"use client";

import Link from "next/link";
import { useState } from "react";
import {
  Activity,
  AlertCircle,
  Ambulance,
  CheckCircle2,
  Droplets,
  EyeOff,
  Flame,
  LocateFixed,
  Mic,
  PhoneCall,
  Send,
  Wind,
} from "lucide-react";
import { useApp } from "@/components/AppContext";
import { MANUAL_LOCATION_PRESETS, SYMPTOM_OPTIONS, UI_TEXT } from "@/i18n/translations";
import { createIncidentReport, dispatch108Ambulance } from "@/lib/api";
import { enqueueOfflineIncident } from "@/lib/offline_queue";
import type { AmbulanceDispatch, IncidentCreatedResponse, Language, SymptomTimelineEntry } from "@/lib/types";

const ASHA_TITLES: Record<Language, { title: string; subtitle: string; voiceBtn: string; ageLabel: string; landmarkPlaceholder: string }> = {
  en: {
    title: "ASHA / Village Health Worker Mode",
    subtitle: "Simplified large-button reporting on behalf of a snakebite victim (auto-tags ASHA worker).",
    voiceBtn: "Speak Village / Landmark",
    ageLabel: "Victim Age Group",
    landmarkPlaceholder: "Speak or type village / ward / ASHA hub...",
  },
  kn: {
    title: "ASHA / ಗ್ರಾಮ ಆರೋಗ್ಯ ಕಾರ್ಯಕರ್ತರ ಮೋಡ್",
    subtitle: "ರೋಗಿಯ ಪರವಾಗಿ ವೇಗವಾಗಿ ವರದಿ ಮಾಡಲು ದೊಡ್ಡ ಬಟನ್‌ಗಳ ಸರಳ ಪರದೆ.",
    voiceBtn: "ಗ್ರಾಮದ ಹೆಸರು ಮಾತನಾಡಿ",
    ageLabel: "ರೋಗಿಯ ವಯಸ್ಸು",
    landmarkPlaceholder: "ಗ್ರಾಮ ಅಥವಾ ಗುರುತು ಹೇಳಿ / ಬರೆಯಿರಿ...",
  },
  hi: {
    title: "ASHA / ग्राम स्वास्थ्य कार्यकर्ता मोड",
    subtitle: "पीड़ित की ओर से तेज़ रिपोर्टिंग के लिए बड़े बटन और आइकन वाला सरल दृश्य।",
    voiceBtn: "गांव / पहचान बोलकर लिखें",
    ageLabel: "पीड़ित की आयु",
    landmarkPlaceholder: "गांव / वार्ड बोलें या लिखें...",
  },
  ta: {
    title: "ASHA / கிராம சுகாதாரப் பணியாளர் முறை",
    subtitle: "பாதிக்கப்பட்டவர் சார்பாக விரைவாகப் புகாரளிக்க பெரிய பொத்தான்கள் கொண்ட எளிய திரை.",
    voiceBtn: "கிராமம் / அடையாளத்தைச் சொல்லவும்",
    ageLabel: "வயது வரம்பு",
    landmarkPlaceholder: "கிராமம் அல்லது அடையாளத்தைச் சொல்லவும்...",
  },
};

function getSymptomIcon(id: string) {
  switch (id) {
    case "ptosis_drooping_eyelids":
      return EyeOff;
    case "bleeding":
      return Droplets;
    case "breathing_difficulty":
      return Wind;
    case "severe_pain":
      return Flame;
    default:
      return Activity;
  }
}

export default function AshaWorkerModePage() {
  const { lang, highContrast, isOnline, refreshQueuedCount } = useApp();
  const t = UI_TEXT[lang];
  const copy = ASHA_TITLES[lang] || ASHA_TITLES.en;

  const [lat, setLat] = useState(12.9716);
  const [lon, setLon] = useState(77.5946);
  const [locationSource, setLocationSource] = useState<"gps" | "manual" | "district_fallback">("district_fallback");
  const [landmark, setLandmark] = useState("Bengaluru Urban (ASHA Field Report)");
  const [ageBand, setAgeBand] = useState("18-40");
  const [symptoms, setSymptoms] = useState<string[]>([]);
  const [timeline, setTimeline] = useState<SymptomTimelineEntry[]>([]);
  const [consentGiven, setConsentGiven] = useState(false);
  const [listening, setListening] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [created, setCreated] = useState<IncidentCreatedResponse | null>(null);
  const [dispatchRes, setDispatchRes] = useState<AmbulanceDispatch | null>(null);

  const toggleSymptom = (id: string) => {
    const nowIso = new Date().toISOString();
    setSymptoms((prev) => {
      if (prev.includes(id)) {
        setTimeline((tl) => tl.filter((s) => s.symptom !== id));
        return prev.filter((s) => s !== id);
      }
      setTimeline((tl) => [...tl, { symptom: id, recorded_at: nowIso }]);
      return [...prev, id];
    });
  };

  const handleUseGps = () => {
    if (!("geolocation" in navigator)) {
      setErrorMsg("GPS unavailable — select village/town preset below.");
      return;
    }
    setStatusMsg("Acquiring GPS...");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLat(Number(pos.coords.latitude.toFixed(5)));
        setLon(Number(pos.coords.longitude.toFixed(5)));
        setLocationSource("gps");
        setStatusMsg("GPS locked.");
      },
      () => setErrorMsg("GPS permission denied; using selected town preset.")
    );
  };

  const handleVoiceLandmark = () => {
    if (typeof window === "undefined") return;
    const SpeechRec =
      (window as unknown as { SpeechRecognition?: new () => unknown; webkitSpeechRecognition?: new () => unknown })
        .SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => unknown }).webkitSpeechRecognition;
    if (!SpeechRec) {
      setErrorMsg("Browser voice dictation is unavailable on this device — type landmark below.");
      return;
    }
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
      const text = ev.results?.[0]?.[0]?.transcript || "";
      if (text) setLandmark(text);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    setListening(true);
    rec.start();
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg("");
    setStatusMsg("");
    if (!consentGiven) {
      setErrorMsg("Tick the DPDP consent box below to notify hospitals, or call 108 directly.");
      return;
    }
    const payload = {
      latitude: lat,
      longitude: lon,
      location_source: locationSource,
      location_label: landmark,
      victim_age_band: ageBand,
      reported_by_role: "asha_worker",
      symptoms,
      symptom_timeline: timeline,
      send_pre_alert: true,
      consent_given: true,
    };
    setSubmitting(true);
    if (!isOnline) {
      await enqueueOfflineIncident(payload);
      await refreshQueuedCount();
      setStatusMsg(t.offlineQueueBanner);
      setSubmitting(false);
      return;
    }
    try {
      const res = await createIncidentReport(payload);
      setCreated(res);
      setStatusMsg(`Hospital pre-alerted (${res.incident.assigned_hospital_name || "Nearest hospital"})`);
    } catch {
      await enqueueOfflineIncident(payload);
      await refreshQueuedCount();
      setStatusMsg(t.offlineQueueBanner);
    } finally {
      setSubmitting(false);
    }
  };

  const handleRequestAmbulance = async () => {
    if (!created) return;
    try {
      const d = await dispatch108Ambulance(created.incident.id, created.reporter_token);
      setDispatchRes(d);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to dispatch 108.");
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold">{copy.title}</h1>
          <p className={`text-sm mt-1 ${highContrast ? "text-yellow-200" : "text-slate-600"}`}>
            {copy.subtitle}
          </p>
        </div>
        <a
          href="tel:108"
          className="inline-flex items-center gap-2 px-5 min-h-[56px] rounded-xl bg-red-700 text-white font-extrabold text-base hover:bg-red-800"
        >
          <PhoneCall className="w-5 h-5" aria-hidden="true" />
          <span>{t.call108}</span>
        </a>
      </div>

      <form
        onSubmit={handleSubmit}
        className={`rounded-2xl p-5 border space-y-5 ${
          highContrast ? "bg-zinc-900 border-yellow-400" : "bg-white border-slate-200 shadow-sm text-slate-900"
        }`}
      >
        {/* Step 1: Giant Location Controls */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <button
            type="button"
            onClick={handleUseGps}
            className="min-h-[56px] inline-flex items-center justify-center gap-2 px-4 rounded-xl bg-blue-700 text-white font-extrabold text-base hover:bg-blue-800"
          >
            <LocateFixed className="w-5 h-5" aria-hidden="true" />
            <span>{t.useGps}</span>
          </button>
          <select
            aria-label={t.selectPreset}
            defaultValue="bengaluru_central"
            onChange={(e) => {
              const p = MANUAL_LOCATION_PRESETS.find((item) => item.id === e.target.value);
              if (p) {
                setLat(p.lat);
                setLon(p.lon);
                setLocationSource("district_fallback");
                setLandmark(p.label);
              }
            }}
            className="min-h-[56px] rounded-xl border border-slate-300 px-3 text-base font-bold bg-white text-slate-900"
          >
            {MANUAL_LOCATION_PRESETS.map((p) => (
              <option key={p.id} value={p.id}>
                {p.label}
              </option>
            ))}
          </select>
        </div>

        {/* Voice / Text Village Landmark */}
        <div className="flex flex-wrap gap-2">
          <input
            type="text"
            value={landmark}
            onChange={(e) => setLandmark(e.target.value)}
            placeholder={copy.landmarkPlaceholder}
            aria-label={t.landmarkLabel}
            className="flex-1 min-w-[200px] min-h-[52px] rounded-xl border border-slate-300 px-4 text-base bg-white text-slate-900"
          />
          <button
            type="button"
            onClick={handleVoiceLandmark}
            className={`min-h-[52px] inline-flex items-center gap-2 px-4 rounded-xl font-bold text-sm ${
              listening ? "bg-red-700 text-white" : "bg-slate-900 text-white hover:bg-slate-800"
            }`}
          >
            <Mic className="w-4 h-4" aria-hidden="true" />
            <span>{listening ? "Listening..." : copy.voiceBtn}</span>
          </button>
        </div>

        {/* Large Age Buttons */}
        <fieldset className="space-y-2">
          <legend className="text-sm font-extrabold">{copy.ageLabel}</legend>
          <div className="grid grid-cols-3 sm:grid-cols-6 gap-2">
            {["0-5", "6-12", "13-17", "18-40", "41-60", "60+"].map((band) => (
              <button
                key={band}
                type="button"
                onClick={() => setAgeBand(band)}
                aria-pressed={ageBand === band}
                className={`min-h-[52px] rounded-xl border font-extrabold text-sm ${
                  ageBand === band
                    ? "bg-slate-900 text-white border-slate-900"
                    : "bg-slate-50 text-slate-900 border-slate-300 hover:bg-slate-100"
                }`}
              >
                {band}
              </button>
            ))}
          </div>
        </fieldset>

        {/* Icon-based Giant Symptom Cards */}
        <fieldset className="space-y-2">
          <legend className="text-sm font-extrabold">{t.symptomsLabel}</legend>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {SYMPTOM_OPTIONS.map((sym) => {
              const Icon = getSymptomIcon(sym.id);
              const selected = symptoms.includes(sym.id);
              return (
                <button
                  key={sym.id}
                  type="button"
                  onClick={() => toggleSymptom(sym.id)}
                  aria-pressed={selected}
                  className={`min-h-[60px] p-3.5 rounded-xl border-2 text-left flex items-center gap-3 font-bold text-sm transition-colors ${
                    selected
                      ? "bg-red-700 text-white border-red-900"
                      : "bg-slate-50 text-slate-900 border-slate-300 hover:bg-slate-100"
                  }`}
                >
                  <Icon className="w-6 h-6 shrink-0" aria-hidden="true" />
                  <span>{sym.labels[lang] || sym.labels.en}</span>
                </button>
              );
            })}
          </div>
        </fieldset>

        {/* DPDP Consent */}
        <label className="flex items-start gap-3 p-3.5 min-h-[52px] rounded-xl border border-slate-300 bg-slate-50 text-slate-900 text-xs font-medium cursor-pointer">
          <input
            type="checkbox"
            checked={consentGiven}
            onChange={(e) => setConsentGiven(e.target.checked)}
            className="w-5 h-5 mt-0.5 accent-emerald-700 shrink-0"
          />
          <span>{t.consentLabel}</span>
        </label>

        <button
          type="submit"
          disabled={submitting}
          className="w-full min-h-[60px] inline-flex items-center justify-center gap-2 px-5 rounded-xl bg-emerald-700 text-white font-extrabold text-lg hover:bg-emerald-800 disabled:opacity-60"
        >
          <Send className="w-5 h-5" aria-hidden="true" />
          <span>{submitting ? t.submitting : t.submitEmergency}</span>
        </button>
      </form>

      {errorMsg && (
        <div role="alert" className="p-4 rounded-xl bg-red-100 border border-red-300 text-red-950 text-sm font-bold flex items-center gap-2">
          <AlertCircle className="w-5 h-5 shrink-0" aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      )}

      {statusMsg && (
        <div role="status" className="p-4 rounded-xl bg-emerald-50 border border-emerald-300 text-emerald-950 text-sm font-bold flex items-center gap-2">
          <CheckCircle2 className="w-5 h-5 shrink-0" aria-hidden="true" />
          <span>{statusMsg}</span>
        </div>
      )}

      {created && (
        <div className="p-5 rounded-2xl bg-white border border-emerald-300 text-slate-900 space-y-3">
          <div className="font-extrabold text-base">
            ASHA Report Recorded: {created.incident.reference_code}
          </div>
          <p className="text-sm">
            Assigned Hospital: <strong>{created.incident.assigned_hospital_name || "Nearest 24x7 Hospital"}</strong>
          </p>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={handleRequestAmbulance}
              className="min-h-[48px] inline-flex items-center gap-2 px-4 rounded-xl bg-blue-700 text-white font-bold text-sm hover:bg-blue-800"
            >
              <Ambulance className="w-4 h-4" aria-hidden="true" />
              <span>{t.requestAmbulanceBtn}</span>
            </button>
            <Link
              href="/community"
              className="min-h-[48px] inline-flex items-center gap-2 px-4 rounded-xl bg-slate-900 text-white font-bold text-sm"
            >
              <span>Healer Redirection &amp; Community Hub</span>
            </Link>
          </div>
          {dispatchRes && (
            <div className="p-3 rounded-lg bg-blue-50 border border-blue-200 text-xs font-bold">
              108 Dispatch {dispatchRes.status.toUpperCase()} ({dispatchRes.adapter_name}) — ID: {dispatchRes.id}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
