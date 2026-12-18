"use client";

import Link from "next/link";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { AlertCircle, CheckCircle2, ShieldCheck } from "lucide-react";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

function VerifyStockContent() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token") || "";
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [confirmed, setConfirmed] = useState<{
    hospital_name: string;
    reliability_score: number;
    fresh_valid_vials: number;
  } | null>(null);

  const handleConfirm = async () => {
    if (!token) {
      setError("Missing verification link token. Please sign in to the Hospital Portal instead.");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const resp = await fetch(
        `${API_BASE}/admin/stock/confirm-link?token=${encodeURIComponent(token)}`,
        { method: "POST" }
      );
      if (!resp.ok) {
        const body = await resp.json().catch(() => ({}));
        throw new Error(body.detail || "Verification link expired or invalid.");
      }
      setConfirmed(await resp.json());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not verify stock link.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-lg mx-auto p-6 bg-white rounded-2xl border border-slate-200 shadow-sm text-slate-900 space-y-4">
      <div className="flex items-center gap-2 font-extrabold text-xl">
        <ShieldCheck className="w-6 h-6 text-emerald-700" aria-hidden="true" />
        <h1>One-Tap Antivenom Stock Confirmation</h1>
      </div>
      <p className="text-xs text-slate-600">
        Hospital pharmacists &amp; duty officers: tap below to confirm current antivenom vial counts match your registry and refresh public hospital availability for the next 24 hours.
      </p>

      {!confirmed && (
        <button
          type="button"
          onClick={handleConfirm}
          disabled={loading}
          className="w-full min-h-[56px] rounded-xl bg-emerald-700 text-white font-extrabold text-base hover:bg-emerald-800 disabled:opacity-60"
        >
          {loading ? "Confirming..." : "Confirm Antivenom Stock Accurate Now"}
        </button>
      )}

      {error && (
        <div role="alert" className="p-3 rounded-lg bg-red-100 border border-red-300 text-red-950 text-xs font-bold flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {confirmed && (
        <div role="status" className="p-4 rounded-xl bg-emerald-50 border border-emerald-300 text-emerald-950 space-y-1.5 text-sm">
          <div className="font-extrabold flex items-center gap-1.5">
            <CheckCircle2 className="w-5 h-5" aria-hidden="true" />
            <span>Confirmed: {confirmed.hospital_name}</span>
          </div>
          <p className="text-xs">Fresh Valid Vials: <strong>{confirmed.fresh_valid_vials}</strong></p>
          <p className="text-xs">Updated Reliability Score: <strong>{Math.round(confirmed.reliability_score * 100)}%</strong></p>
        </div>
      )}

      <div className="pt-2 flex flex-wrap gap-3 text-xs font-bold">
        <Link href="/hospital-portal" className="underline text-blue-700">
          Open Full Hospital Portal
        </Link>
        <Link href="/" className="underline text-slate-700">
          Emergency Home
        </Link>
      </div>
    </div>
  );
}

export default function VerifyStockPage() {
  return (
    <Suspense fallback={<div className="max-w-lg mx-auto p-6 text-sm">Loading verification link...</div>}>
      <VerifyStockContent />
    </Suspense>
  );
}
