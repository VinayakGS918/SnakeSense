"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useState } from "react";
import {
  AlertCircle,
  Ambulance,
  BookOpen,
  CheckCircle,
  ClipboardCopy,
  Clock,
  LocateFixed,
  MapPin,
  MessageSquareWarning,
  PhoneCall,
  QrCode,
  Send,
  ShieldCheck,
} from "lucide-react";
import { useApp } from "@/components/AppContext";
import { HospitalCard } from "@/components/HospitalCard";
import { HandoverQrSvg } from "@/components/HandoverQrSvg";
import { MANUAL_LOCATION_PRESETS, SYMPTOM_OPTIONS, UI_TEXT } from "@/i18n/translations";
import {
  createIncidentReport,
  dispatch108Ambulance,
  fetchHandoverCard,
  fetchNearbyHospitals,
  withdrawIncidentConsent,
} from "@/lib/api";
import {
  buildSmsHref,
  cacheNearbyHospitals,
  loadCachedNearbyHospitals,
} from "@/lib/offline";
import { enqueueOfflineIncident } from "@/lib/offline_queue";
import type {
  AmbulanceDispatch,
  HandoverCard,
  IncidentCreatedResponse,
  RankedHospital,
  SymptomTimelineEntry,
} from "@/lib/types";

const HospitalMap = dynamic(
  () => import("@/components/HospitalMap").then((mod) => mod.HospitalMap),
  { ssr: false }
);

export default function EmergencyHomePage() {
  const { lang, highContrast, isOnline, refreshQueuedCount } = useApp();
  const t = UI_TEXT[lang];

  const defaultLat = Number(process.env.NEXT_PUBLIC_DEFAULT_LAT || "12.9716");
  const defaultLon = Number(process.env.NEXT_PUBLIC_DEFAULT_LON || "77.5946");
  const emergencySmsNumber = process.env.NEXT_PUBLIC_EMERGENCY_SMS_NUMBER || "+911080000108";

  const [lat, setLat] = useState<number>(defaultLat);
  const [lon, setLon] = useState<number>(defaultLon);
  const [locationSource, setLocationSource] = useState<"gps" | "manual" | "district_fallback">("manual");
  const [locationLabel, setLocationLabel] = useState<string>("Bengaluru Urban (Manual Fallback)");
  const [gpsStatus, setGpsStatus] = useState<string>("");

  const [ageBand, setAgeBand] = useState<string>("18-40");
  const [reportedByRole, setReportedByRole] = useState<string>("citizen");
  const [symptoms, setSymptoms] = useState<string[]>([]);
  const [symptomTimeline, setSymptomTimeline] = useState<SymptomTimelineEntry[]>([]);
  const [callbackPhone, setCallbackPhone] = useState<string>("");
  const [biteMinutesAgo, setBiteMinutesAgo] = useState<string>("");
  const [consentGiven, setConsentGiven] = useState<boolean>(false);

  const [hospitals, setHospitals] = useState<RankedHospital[]>([]);
  const [usingCachedData, setUsingCachedData] = useState<{ savedAt: string } | null>(null);
  const [loadingHospitals, setLoadingHospitals] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string>("");
  const [queuedNotice, setQueuedNotice] = useState<string>("");
  const [createdResult, setCreatedResult] = useState<IncidentCreatedResponse | null>(null);
  const [dispatching108, setDispatching108] = useState<boolean>(false);
  const [dispatchResult, setDispatchResult] = useState<AmbulanceDispatch | null>(null);
  const [handoverCard, setHandoverCard] = useState<HandoverCard | null>(null);
  const [shareStatus, setShareStatus] = useState<string>("");
  const [consentWithdrawn, setConsentWithdrawn] = useState<boolean>(false);

  const loadHospitals = async (targetLat: number, targetLon: number, selectedSymptoms: string[]) => {
    setLoadingHospitals(true);
    setErrorMsg("");
    try {
      const res = await fetchNearbyHospitals({
        lat: targetLat,
        lon: targetLon,
        radius_km: 150,
        symptoms: selectedSymptoms,
      });
      setHospitals(res.hospitals);
      setUsingCachedData(null);
      cacheNearbyHospitals(res);
    } catch {
      const cached = loadCachedNearbyHospitals();
      if (cached) {
        setHospitals(cached.data.hospitals);
        setUsingCachedData({ savedAt: cached.savedAt });
      } else {
        setErrorMsg("Unable to reach server. Use Call 108 or SMS Fallback below immediately.");
      }
    } finally {
      setLoadingHospitals(false);
    }
  };

  useEffect(() => {
    // Load initial hospitals for default fallback without forcing geolocation prompt on mount
    loadHospitals(defaultLat, defaultLon, []);
    try {
      const saved = sessionStorage.getItem("snakesense_active_emergency_v1");
      if (saved) {
        const parsed = JSON.parse(saved);
        if (parsed.createdResult) setCreatedResult(parsed.createdResult);
        if (parsed.handoverCard) setHandoverCard(parsed.handoverCard);
        if (parsed.dispatchResult) setDispatchResult(parsed.dispatchResult);
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    try {
      if (createdResult) {
        sessionStorage.setItem(
          "snakesense_active_emergency_v1",
          JSON.stringify({ createdResult, handoverCard, dispatchResult })
        );
      }
    } catch {
      // ignore storage errors
    }
  }, [createdResult, handoverCard, dispatchResult]);

  const handleRequestGps = () => {
    if (!("geolocation" in navigator)) {
      setGpsStatus("GPS unavailable in this browser. Please choose an area or enter coordinates below.");
      setLocationSource("manual");
      return;
    }
    setGpsStatus("Requesting GPS coordinates...");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const nextLat = Number(pos.coords.latitude.toFixed(5));
        const nextLon = Number(pos.coords.longitude.toFixed(5));
        setLat(nextLat);
        setLon(nextLon);
        setLocationSource("gps");
        setLocationLabel("Device GPS");
        setGpsStatus(`GPS locked: ${nextLat}, ${nextLon}`);
        loadHospitals(nextLat, nextLon, symptoms);
      },
      () => {
        setLocationSource("manual");
        setGpsStatus("GPS permission denied or unavailable. Using manual location fallback.");
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  };

  const handlePresetChange = (presetId: string) => {
    const found = MANUAL_LOCATION_PRESETS.find((p) => p.id === presetId);
    if (!found) return;
    setLat(found.lat);
    setLon(found.lon);
    setLocationSource("district_fallback");
    setLocationLabel(found.label);
    loadHospitals(found.lat, found.lon, symptoms);
  };

  const toggleSymptom = (id: string) => {
    const nowIso = new Date().toISOString();
    setSymptoms((prev) => {
      if (prev.includes(id)) {
        setSymptomTimeline((tl) => tl.filter((item) => item.symptom !== id));
        return prev.filter((item) => item !== id);
      }
      setSymptomTimeline((tl) => [...tl, { symptom: id, recorded_at: nowIso }]);
      return [...prev, id];
    });
  };

  const nearestHospital = hospitals[0] || null;
  const fallbackSmsBody =
    createdResult?.sms_fallback_payload ||
    `SNAKEBITE ALERT: Loc ${lat.toFixed(5)},${lon.toFixed(5)} (${locationLabel || "manual"}); Age ${ageBand}; BiteAgo ${biteMinutesAgo || "?"}m; Symptoms: ${symptoms.join(",") || "unspecified"}; NearestHospital: ${nearestHospital ? `${nearestHospital.name} (${nearestHospital.district})` : "108-route"}. Need urgent care.`;

  const handleCallAndShare108 = async () => {
    const shareText = `SNAKEBITE EMERGENCY - NEED 108 AMBULANCE\nLocation: ${lat.toFixed(5)}, ${lon.toFixed(5)} (${locationLabel})\nMap: https://www.openstreetmap.org/?mlat=${lat.toFixed(5)}&mlon=${lon.toFixed(5)}#map=15/${lat.toFixed(5)}/${lon.toFixed(5)}\nSymptoms: ${symptoms.join(", ") || "unspecified"}\nNearest Hospital: ${nearestHospital?.name || "Locating..."}`;
    try {
      if (navigator.share) {
        await navigator.share({ title: "SnakeSense 108 Emergency Location", text: shareText });
        setShareStatus("Emergency location shared.");
      } else if (navigator.clipboard) {
        await navigator.clipboard.writeText(shareText);
        setShareStatus("Live location summary copied to clipboard while dialing 108.");
      }
    } catch {
      // Share cancelled or unavailable; still dial 108
    }
    window.location.href = "tel:108";
  };

  const handleSubmitEmergency = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg("");
    setQueuedNotice("");
    setDispatchResult(null);
    setHandoverCard(null);
    setConsentWithdrawn(false);

    if (!consentGiven) {
      setErrorMsg("Please tick the DPDP consent box to submit incident details, or use Call 108 / nearby hospital list directly.");
      return;
    }

    const payload = {
      latitude: lat,
      longitude: lon,
      location_source: locationSource,
      location_label: locationLabel || undefined,
      victim_age_band: ageBand,
      reported_by_role: reportedByRole,
      symptoms,
      symptom_timeline: symptomTimeline,
      bite_time_minutes_ago: biteMinutesAgo ? Number(biteMinutesAgo) : undefined,
      callback_phone: callbackPhone || undefined,
      send_pre_alert: true,
      consent_given: consentGiven,
    };

    setSubmitting(true);
    if (!isOnline) {
      await enqueueOfflineIncident(payload);
      await refreshQueuedCount();
      setQueuedNotice(t.offlineQueueBanner);
      setSubmitting(false);
      return;
    }

    try {
      const res = await createIncidentReport(payload);
      setCreatedResult(res);
      await loadHospitals(lat, lon, symptoms);
      try {
        const card = await fetchHandoverCard(res.incident.id, res.reporter_token);
        setHandoverCard(card);
      } catch {
        // Optional handover fetch failure should not block confirmation
      }
    } catch {
      await enqueueOfflineIncident(payload);
      await refreshQueuedCount();
      setQueuedNotice(t.offlineQueueBanner);
      setErrorMsg(
        "Network failed — report saved to offline queue and will auto-sync. Call 108 or send Emergency SMS now."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleDispatch108 = async () => {
    if (!createdResult) return;
    setDispatching108(true);
    try {
      const res = await dispatch108Ambulance(
        createdResult.incident.id,
        createdResult.reporter_token
      );
      setDispatchResult(res);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not dispatch 108 ambulance.");
    } finally {
      setDispatching108(false);
    }
  };

  const handleCopyHandover = async () => {
    if (!handoverCard) return;
    try {
      await navigator.clipboard.writeText(handoverCard.handover_summary_text);
      setShareStatus("Pre-arrival handover summary copied.");
    } catch {
      setShareStatus("Unable to copy automatically — please read the card to the receiving doctor.");
    }
  };

  const handleWithdrawConsent = async () => {
    if (!createdResult) return;
    try {
      await withdrawIncidentConsent(createdResult.incident.id, createdResult.reporter_token);
      setConsentWithdrawn(true);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to withdraw consent.");
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Emergency Action Strip */}
      <section aria-labelledby="emergency-heading" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 id="emergency-heading" className="text-2xl sm:text-3xl font-extrabold tracking-tight">
              {t.reportAndFind}
            </h1>
            <p className={`text-sm mt-1 ${highContrast ? "text-yellow-200" : "text-slate-600"}`}>
              {t.noLoginRequired}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={handleCallAndShare108}
              className="inline-flex items-center gap-2 px-4 min-h-[48px] rounded-lg bg-red-700 text-white font-bold hover:bg-red-800 focus:outline-none focus:ring-2 focus:ring-red-600"
            >
              <PhoneCall className="w-4 h-4" aria-hidden="true" />
              <span>{t.callAmbulanceShare}</span>
            </button>
            <Link
              href="/first-aid"
              className="inline-flex items-center gap-2 px-4 min-h-[48px] rounded-lg bg-emerald-700 text-white font-bold hover:bg-emerald-800 focus:outline-none focus:ring-2 focus:ring-emerald-600"
            >
              <BookOpen className="w-4 h-4" aria-hidden="true" />
              <span>{t.navFirstAid}</span>
            </Link>
          </div>
        </div>
        {shareStatus && (
          <p role="status" className="text-xs font-semibold text-blue-700">
            {shareStatus}
          </p>
        )}
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Emergency Report Form + SMS Fallback */}
        <section
          aria-label="Report snakebite emergency"
          className={`lg:col-span-5 rounded-xl p-5 border space-y-4 ${
            highContrast ? "bg-zinc-900 border-yellow-400" : "bg-white border-slate-200 shadow-sm"
          }`}
        >
          <form onSubmit={handleSubmitEmergency} className="space-y-4">
            {/* Location Controls (only requests GPS on click) */}
            <div className="space-y-2">
              <button
                type="button"
                onClick={handleRequestGps}
                className="w-full inline-flex items-center justify-center gap-2 px-4 py-3 rounded-lg bg-blue-700 text-white font-bold hover:bg-blue-800 focus:outline-none focus:ring-2 focus:ring-blue-600"
              >
                <LocateFixed className="w-5 h-5" aria-hidden="true" />
                <span>{t.useGps}</span>
              </button>
              {gpsStatus && (
                <p role="status" className="text-xs font-medium text-blue-700 dark:text-blue-300">
                  {gpsStatus}
                </p>
              )}
            </div>

            <div className="p-3 rounded-lg border border-slate-200 bg-slate-50 text-slate-900 space-y-2.5">
              <div className="flex items-center gap-1.5 text-xs font-bold text-slate-700">
                <MapPin className="w-4 h-4" aria-hidden="true" />
                <span>{t.manualFallbackTitle}</span>
              </div>

              <div>
                <label htmlFor="preset-area" className="block text-xs font-semibold mb-1">
                  {t.selectPreset}
                </label>
                <select
                  id="preset-area"
                  onChange={(e) => handlePresetChange(e.target.value)}
                  defaultValue="bengaluru_central"
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm bg-white"
                >
                  {MANUAL_LOCATION_PRESETS.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label htmlFor="lat-input" className="block text-xs font-semibold mb-1">
                    {t.latLabel}
                  </label>
                  <input
                    id="lat-input"
                    type="number"
                    step="0.0001"
                    value={lat}
                    onChange={(e) => {
                      setLat(Number(e.target.value));
                      setLocationSource("manual");
                    }}
                    className="w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-sm bg-white"
                    required
                  />
                </div>
                <div>
                  <label htmlFor="lon-input" className="block text-xs font-semibold mb-1">
                    {t.lonLabel}
                  </label>
                  <input
                    id="lon-input"
                    type="number"
                    step="0.0001"
                    value={lon}
                    onChange={(e) => {
                      setLon(Number(e.target.value));
                      setLocationSource("manual");
                    }}
                    className="w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-sm bg-white"
                    required
                  />
                </div>
              </div>

              <div>
                <label htmlFor="landmark-input" className="block text-xs font-semibold mb-1">
                  {t.landmarkLabel}
                </label>
                <input
                  id="landmark-input"
                  type="text"
                  value={locationLabel}
                  onChange={(e) => setLocationLabel(e.target.value)}
                  placeholder="e.g., Near bus stand, village road"
                  className="w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-sm bg-white"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="age-band" className="block text-xs font-bold mb-1">
                  {t.ageBandLabel}
                </label>
                <select
                  id="age-band"
                  value={ageBand}
                  onChange={(e) => setAgeBand(e.target.value)}
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm bg-white text-slate-900"
                >
                  <option value="0-5">0-5 yrs</option>
                  <option value="6-12">6-12 yrs</option>
                  <option value="13-17">13-17 yrs</option>
                  <option value="18-40">18-40 yrs</option>
                  <option value="41-60">41-60 yrs</option>
                  <option value="60+">60+ yrs</option>
                  <option value="unknown">Unknown</option>
                </select>
              </div>
              <div>
                <label htmlFor="bite-mins" className="block text-xs font-bold mb-1">
                  Minutes since bite
                </label>
                <input
                  id="bite-mins"
                  type="number"
                  min={0}
                  max={10080}
                  value={biteMinutesAgo}
                  onChange={(e) => setBiteMinutesAgo(e.target.value)}
                  placeholder="e.g. 20"
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm bg-white text-slate-900"
                />
              </div>
            </div>

            <div>
              <label htmlFor="reporter-role" className="block text-xs font-bold mb-1">
                {t.reporterRoleLabel}
              </label>
              <select
                id="reporter-role"
                value={reportedByRole}
                onChange={(e) => setReportedByRole(e.target.value)}
                className="w-full min-h-[48px] rounded-md border border-slate-300 px-3 py-2 text-sm bg-white text-slate-900"
              >
                <option value="citizen">Victim / Family Member</option>
                <option value="asha_worker">ASHA / Village Health Worker</option>
                <option value="bystander">Bystander / First Responder</option>
              </select>
            </div>

            <fieldset>
              <legend className="text-xs font-bold mb-1.5">{t.symptomsLabel}</legend>
              <div className="grid grid-cols-1 gap-1.5">
                {SYMPTOM_OPTIONS.map((sym) => {
                  const checked = symptoms.includes(sym.id);
                  const entry = symptomTimeline.find((s) => s.symptom === sym.id);
                  return (
                    <label
                      key={sym.id}
                      className={`flex items-center justify-between gap-2 p-3 min-h-[48px] rounded-md border text-xs cursor-pointer ${
                        checked
                          ? "bg-red-50 border-red-400 text-red-950 font-semibold"
                          : "bg-white border-slate-200 text-slate-800"
                      }`}
                    >
                      <span className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleSymptom(sym.id)}
                          className="w-5 h-5 accent-red-700"
                        />
                        <span>{sym.labels[lang] || sym.labels.en}</span>
                      </span>
                      {entry && (
                        <span className="inline-flex items-center gap-1 text-[11px] font-mono text-red-800">
                          <Clock className="w-3 h-3" aria-hidden="true" />
                          {new Date(entry.recorded_at).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </span>
                      )}
                    </label>
                  );
                })}
              </div>
            </fieldset>

            <div>
              <label htmlFor="callback-phone" className="block text-xs font-bold mb-1">
                {t.phoneLabel}
              </label>
              <input
                id="callback-phone"
                type="tel"
                value={callbackPhone}
                onChange={(e) => setCallbackPhone(e.target.value)}
                placeholder="+91..."
                className="w-full min-h-[48px] rounded-md border border-slate-300 px-3 py-2 text-sm bg-white text-slate-900"
              />
            </div>

            <label className="flex items-start gap-2.5 p-3 min-h-[48px] rounded-lg border border-slate-300 bg-slate-50 text-slate-900 text-xs cursor-pointer">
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
              className="w-full min-h-[48px] inline-flex items-center justify-center gap-2 px-4 py-3.5 rounded-lg bg-red-700 text-white font-extrabold text-base hover:bg-red-800 disabled:opacity-60 focus:outline-none focus:ring-2 focus:ring-red-600"
            >
              <Send className="w-5 h-5" aria-hidden="true" />
              <span>{submitting ? t.submitting : t.submitEmergency}</span>
            </button>
          </form>

          {queuedNotice && (
            <div role="status" className="p-3 rounded-lg bg-amber-100 border border-amber-400 text-amber-950 text-xs font-bold">
              {queuedNotice}
            </div>
          )}

          {errorMsg && (
            <div role="alert" className="p-3 rounded-lg bg-red-100 border border-red-300 text-red-950 text-xs flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
              <span>{errorMsg}</span>
            </div>
          )}

          {createdResult && (
            <div role="status" className="p-3.5 rounded-lg bg-emerald-50 border border-emerald-300 text-emerald-950 text-xs space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 font-bold text-sm">
                  <CheckCircle className="w-4 h-4" aria-hidden="true" />
                  <span>Incident Recorded: {createdResult.incident.reference_code}</span>
                </div>
                <div className="flex items-center gap-3">
                  {!consentWithdrawn && (
                    <button
                      type="button"
                      onClick={handleWithdrawConsent}
                      className="text-[11px] underline font-semibold text-emerald-900 hover:text-red-800"
                    >
                      Withdraw DPDP Consent
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      setCreatedResult(null);
                      setHandoverCard(null);
                      setDispatchResult(null);
                      setConsentWithdrawn(false);
                      sessionStorage.removeItem("snakesense_active_emergency_v1");
                    }}
                    className="text-[11px] underline font-semibold text-slate-700 hover:text-slate-950"
                  >
                    New Report
                  </button>
                </div>
              </div>
              {consentWithdrawn && (
                <div className="p-2 rounded bg-slate-200 text-slate-900 font-semibold">
                  Consent withdrawn &amp; callback phone redacted per DPDP audit policy.
                </div>
              )}
              <p>
                Assigned Hospital:{" "}
                <strong>{createdResult.incident.assigned_hospital_name || "Select from list"}</strong>
                {createdResult.eta_minutes ? ` (~${createdResult.eta_minutes} min ETA)` : ""}
              </p>
              <p>
                Pre-Alert Status:{" "}
                <strong>
                  {createdResult.pre_alert_delivered
                    ? `Hospital notified (${createdResult.pre_alert_provider})`
                    : "Please call the hospital directly"}
                </strong>
              </p>
              {createdResult.incident.severity_flags && createdResult.incident.severity_flags.length > 0 && (
                <div className="flex flex-wrap gap-1">
                  {createdResult.incident.severity_flags.map((flag, i) => (
                    <span key={i} className="px-2 py-0.5 rounded bg-red-100 text-red-900 font-bold">
                      {flag}
                    </span>
                  ))}
                </div>
              )}

              <button
                type="button"
                onClick={handleDispatch108}
                disabled={dispatching108}
                className="w-full min-h-[48px] inline-flex items-center justify-center gap-2 px-3 py-2.5 rounded-lg bg-blue-700 text-white font-bold hover:bg-blue-800 disabled:opacity-60"
              >
                <Ambulance className="w-4 h-4" aria-hidden="true" />
                <span>{dispatching108 ? "Dispatching 108..." : t.requestAmbulanceBtn}</span>
              </button>

              {dispatchResult && (
                <div className="p-2.5 rounded bg-blue-100 text-blue-950 border border-blue-300 space-y-0.5">
                  <div className="font-bold">
                    108 Dispatch Status: {dispatchResult.status.toUpperCase()} ({dispatchResult.adapter_name})
                  </div>
                  <div className="font-mono text-[11px]">Dispatch ID: {dispatchResult.id}</div>
                </div>
              )}

              {handoverCard && (
                <div className="p-3 rounded-lg bg-white border border-emerald-300 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 font-extrabold text-xs text-slate-900">
                      <QrCode className="w-4 h-4 text-emerald-700" aria-hidden="true" />
                      <span>{t.handoverTitle}</span>
                    </div>
                    <button
                      type="button"
                      onClick={handleCopyHandover}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-900 text-white font-bold text-[11px]"
                    >
                      <ClipboardCopy className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>{t.copyHandover}</span>
                    </button>
                  </div>
                  <div className="flex items-start gap-3">
                    <HandoverQrSvg value={`${handoverCard.reference_code}|${handoverCard.handover_summary_text}`} />
                    <pre className="flex-1 whitespace-pre-wrap font-mono text-[11px] bg-slate-50 p-2 rounded border border-slate-200 text-slate-900">
                      {handoverCard.handover_summary_text}
                    </pre>
                  </div>
                  <p className="text-[11px] text-slate-600 flex items-center gap-1">
                    <ShieldCheck className="w-3.5 h-3.5 text-emerald-700 shrink-0" aria-hidden="true" />
                    <span>{handoverCard.disclaimer}</span>
                  </p>
                </div>
              )}
            </div>
          )}

          {/* SMS Fallback Box */}
          <div className="p-3 rounded-lg bg-amber-50 border border-amber-300 text-amber-950 space-y-2">
            <div className="flex items-center gap-1.5 text-xs font-bold">
              <MessageSquareWarning className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>{t.smsFallbackTitle}</span>
            </div>
            <p className="text-xs">{t.smsFallbackDesc}</p>
            <a
              href={buildSmsHref(emergencySmsNumber, fallbackSmsBody)}
              className="w-full inline-flex items-center justify-center gap-2 px-3 py-2 rounded-md bg-amber-600 text-white font-bold text-xs hover:bg-amber-700"
            >
              <PhoneCall className="w-4 h-4" aria-hidden="true" />
              <span>{t.smsFallbackBtn}</span>
            </a>
            <code className="block text-[11px] bg-white/80 p-2 rounded border border-amber-200 break-words">
              {fallbackSmsBody}
            </code>
          </div>
        </section>

        {/* Right: Map + Ranked Nearby Hospitals */}
        <section aria-labelledby="hospitals-heading" className="lg:col-span-7 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 id="hospitals-heading" className="text-xl font-extrabold">
              {t.nearbyHospitalsTitle} ({hospitals.length})
            </h2>
            <button
              type="button"
              onClick={() => loadHospitals(lat, lon, symptoms)}
              className="px-3 py-1.5 rounded-md border border-slate-300 text-xs font-semibold hover:bg-slate-100"
            >
              {loadingHospitals ? "Refreshing..." : "Refresh Nearby"}
            </button>
          </div>

          {usingCachedData && (
            <div role="alert" className="p-3 rounded-lg bg-amber-100 border border-amber-300 text-amber-950 text-xs">
              <strong>{t.staleNoticeTitle}:</strong> {t.staleNoticeBody} (Saved{" "}
              {new Date(usingCachedData.savedAt).toLocaleString()})
            </div>
          )}

          <HospitalMap centerLat={lat} centerLon={lon} hospitals={hospitals} />

          <div className="space-y-3">
            {hospitals.map((hosp) => (
              <HospitalCard key={hosp.id} hospital={hosp} />
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
