import type { NearbyHospitalsResponse } from "./types";

const HOSPITALS_CACHE_KEY = "snakesense_cached_hospitals_v1";

export function cacheNearbyHospitals(data: NearbyHospitalsResponse): void {
  if (typeof window === "undefined") return;
  try {
    localStorage.setItem(
      HOSPITALS_CACHE_KEY,
      JSON.stringify({ savedAt: new Date().toISOString(), data })
    );
  } catch {
    // ignore storage quota errors
  }
}

export function loadCachedNearbyHospitals(): { savedAt: string; data: NearbyHospitalsResponse } | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = localStorage.getItem(HOSPITALS_CACHE_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as { savedAt: string; data: NearbyHospitalsResponse };
  } catch {
    return null;
  }
}

export function buildSmsHref(phoneNumber: string, body: string): string {
  const cleanNum = phoneNumber.replace(/\s+/g, "");
  return `sms:${cleanNum}?body=${encodeURIComponent(body)}`;
}

export function buildGoogleOrOsmDirectionsHref(lat: number, lon: number, name?: string): string {
  // Universal OpenStreetMap directions link (works in browser without proprietary keys)
  const label = name ? ` (${encodeURIComponent(name)})` : "";
  return `https://www.openstreetmap.org/directions?engine=fossgis_osrm_car&route=%3B${lat}%2C${lon}#map=14/${lat}/${lon}${label ? "" : ""}`;
}
