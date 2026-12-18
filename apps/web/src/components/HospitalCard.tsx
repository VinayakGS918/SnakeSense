"use client";

import { AlertTriangle, CheckCircle2, Clock, HelpCircle, Navigation, PhoneCall } from "lucide-react";
import { useApp } from "@/components/AppContext";
import { UI_TEXT } from "@/i18n/translations";
import { buildGoogleOrOsmDirectionsHref } from "@/lib/offline";
import type { RankedHospital } from "@/lib/types";

export function HospitalCard({ hospital }: { hospital: RankedHospital }) {
  const { lang, highContrast } = useApp();
  const t = UI_TEXT[lang];

  const statusMeta = {
    available: {
      label: t.statusAvailable,
      cls: "bg-emerald-100 text-emerald-900 border-emerald-300",
      Icon: CheckCircle2,
    },
    stale: {
      label: t.statusStale,
      cls: "bg-amber-100 text-amber-950 border-amber-300",
      Icon: Clock,
    },
    unknown: {
      label: t.statusUnknown,
      cls: "bg-slate-200 text-slate-900 border-slate-300",
      Icon: HelpCircle,
    },
    out_of_stock: {
      label: t.statusOut,
      cls: "bg-red-100 text-red-900 border-red-300",
      Icon: AlertTriangle,
    },
  }[hospital.antivenom_status];

  const StatusIcon = statusMeta.Icon;

  return (
    <article
      className={`rounded-xl p-4 border transition-shadow ${
        highContrast
          ? "bg-zinc-900 border-yellow-400 text-yellow-100"
          : "bg-white border-slate-200 shadow-sm hover:shadow-md"
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-lg font-bold">{hospital.name}</h3>
            {hospital.is_24x7 && (
              <span className="px-2 py-0.5 text-xs font-bold rounded bg-blue-100 text-blue-900">
                24x7
              </span>
            )}
          </div>
          <p className={`text-xs mt-0.5 ${highContrast ? "text-yellow-200" : "text-slate-600"}`}>
            {hospital.address} ({hospital.district})
          </p>
        </div>

        <div className="text-right">
          <div className="text-lg font-extrabold text-red-600">
            {hospital.distance_km.toFixed(1)} km
          </div>
          <div className={`text-xs ${highContrast ? "text-yellow-200" : "text-slate-600"}`}>
            ~{hospital.eta_minutes} min ({hospital.routing_source === "osrm" ? "OSRM" : "est."})
          </div>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <span
          className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border text-xs font-bold ${statusMeta.cls}`}
        >
          <StatusIcon className="w-4 h-4 shrink-0" aria-hidden="true" />
          <span>{statusMeta.label}</span>
          <span>({hospital.available_vials} vials)</span>
        </span>

        <span className="px-2 py-1 rounded-md bg-slate-100 text-slate-800 text-xs font-medium">
          Verified:{" "}
          {hospital.stock_verified_at
            ? new Date(hospital.stock_verified_at).toLocaleString()
            : "Unverified"}
        </span>

        {hospital.has_expiring_soon_batches && (
          <span className="px-2 py-1 rounded-md bg-orange-100 text-orange-900 text-xs font-semibold">
            Has batch expiring soon
          </span>
        )}
      </div>

      {/* Live Hospital Readiness Badges */}
      <div className="mt-2.5 flex flex-wrap items-center gap-1.5 text-[11px] font-semibold">
        <span
          className={`px-2 py-1 rounded border ${
            hospital.icu_beds_available > 0
              ? "bg-blue-50 text-blue-900 border-blue-200"
              : "bg-slate-100 text-slate-600 border-slate-200"
          }`}
        >
          ICU Beds: {hospital.icu_beds_available}
        </span>
        <span
          className={`px-2 py-1 rounded border ${
            hospital.ventilators_available > 0
              ? "bg-indigo-50 text-indigo-900 border-indigo-200"
              : "bg-slate-100 text-slate-600 border-slate-200"
          }`}
        >
          Ventilators: {hospital.ventilators_available}
        </span>
        <span
          className={`px-2 py-1 rounded border ${
            hospital.blood_bank_ready
              ? "bg-rose-50 text-rose-900 border-rose-200"
              : "bg-slate-100 text-slate-600 border-slate-200"
          }`}
        >
          Blood Bank: {hospital.blood_bank_ready ? "Ready" : "Check"}
        </span>
        <span
          className={`px-2 py-1 rounded border ${
            hospital.physician_on_duty
              ? "bg-emerald-50 text-emerald-900 border-emerald-200"
              : "bg-amber-50 text-amber-900 border-amber-200"
          }`}
        >
          Physician: {hospital.physician_on_duty ? "On Duty" : "On Call / Check"}
        </span>
      </div>

      {hospital.score_breakdown && (
        <div className={`mt-2 text-[11px] ${highContrast ? "text-yellow-300" : "text-slate-500"}`}>
          Rank Score {hospital.score_breakdown.total_score} (Travel{" "}
          {hospital.score_breakdown.distance_travel_score}, Freshness{" "}
          {hospital.score_breakdown.stock_freshness_score}, Readiness{" "}
          {hospital.score_breakdown.readiness_score})
        </div>
      )}

      <ul className={`mt-2 text-xs space-y-0.5 list-disc list-inside ${highContrast ? "text-yellow-200" : "text-slate-600"}`}>
        {hospital.ranking_reasons.map((reason, idx) => (
          <li key={idx}>{reason}</li>
        ))}
      </ul>

      <div className="mt-3 flex flex-wrap gap-2">
        <a
          href={`tel:${hospital.phone_emergency}`}
          className="flex-1 min-w-[140px] min-h-[48px] inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-red-700 text-white font-bold hover:bg-red-800 focus:outline-none focus:ring-2 focus:ring-red-600"
        >
          <PhoneCall className="w-4 h-4" aria-hidden="true" />
          <span>
            {t.callHospital} ({hospital.phone_emergency})
          </span>
        </a>

        <a
          href={buildGoogleOrOsmDirectionsHref(hospital.latitude, hospital.longitude, hospital.name)}
          target="_blank"
          rel="noopener noreferrer"
          className="flex-1 min-w-[140px] min-h-[48px] inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-slate-900 text-white font-bold hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-900"
        >
          <Navigation className="w-4 h-4" aria-hidden="true" />
          <span>{t.navigateMaps}</span>
        </a>
      </div>
    </article>
  );
}
