"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AlertTriangle, Camera, FlaskConical, HelpCircle, Hospital, ShieldAlert } from "lucide-react";
import { useApp } from "@/components/AppContext";
import { identifySnakePhoto } from "@/lib/api";
import type { SnakeIdentifyResponse } from "@/lib/types";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

const MANDATORY_SAFETY_BANNER =
  "Do not wait for identification. Go to the hospital now. This result must not be used to choose treatment.";

interface SampleSnakeItem {
  species_id: string;
  common_name: string;
  scientific_name: string;
  venom_status: string;
  license?: string;
  observation_id?: string;
  file: string;
}

interface IdentifyMetrics {
  num_samples?: number;
  top1_accuracy?: number;
  top3_accuracy?: number;
  macro_f1?: number;
  ece_calibrated?: number;
  trained_on_synthetic_data?: boolean;
  per_species?: Record<string, { precision: number; recall: number; f1: number; support: number }>;
}

export default function OptionalIdentifyPage() {
  const { lang, highContrast } = useApp();
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [expectedLabel, setExpectedLabel] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<SnakeIdentifyResponse | null>(null);
  const [samples, setSamples] = useState<SampleSnakeItem[]>([]);
  const [metrics, setMetrics] = useState<IdentifyMetrics | null>(null);

  useEffect(() => {
    fetch("/sample_snakes/manifest.json")
      .then((r) => (r.ok ? r.json() : []))
      .then((data) => setSamples(Array.isArray(data) ? data : []))
      .catch(() => setSamples([]));

    fetch(`${API_BASE}/identify/metrics`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => setMetrics(data))
      .catch(() => setMetrics(null));
  }, []);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = e.target.files?.[0] || null;
    setFile(selected);
    setExpectedLabel("");
    setResult(null);
    setError("");
    if (selected) {
      setPreviewUrl(URL.createObjectURL(selected));
    } else {
      setPreviewUrl(null);
    }
  };

  const handleRunSample = async (item: SampleSnakeItem) => {
    setLoading(true);
    setError("");
    setExpectedLabel(`${item.common_name} (${item.scientific_name})`);
    setPreviewUrl(item.file);
    try {
      const imgResp = await fetch(item.file);
      const blob = await imgResp.blob();
      const mime = item.file.endsWith(".jpg") ? "image/jpeg" : "image/png";
      const sampleFile = new File([blob], `${item.species_id}.${mime === "image/jpeg" ? "jpg" : "png"}`, { type: mime });
      setFile(sampleFile);
      const res = await identifySnakePhoto(sampleFile, lang);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not run sample identification.");
    } finally {
      setLoading(false);
    }
  };

  const handleIdentify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setLoading(true);
    setError("");
    try {
      const res = await identifySnakePhoto(file, lang);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not run optional identification.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Fixed Mandatory Safety Banner */}
      <div
        role="alert"
        className="p-4 rounded-xl bg-red-700 text-white border-2 border-red-900 flex items-start gap-3 shadow-sm"
      >
        <ShieldAlert className="w-6 h-6 shrink-0 mt-0.5" aria-hidden="true" />
        <div className="space-y-1">
          <div className="font-extrabold text-sm sm:text-base">{MANDATORY_SAFETY_BANNER}</div>
          <p className="text-xs text-red-100">
            Never attempt to catch, approach, or photograph a live snake if doing so risks another bite or delays transport.
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold">Optional Snake Photo Identification</h1>
          <p className={`text-xs mt-1 ${highContrast ? "text-yellow-200" : "text-slate-600"}`}>
            Optional informational aid only across 28 Indian snake species. Completely separate from hospital selection and clinical treatment.
          </p>
        </div>
        <Link
          href="/"
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-slate-900 text-white font-bold text-sm hover:bg-slate-800"
        >
          <Hospital className="w-4 h-4" aria-hidden="true" />
          <span>Go to Emergency Hospital Finder</span>
        </Link>
      </div>

      <form
        onSubmit={handleIdentify}
        className={`rounded-xl p-5 border space-y-4 ${
          highContrast ? "bg-zinc-900 border-yellow-400" : "bg-white border-slate-200 shadow-sm text-slate-900"
        }`}
      >
        <label htmlFor="snake-photo-input" className="block text-sm font-bold">
          Upload an existing photo (only if already safely taken)
        </label>
        <input
          id="snake-photo-input"
          type="file"
          accept="image/*"
          onChange={handleFileChange}
          className="block w-full text-sm file:mr-4 file:py-2 file:px-4 file:rounded-md file:border-0 file:font-semibold file:bg-slate-100 file:text-slate-900 hover:file:bg-slate-200"
        />

        {previewUrl && (
          <div className="flex flex-wrap items-center gap-4">
            <img
              src={previewUrl}
              alt="Uploaded snake preview"
              className="max-h-48 rounded-lg border border-slate-200 object-contain"
            />
            {expectedLabel && (
              <div className="text-xs text-slate-600">
                <span className="font-bold text-slate-900">Selected Test Photo:</span>{" "}
                {expectedLabel}
              </div>
            )}
          </div>
        )}

        <button
          type="submit"
          disabled={!file || loading}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-blue-700 text-white font-bold text-sm hover:bg-blue-800 disabled:opacity-50"
        >
          <Camera className="w-4 h-4" aria-hidden="true" />
          <span>{loading ? "Analyzing photo..." : "Identify Photo (Optional)"}</span>
        </button>

        {error && (
          <div role="alert" className="p-3 rounded bg-red-100 text-red-900 text-xs font-medium">
            {error}
          </div>
        )}
      </form>

      {/* Identification Result */}
      {result && (
        <section
          aria-live="polite"
          className="rounded-xl p-5 bg-white border border-slate-200 shadow-sm space-y-4 text-slate-900"
        >
          {/* Required Fixed Safety Banner ALWAYS shown with results */}
          <div
            role="alert"
            className="p-3 rounded-lg bg-red-50 border-2 border-red-600 text-red-950 font-extrabold text-sm flex items-start gap-2"
          >
            <AlertTriangle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
            <span>{result.safety_banner}</span>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              {result.is_uncertain ? (
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-md bg-amber-100 text-amber-950 border border-amber-300 text-xs font-extrabold uppercase">
                  <HelpCircle className="w-4 h-4" aria-hidden="true" />
                  <span>Outcome: {result.outcome_status} (Low Confidence)</span>
                </span>
              ) : (
                <span className="px-3 py-1 rounded-md bg-blue-100 text-blue-950 text-xs font-extrabold uppercase">
                  Top-3 Calibrated Candidates
                </span>
              )}
              {result.trained_on_synthetic_data ? (
                <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-950 text-[11px] font-bold">
                  SYNTHETIC DEMO WEIGHTS
                </span>
              ) : (
                <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-950 text-[11px] font-bold">
                  TRAINED ON REAL SNAKE PHOTOS (28 SPECIES)
                </span>
              )}
            </div>
            <span className="text-xs text-slate-500">
              Model: {result.model_version} (T={result.temperature_used}, Abstain &lt;{" "}
              {Math.round(result.abstain_threshold * 100)}%)
            </span>
          </div>

          {result.is_uncertain && (
            <p className="text-xs text-amber-900 bg-amber-50 p-3 rounded border border-amber-200">
              Confidence is below the safety threshold ({Math.round(result.abstain_threshold * 100)}%). Treat this photo as{" "}
              <strong>uncertain / unknown</strong> and proceed directly to hospital care.
            </p>
          )}

          {result.clinical_symptom_notice && (
            <div className="p-3 rounded-lg bg-blue-50 border border-blue-200 text-blue-950 text-xs font-semibold">
              {result.clinical_symptom_notice}
            </div>
          )}

          {result.lookalike_warnings && result.lookalike_warnings.length > 0 && (
            <div className="p-3 rounded-lg bg-amber-50 border border-amber-300 text-amber-950 text-xs space-y-1">
              <div className="font-bold">Visual Lookalike Safety Warning</div>
              <ul className="list-disc list-inside space-y-0.5">
                {result.lookalike_warnings.map((w, idx) => (
                  <li key={idx}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="space-y-2.5">
            {result.top_predictions.map((pred) => {
              const pct = Math.round(pred.calibrated_confidence * 100);
              return (
                <div key={pred.species_id} className="p-3 rounded-lg border border-slate-200 space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-bold text-sm">
                        #{pred.rank} {pred.common_name}
                      </span>{" "}
                      <span className="text-xs italic text-slate-600">({pred.scientific_name})</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span
                        className={`px-2 py-0.5 rounded text-[11px] font-bold uppercase ${
                          pred.venom_status === "venomous"
                            ? "bg-red-100 text-red-900"
                            : pred.venom_status === "mildly_venomous"
                              ? "bg-amber-100 text-amber-900"
                              : "bg-slate-100 text-slate-800"
                        }`}
                      >
                        {pred.venom_status.replace("_", " ")}
                      </span>
                      <span className="font-extrabold text-sm">{pct}%</span>
                    </div>
                  </div>
                  <div className="w-full h-2 rounded-full bg-slate-100 overflow-hidden">
                    <div
                      className="h-full bg-blue-600"
                      style={{ width: `${Math.max(2, pct)}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>

          <p className="text-xs text-slate-600 border-t border-slate-200 pt-2">
            {result.treatment_disclaimer}
          </p>
        </section>
      )}

      {/* Synthetic Test Suite for Accuracy Verification */}
      {samples.length > 0 && (
        <section className="rounded-xl p-5 bg-white border border-slate-200 shadow-sm space-y-3 text-slate-900">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-bold text-sm flex items-center gap-2">
              <FlaskConical className="w-4 h-4 text-blue-700" aria-hidden="true" />
              <span>Test All 28 Indian Snake Species &amp; Abstention (Real Held-Out Photos)</span>
            </h2>
            {metrics?.top1_accuracy !== undefined && (
              <span className="text-xs font-semibold text-slate-600">
                Held-out Real Test (n={metrics.num_samples || 321}): Top-1 {(metrics.top1_accuracy * 100).toFixed(1)}% | Top-3{" "}
                {((metrics.top3_accuracy || 0) * 100).toFixed(1)}% | Macro-F1{" "}
                {((metrics.macro_f1 || 0) * 100).toFixed(1)}% | ECE{" "}
                {(metrics.ece_calibrated || 0).toFixed(3)}
              </span>
            )}
          </div>
          <p className="text-xs text-slate-600">
            Click any held-out test photograph below (Creative Commons research-grade observations from iNaturalist) or upload your own photo above:
          </p>
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2">
            {samples.map((s) => (
              <button
                key={s.species_id}
                type="button"
                onClick={() => handleRunSample(s)}
                className="p-2 rounded-lg border border-slate-200 hover:bg-slate-50 text-left flex items-center gap-2"
              >
                <img
                  src={s.file}
                  alt={s.common_name}
                  className="w-10 h-10 rounded object-cover border border-slate-200 shrink-0"
                />
                <div className="min-w-0">
                  <div className="text-xs font-bold truncate">{s.common_name}</div>
                  <div className="text-[10px] text-slate-500 truncate">{s.venom_status.replace("_", " ")}</div>
                </div>
              </button>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
