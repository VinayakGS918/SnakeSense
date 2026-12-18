"use client";

import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import { LocateFixed } from "lucide-react";
import { useApp } from "@/components/AppContext";
import { HospitalCard } from "@/components/HospitalCard";
import { MANUAL_LOCATION_PRESETS, UI_TEXT } from "@/i18n/translations";
import { fetchNearbyHospitals } from "@/lib/api";
import { cacheNearbyHospitals, loadCachedNearbyHospitals } from "@/lib/offline";
import type { RankedHospital } from "@/lib/types";

const HospitalMap = dynamic(
  () => import("@/components/HospitalMap").then((mod) => mod.HospitalMap),
  { ssr: false }
);

export default function HospitalsPage() {
  const { lang } = useApp();
  const t = UI_TEXT[lang];
  const [lat, setLat] = useState(12.9716);
  const [lon, setLon] = useState(77.5946);
  const [hospitals, setHospitals] = useState<RankedHospital[]>([]);
  const [cachedAt, setCachedAt] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const search = async (targetLat: number, targetLon: number) => {
    setLoading(true);
    try {
      const res = await fetchNearbyHospitals({ lat: targetLat, lon: targetLon, radius_km: 200 });
      setHospitals(res.hospitals);
      setCachedAt(null);
      cacheNearbyHospitals(res);
    } catch {
      const cached = loadCachedNearbyHospitals();
      if (cached) {
        setHospitals(cached.data.hospitals);
        setCachedAt(cached.savedAt);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    search(lat, lon);
  }, []);

  const handleGps = () => {
    if (!("geolocation" in navigator)) return;
    navigator.geolocation.getCurrentPosition((pos) => {
      const nextLat = Number(pos.coords.latitude.toFixed(5));
      const nextLon = Number(pos.coords.longitude.toFixed(5));
      setLat(nextLat);
      setLon(nextLon);
      search(nextLat, nextLon);
    });
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold">{t.nearbyHospitalsTitle}</h1>
          <p className="text-xs text-slate-600">
            Ranked by distance, verified antivenom availability, and 24x7 capability. Hospitals with stale or unknown stock remain visible so you can call ahead.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label={t.selectPreset}
            onChange={(e) => {
              const p = MANUAL_LOCATION_PRESETS.find((x) => x.id === e.target.value);
              if (p) {
                setLat(p.lat);
                setLon(p.lon);
                search(p.lat, p.lon);
              }
            }}
            className="rounded-md border border-slate-300 px-3 py-2 text-xs bg-white text-slate-900"
          >
            {MANUAL_LOCATION_PRESETS.map((p) => (
              <option key={p.id} value={p.id}>
                {p.label}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={handleGps}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-md bg-blue-700 text-white text-xs font-bold hover:bg-blue-800"
          >
            <LocateFixed className="w-4 h-4" aria-hidden="true" />
            <span>{t.useGps}</span>
          </button>
        </div>
      </div>

      {cachedAt && (
        <div role="alert" className="p-3 rounded-lg bg-amber-100 border border-amber-300 text-amber-950 text-xs">
          <strong>{t.staleNoticeTitle}:</strong> {t.staleNoticeBody} ({new Date(cachedAt).toLocaleString()})
        </div>
      )}

      <HospitalMap centerLat={lat} centerLon={lon} hospitals={hospitals} />

      {loading && <p className="text-sm font-medium">Loading ranked hospitals...</p>}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {hospitals.map((h) => (
          <HospitalCard key={h.id} hospital={h} />
        ))}
      </div>
    </div>
  );
}
