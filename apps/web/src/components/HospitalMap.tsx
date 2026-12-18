"use client";

import { useEffect, useRef } from "react";
import L from "leaflet";
import type { RankedHospital } from "@/lib/types";

interface HospitalMapProps {
  centerLat: number;
  centerLon: number;
  hospitals: RankedHospital[];
}

const STATUS_COLORS: Record<RankedHospital["antivenom_status"], string> = {
  available: "#15803d",
  stale: "#d97706",
  unknown: "#475569",
  out_of_stock: "#b91c1c",
};

export function HospitalMap({ centerLat, centerLon, hospitals }: HospitalMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current).setView([centerLat, centerLon], 10);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(map);
    const layer = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerRef.current = layer;

    return () => {
      map.remove();
      mapRef.current = null;
      layerRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const layer = layerRef.current;
    if (!map || !layer) return;

    layer.clearLayers();
    map.setView([centerLat, centerLon], hospitals.length > 0 ? 10 : 11);

    // Current search center pin (never stored/exposed publicly to others)
    L.circleMarker([centerLat, centerLon], {
      radius: 9,
      color: "#1d4ed8",
      fillColor: "#3b82f6",
      fillOpacity: 0.9,
      weight: 3,
    })
      .bindPopup("<strong>Your Search Location</strong>")
      .addTo(layer);

    const bounds: L.LatLngTuple[] = [[centerLat, centerLon]];
    for (const h of hospitals) {
      const color = STATUS_COLORS[h.antivenom_status] || "#475569";
      bounds.push([h.latitude, h.longitude]);
      L.circleMarker([h.latitude, h.longitude], {
        radius: 10,
        color: "#ffffff",
        fillColor: color,
        fillOpacity: 0.95,
        weight: 2,
      })
        .bindPopup(
          `<div style="min-width:180px">
            <strong>${h.name}</strong><br/>
            <span>${h.distance_km} km (~${h.eta_minutes} min)</span><br/>
            <span>Status: <b>${h.antivenom_status.toUpperCase()}</b></span><br/>
            <a href="tel:${h.phone_emergency}">Call ${h.phone_emergency}</a>
          </div>`
        )
        .addTo(layer);
    }

    if (bounds.length > 1) {
      map.fitBounds(bounds, { padding: [30, 30], maxZoom: 12 });
    }
  }, [centerLat, centerLon, hospitals]);

  return (
    <div
      ref={containerRef}
      aria-label="Map of nearby hospitals and antivenom availability"
      className="w-full h-72 sm:h-96 rounded-xl border border-slate-300 overflow-hidden z-0"
    />
  );
}
