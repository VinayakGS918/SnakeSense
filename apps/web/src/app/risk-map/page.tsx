"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Bell, Info } from "lucide-react";
import type { RiskGeoFeature } from "@/components/RiskMapView";

const RiskMapView = dynamic(
  () => import("@/components/RiskMapView").then((mod) => mod.RiskMapView),
  { ssr: false }
);

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

const MONTHS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

interface RiskMetricsResponse {
  evaluation_scheme: string;
  is_synthetic: boolean;
  selected_model: string;
  models: Record<string, { mae: number; rmse: number; calibration_pred_to_obs_ratio: number }>;
  by_region: Record<
    string,
    {
      samples: number;
      mean_observed: number;
      glm_mae: number;
      gbm_mae: number;
      coverage_score_mean: number;
    }
  >;
}

export default function RiskMapPage() {
  const [month, setMonth] = useState<number>(7);
  const [features, setFeatures] = useState<RiskGeoFeature[]>([]);
  const [notice, setNotice] = useState<string>("");
  const [metrics, setMetrics] = useState<RiskMetricsResponse | null>(null);

  useEffect(() => {
    fetch(`${API_BASE}/risk-map?month=${month}`)
      .then((r) => r.json())
      .then((data) => {
        setFeatures(data.features || []);
        setNotice(data.synthetic_notice || "");
      })
      .catch(() => setFeatures([]));
  }, [month]);

  useEffect(() => {
    fetch(`${API_BASE}/risk-map/metrics`)
      .then((r) => r.json())
      .then((data) => setMetrics(data))
      .catch(() => null);
  }, []);

  return (
    <div className="space-y-6 text-slate-900">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold">Aggregated Seasonal Snakebite Risk Map</h1>
          <p className="text-xs text-slate-600">
            Displays aggregated spatial grid cells only. Individual victim locations are never exposed.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Link
            href="/community#seasonal-alerts-heading"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-md bg-blue-700 text-white text-xs font-bold hover:bg-blue-800"
          >
            <Bell className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Subscribe Monsoon Alerts</span>
          </Link>
          <label htmlFor="risk-month" className="text-xs font-bold">
            Month:
          </label>
          <select
            id="risk-month"
            value={month}
            onChange={(e) => setMonth(Number(e.target.value))}
            className="rounded-md border border-slate-300 px-3 py-2 text-sm bg-white font-semibold"
          >
            {MONTHS.map((mName, idx) => (
              <option key={mName} value={idx + 1}>
                {mName}
              </option>
            ))}
          </select>
        </div>
      </div>

      {notice && (
        <div role="note" className="p-3 rounded-lg bg-amber-50 border border-amber-300 text-amber-950 text-xs flex items-start gap-2">
          <Info className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>
            <strong>Synthetic Data Notice:</strong> {notice}
          </span>
        </div>
      )}

      <RiskMapView features={features} />

      {/* Cell Table showing Coverage & Uncertainty */}
      <section className="bg-white rounded-xl border border-slate-200 overflow-x-auto">
        <div className="p-4 border-b border-slate-200 font-bold text-sm">
          Grid Cell Risk, Data Coverage &amp; 95% Uncertainty ({MONTHS[month - 1]})
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 border-b border-slate-200">
            <tr>
              <th className="p-3">Cell</th>
              <th className="p-3">District</th>
              <th className="p-3">Predicted / mo</th>
              <th className="p-3">95% Interval</th>
              <th className="p-3">Risk Level</th>
              <th className="p-3">Reporting Coverage</th>
            </tr>
          </thead>
          <tbody>
            {features.map((f) => (
              <tr key={f.properties.cell_id} className="border-b border-slate-100">
                <td className="p-3 font-mono font-bold">{f.properties.cell_id}</td>
                <td className="p-3">{f.properties.district}</td>
                <td className="p-3 font-bold">{f.properties.predicted_incidents}</td>
                <td className="p-3">
                  {f.properties.uncertainty_low_95} – {f.properties.uncertainty_high_95}
                </td>
                <td className="p-3 uppercase font-bold">{f.properties.risk_level.replace("_", " ")}</td>
                <td className="p-3">
                  {Math.round(f.properties.reporting_coverage_score * 100)}% ({f.properties.coverage_tier.replace(/_/g, " ")})
                  {typeof f.properties.real_outcomes_count === "number" && f.properties.real_outcomes_count > 0 && (
                    <span className="ml-1.5 px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-900 font-bold text-[10px]">
                      +{f.properties.real_outcomes_count} real
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {metrics && (
        <section className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
          <h2 className="font-bold text-sm">
            Model Validation Comparison ({metrics.evaluation_scheme} | Selected: {metrics.selected_model})
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            {Object.entries(metrics.models).map(([name, m]) => (
              <div key={name} className="p-3 rounded-lg border border-slate-200 bg-slate-50">
                <div className="font-bold">{name}</div>
                <div>MAE: {m.mae} | RMSE: {m.rmse} | Pred/Obs Ratio: {m.calibration_pred_to_obs_ratio}</div>
              </div>
            ))}
          </div>
          <div className="text-xs space-y-1">
            <div className="font-bold mt-2">Error &amp; Coverage by District</div>
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2">
              {Object.entries(metrics.by_region).map(([dist, r]) => (
                <div key={dist} className="p-2 rounded border border-slate-200">
                  <strong>{dist}</strong>: GLM MAE {r.glm_mae} vs GBM MAE {r.gbm_mae} (Coverage{" "}
                  {Math.round(r.coverage_score_mean * 100)}%)
                </div>
              ))}
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
