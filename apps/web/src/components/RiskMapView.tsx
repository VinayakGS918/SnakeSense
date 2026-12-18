"use client";

import { useEffect, useRef } from "react";
import L from "leaflet";

export interface RiskGeoFeature {
  type: "Feature";
  geometry: {
    type: "Polygon";
    coordinates: number[][][];
  };
  properties: {
    cell_id: string;
    district: string;
    month: number;
    centroid_lat: number;
    centroid_lon: number;
    predicted_incidents: number;
    uncertainty_low_95: number;
    uncertainty_high_95: number;
    risk_level: "low" | "moderate" | "high" | "very_high";
    reporting_coverage_score: number;
    coverage_tier: string;
    rainfall_mm: number;
    is_synthetic: boolean;
    real_outcomes_count?: number;
    data_coverage?: string;
  };
}

const RISK_FILL: Record<string, string> = {
  low: "#22c55e",
  moderate: "#eab308",
  high: "#f97316",
  very_high: "#dc2626",
};

export function RiskMapView({ features }: { features: RiskGeoFeature[] }) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current).setView([12.75, 77.05], 8);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 16,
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
    if (!features.length) return;

    const geoJsonLayer = L.geoJSON(features as unknown as GeoJSON.GeoJsonObject, {
      style: (feat) => {
        const level = feat?.properties?.risk_level || "low";
        const cov = Number(feat?.properties?.reporting_coverage_score ?? 0.7);
        return {
          color: "#1e293b",
          weight: 1.5,
          fillColor: RISK_FILL[level] || "#64748b",
          fillOpacity: Math.max(0.25, Math.min(0.75, cov * 0.75)),
        };
      },
      onEachFeature: (feat, lyr) => {
        const p = feat.properties;
        lyr.bindPopup(
          `<div style="min-width:200px">
            <strong>${p.district} (${p.cell_id})</strong><br/>
            <span>Predicted Risk: <b>${p.predicted_incidents}</b> / month (${p.risk_level})</span><br/>
            <span>95% Interval: ${p.uncertainty_low_95} – ${p.uncertainty_high_95}</span><br/>
            <span>Data Coverage: ${Math.round(p.reporting_coverage_score * 100)}%</span><br/>
            <span>Rainfall: ${p.rainfall_mm} mm</span>
          </div>`
        );
      },
    }).addTo(layer);

    try {
      map.fitBounds(geoJsonLayer.getBounds(), { padding: [20, 20] });
    } catch {
      // ignore invalid bounds
    }
  }, [features]);

  return (
    <div
      ref={containerRef}
      aria-label="Aggregated spatial snakebite risk map"
      className="w-full h-80 sm:h-[420px] rounded-xl border border-slate-300 overflow-hidden z-0"
    />
  );
}
