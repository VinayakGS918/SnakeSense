"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, Bell, CheckCircle2, Download, Info, Send, ShieldCheck } from "lucide-react";
import { useApp } from "@/components/AppContext";
import {
  approveHospitalOnboarding,
  createHospital,
  downloadGovernmentReport,
  fetchDemandPlan,
  fetchDpdpAuditLogs,
  fetchForecastMetrics,
  fetchGlobalExpiryAlerts,
  fetchHospitalAccountability,
  fetchIncomingIncidents,
  fetchPendingRescuers,
  listHospitals,
  proposeStockTransfer,
  sendSeasonalAlertBlast,
  sendVerificationPrompts,
  verifyRescuerEntry,
} from "@/lib/api";
import type { ExpiryAlert, Incident } from "@/lib/types";

export default function AdminPortalPage() {
  const { user, highContrast } = useApp();
  const [hospitals, setHospitals] = useState<
    Array<{
      id: string;
      name: string;
      district: string;
      state: string;
      is_24x7: boolean;
      phone_emergency: string;
      last_confirmed_at: string | null;
    }>
  >([]);
  const [alerts, setAlerts] = useState<ExpiryAlert[]>([]);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [demandPlan, setDemandPlan] = useState<Awaited<ReturnType<typeof fetchDemandPlan>> | null>(null);
  const [forecastMetrics, setForecastMetrics] = useState<Awaited<ReturnType<typeof fetchForecastMetrics>> | null>(null);
  const [accountability, setAccountability] = useState<Awaited<ReturnType<typeof fetchHospitalAccountability>> | null>(null);
  const [pendingRescuers, setPendingRescuers] = useState<Awaited<ReturnType<typeof fetchPendingRescuers>>>([]);
  const [auditLogs, setAuditLogs] = useState<Awaited<ReturnType<typeof fetchDpdpAuditLogs>>>([]);
  const [blastDistrict, setBlastDistrict] = useState("Ramanagara");
  const [blastMessage, setBlastMessage] = useState("Pre-monsoon snake safety alert: carry a torch at night and sleep under tucked bed nets.");

  // New hospital form
  const [name, setName] = useState("");
  const [district, setDistrict] = useState("Tumakuru");
  const [address, setAddress] = useState("");
  const [lat, setLat] = useState(13.3392);
  const [lon, setLon] = useState(77.114);
  const [phonePrimary, setPhonePrimary] = useState("+918162278000");
  const [notice, setNotice] = useState("");

  const loadAdmin = async () => {
    const [h, a, inc, dp, fm, acc, pr, logs] = await Promise.all([
      listHospitals(),
      fetchGlobalExpiryAlerts(),
      fetchIncomingIncidents(),
      fetchDemandPlan(),
      fetchForecastMetrics(),
      fetchHospitalAccountability(),
      fetchPendingRescuers(),
      fetchDpdpAuditLogs().catch(() => []),
    ]);
    setHospitals(h);
    setAlerts(a);
    setIncidents(inc);
    setDemandPlan(dp);
    setForecastMetrics(fm);
    setAccountability(acc);
    setPendingRescuers(pr);
    setAuditLogs(logs);
  };

  useEffect(() => {
    if (user?.role === "admin") {
      loadAdmin();
    }
  }, [user]);

  if (!user || user.role !== "admin") {
    return (
      <div className="p-6 bg-white rounded-xl border border-slate-200 text-slate-900">
        <h1 className="text-xl font-bold">Admin Portal</h1>
        <p className="text-sm text-slate-600 mt-1">Admin role required.</p>
      </div>
    );
  }

  const handleAddHospital = async (e: React.FormEvent) => {
    e.preventDefault();
    await createHospital({
      name,
      district,
      state: "Karnataka",
      address,
      latitude: lat,
      longitude: lon,
      services: ["emergency", "antivenom_polyvalent"],
      is_24x7: true,
      phone_primary: phonePrimary,
      phone_emergency: "108",
    });
    setName("");
    setAddress("");
    setNotice("Hospital registered.");
    await loadAdmin();
  };

  const handleSendVerificationLoop = async () => {
    const res = await sendVerificationPrompts();
    setNotice(`Sent ${res.prompts_sent} stale-stock SMS verification prompts.`);
    await loadAdmin();
  };

  const handleProposeTransfer = async (r: NonNullable<typeof demandPlan>["redistribution_suggestions"][number]) => {
    await proposeStockTransfer({
      from_hospital_id: r.from_hospital_id,
      to_hospital_id: r.to_hospital_id,
      suggested_vials: r.suggested_vials,
      reason: r.reason,
    });
    setNotice(`Transfer proposal (${r.suggested_vials} vials: ${r.from_hospital_name} -> ${r.to_hospital_name}) logged and coordinator SMS sent.`);
  };

  const handleSendBlast = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await sendSeasonalAlertBlast({ district: blastDistrict, message: blastMessage });
    setNotice(`Seasonal prevention SMS dispatched to ${res.delivered}/${res.matched_subscribers} opted-in subscriber(s) in ${res.district}.`);
  };

  return (
    <div className="space-y-6 text-slate-900">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-extrabold">Admin Coordination &amp; Demand Planning Console</h1>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => downloadGovernmentReport("csv")}
            className="min-h-[44px] inline-flex items-center gap-1.5 px-3.5 rounded-lg bg-slate-900 text-white font-bold text-xs hover:bg-slate-800"
          >
            <Download className="w-4 h-4" aria-hidden="true" />
            <span>Export District CSV (No PII)</span>
          </button>
          <button
            type="button"
            onClick={() => downloadGovernmentReport("pdf")}
            className="min-h-[44px] inline-flex items-center gap-1.5 px-3.5 rounded-lg bg-red-700 text-white font-bold text-xs hover:bg-red-800"
          >
            <Download className="w-4 h-4" aria-hidden="true" />
            <span>Export Gov PDF (No PII)</span>
          </button>
        </div>
      </div>
      {notice && <div className="p-3 rounded bg-emerald-100 text-emerald-950 text-xs font-bold">{notice}</div>}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="p-4 rounded-xl bg-white border border-slate-200">
          <div className="text-xs text-slate-500">Registered Hospitals</div>
          <div className="text-2xl font-extrabold">{hospitals.length}</div>
        </div>
        <div className="p-4 rounded-xl bg-white border border-slate-200">
          <div className="text-xs text-slate-500">Global Expiry Alerts</div>
          <div className="text-2xl font-extrabold text-amber-700">{alerts.length}</div>
        </div>
        <div className="p-4 rounded-xl bg-white border border-slate-200">
          <div className="text-xs text-slate-500">Active / Logged Incidents</div>
          <div className="text-2xl font-extrabold text-red-700">{incidents.length}</div>
        </div>
      </div>

      {/* Phase 4: Demand Forecasting & Reorder Planning */}
      {demandPlan && (
        <section className="bg-white rounded-xl border border-slate-200 p-4 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-bold text-base">
              Antivenom Demand Forecast &amp; Reorder Planning (Selected Model: {demandPlan.selected_model})
            </h2>
            <span className="px-2.5 py-1 rounded bg-amber-100 text-amber-950 text-[11px] font-bold">
              SYNTHETIC DATA PLANNING AID
            </span>
          </div>

          <div role="note" className="p-3 rounded-lg bg-blue-50 border border-blue-200 text-blue-950 text-xs flex items-start gap-2">
            <Info className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
            <span>{demandPlan.planning_disclaimer}</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200">
                <tr>
                  <th className="p-2.5">Hospital</th>
                  <th className="p-2.5">Current Valid</th>
                  <th className="p-2.5">Expiring (&le;45d)</th>
                  <th className="p-2.5">Forecast (95% PI)</th>
                  <th className="p-2.5">Safety Stock</th>
                  <th className="p-2.5">Suggested Reorder</th>
                </tr>
              </thead>
              <tbody>
                {demandPlan.hospital_plans.map((p) => (
                  <tr key={p.hospital_id} className="border-b border-slate-100">
                    <td className="p-2.5 font-semibold">{p.hospital_name}</td>
                    <td className="p-2.5">{p.current_valid_vials}</td>
                    <td className="p-2.5">{p.expiring_within_45d_vials}</td>
                    <td className="p-2.5">
                      <strong>{p.predicted_vials}</strong> ({p.prediction_interval_95[0]}–{p.prediction_interval_95[1]})
                    </td>
                    <td className="p-2.5">{p.recommended_safety_stock_vials}</td>
                    <td className="p-2.5 font-bold text-red-700">
                      {p.suggested_reorder_vials > 0 ? `+${p.suggested_reorder_vials} vials` : "Sufficient"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {demandPlan.pre_monsoon_surge_alerts && demandPlan.pre_monsoon_surge_alerts.length > 0 && (
            <div className="p-3 rounded-lg bg-red-50 border border-red-300 space-y-1">
              <div className="flex items-center gap-1.5 font-extrabold text-xs text-red-950 uppercase">
                <AlertTriangle className="w-4 h-4" aria-hidden="true" />
                <span>Pre-Monsoon Readiness &amp; Surge Buffer Alerts</span>
              </div>
              {demandPlan.pre_monsoon_surge_alerts.map((s) => (
                <div key={s.hospital_id} className="text-xs text-red-900">
                  <strong>{s.hospital_name}</strong> ({s.district}): {s.current_valid_vials} vials on hand vs{" "}
                  {s.safety_buffer_vials} safety buffer — {s.alert}
                </div>
              ))}
            </div>
          )}

          {demandPlan.redistribution_suggestions.length > 0 && (
            <div className="space-y-2">
              <h3 className="font-bold text-xs uppercase text-slate-700">
                Expiry-Aware Redistribution Proposals (Human Approval Required)
              </h3>
              {demandPlan.redistribution_suggestions.map((r, idx) => (
                <div key={idx} className="p-2.5 rounded bg-amber-50 border border-amber-200 text-xs flex flex-wrap items-center justify-between gap-2">
                  <span>
                    Transfer <strong>{r.suggested_vials} vials</strong> from{" "}
                    <strong>{r.from_hospital_name}</strong> &rarr; <strong>{r.to_hospital_name}</strong> (
                    {r.distance_km} km) — <em>{r.reason}</em>
                  </span>
                  <button
                    type="button"
                    onClick={() => handleProposeTransfer(r)}
                    className="px-3 py-1.5 rounded bg-slate-900 text-white font-bold text-[11px] hover:bg-slate-800"
                  >
                    Send Transfer Proposal
                  </button>
                </div>
              ))}
            </div>
          )}

          {forecastMetrics && (
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-2 border-t border-slate-200 text-xs">
              {Object.entries(forecastMetrics.models).map(([mName, m]) => (
                <div key={mName} className="p-2.5 rounded bg-slate-50 border border-slate-200">
                  <div className="font-bold">{mName}</div>
                  <div>
                    WAPE: {(m.wape * 100).toFixed(1)}% | MAPE: {(m.mape * 100).toFixed(1)}% | MAE: {m.mae}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      <section className="bg-white rounded-xl border border-slate-200 p-4 space-y-2">
        <h2 className="font-bold text-sm">Global Expiry Alerts</h2>
        {alerts.map((a) => (
          <div key={a.stock_id} className="text-xs p-2 rounded bg-amber-50 border border-amber-200">
            <strong>{a.hospital_name}</strong> — Batch {a.batch_no} ({a.quantity} vials) |{" "}
            <strong className="uppercase">{a.severity}</strong> ({a.expiry_date})
          </div>
        ))}
      </section>

      <section className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
        <h2 className="font-bold text-sm">Register New Hospital</h2>
        <form onSubmit={handleAddHospital} className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <input
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Hospital Name"
            className="rounded border border-slate-300 px-3 py-2 text-xs"
          />
          <input
            type="text"
            required
            value={district}
            onChange={(e) => setDistrict(e.target.value)}
            placeholder="District"
            className="rounded border border-slate-300 px-3 py-2 text-xs"
          />
          <input
            type="text"
            required
            value={address}
            onChange={(e) => setAddress(e.target.value)}
            placeholder="Address"
            className="rounded border border-slate-300 px-3 py-2 text-xs"
          />
          <input
            type="number"
            step="0.0001"
            value={lat}
            onChange={(e) => setLat(Number(e.target.value))}
            className="rounded border border-slate-300 px-3 py-2 text-xs"
          />
          <input
            type="number"
            step="0.0001"
            value={lon}
            onChange={(e) => setLon(Number(e.target.value))}
            className="rounded border border-slate-300 px-3 py-2 text-xs"
          />
          <input
            type="text"
            required
            value={phonePrimary}
            onChange={(e) => setPhonePrimary(e.target.value)}
            placeholder="Phone"
            className="rounded border border-slate-300 px-3 py-2 text-xs"
          />
          <button
            type="submit"
            className="sm:col-span-3 py-2 rounded bg-slate-900 text-white font-bold text-xs hover:bg-slate-800"
          >
            Add Hospital
          </button>
        </form>
      </section>

      {/* Phase C: Accountability, Onboarding Approval, Verified Rescuers & Seasonal Alerts */}
      {accountability && (
        <section className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-bold text-base">Hospital Accountability, Onboarding Approval &amp; 24h Verification Loop</h2>
              <p className="text-xs text-slate-500">
                Unverified (&gt;{accountability.freshness_threshold_hours}h) hospitals are prompted via SMS; pending/demo records are hidden from public ranking.
              </p>
            </div>
            <button
              type="button"
              onClick={handleSendVerificationLoop}
              className="min-h-[44px] inline-flex items-center gap-1.5 px-4 rounded-lg bg-amber-600 text-white font-bold text-xs hover:bg-amber-700"
            >
              <Send className="w-4 h-4" aria-hidden="true" />
              <span>Send 24h Verification Prompts</span>
            </button>
          </div>

          {accountability.duplicate_warnings.length > 0 && (
            <div className="p-2.5 rounded bg-amber-50 border border-amber-300 text-xs text-amber-950 space-y-0.5">
              {accountability.duplicate_warnings.map((w, i) => (
                <div key={i}>{w}</div>
              ))}
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200">
                <tr>
                  <th className="p-2">Hospital</th>
                  <th className="p-2">District</th>
                  <th className="p-2">Status</th>
                  <th className="p-2">&gt;24h Stale</th>
                  <th className="p-2">Reliability</th>
                  <th className="p-2">Actions</th>
                </tr>
              </thead>
              <tbody>
                {accountability.hospitals.map((h) => (
                  <tr key={h.id} className="border-b border-slate-100">
                    <td className="p-2 font-semibold">{h.name}</td>
                    <td className="p-2">{h.district}</td>
                    <td className="p-2 uppercase font-bold">
                      {h.approval_status}
                      {h.is_demo_record ? " (DEMO HIDDEN)" : ""}
                    </td>
                    <td className="p-2">
                      {h.is_stale_over_24h ? (
                        <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-900 font-bold">STALE</span>
                      ) : (
                        <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-900 font-bold">FRESH</span>
                      )}
                    </td>
                    <td className="p-2 font-mono font-bold">{Math.round(h.reliability_score * 100)}%</td>
                    <td className="p-2 flex flex-wrap gap-1">
                      <button
                        type="button"
                        onClick={async () => {
                          await approveHospitalOnboarding(h.id, "approved", false);
                          await loadAdmin();
                        }}
                        className="px-2 py-1 rounded bg-emerald-700 text-white font-bold"
                      >
                        Approve
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          await approveHospitalOnboarding(h.id, h.approval_status as "approved" | "pending" | "rejected", !h.is_demo_record);
                          await loadAdmin();
                        }}
                        className="px-2 py-1 rounded border border-slate-300 font-bold"
                      >
                        {h.is_demo_record ? "Unhide Demo" : "Mark Demo"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {pendingRescuers.length > 0 && (
        <section className="bg-white rounded-xl border border-slate-200 p-4 space-y-2">
          <h2 className="font-bold text-sm">Pending Wildlife Rescuers Awaiting Verification</h2>
          {pendingRescuers.map((r) => (
            <div key={r.id} className="p-2.5 rounded border border-slate-200 flex items-center justify-between text-xs">
              <span>
                <strong>{r.full_name}</strong> ({r.district}) — {r.organization} | {r.phone}
              </span>
              <button
                type="button"
                onClick={async () => {
                  await verifyRescuerEntry(r.id, true);
                  setNotice(`Verified rescuer ${r.full_name}`);
                  await loadAdmin();
                }}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-emerald-700 text-white font-bold"
              >
                <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Verify</span>
              </button>
            </div>
          ))}
        </section>
      )}

      <section className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
        <div className="flex items-center gap-2 font-bold text-sm">
          <Bell className="w-4 h-4 text-blue-700" aria-hidden="true" />
          <span>Send High-Risk Seasonal SMS Prevention Alert (Opt-In Subscribers Only)</span>
        </div>
        <form onSubmit={handleSendBlast} className="grid grid-cols-1 sm:grid-cols-4 gap-3">
          <input
            type="text"
            value={blastDistrict}
            onChange={(e) => setBlastDistrict(e.target.value)}
            placeholder="District"
            className="rounded border border-slate-300 px-3 py-2 text-xs"
          />
          <input
            type="text"
            value={blastMessage}
            onChange={(e) => setBlastMessage(e.target.value)}
            placeholder="Alert message"
            className="sm:col-span-2 rounded border border-slate-300 px-3 py-2 text-xs"
          />
          <button type="submit" className="px-4 py-2 rounded bg-blue-700 text-white font-bold text-xs hover:bg-blue-800">
            Dispatch Seasonal SMS
          </button>
        </form>
      </section>

      {/* DPDP Privacy & Governance Audit Log */}
      <section className={`rounded-xl border p-4 space-y-2 ${highContrast ? "bg-zinc-900 border-yellow-400 text-yellow-100" : "bg-white border-slate-200 text-slate-900"}`}>
        <div className="flex items-center gap-2 font-bold text-sm">
          <ShieldCheck className="w-4 h-4 text-emerald-700" aria-hidden="true" />
          <span>DPDP Privacy &amp; Governance Audit Log ({auditLogs.length} recent events)</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-900 border-b border-slate-200">
              <tr>
                <th className="p-2">Timestamp</th>
                <th className="p-2">Action</th>
                <th className="p-2">Resource</th>
                <th className="p-2">Details (Zero PII)</th>
              </tr>
            </thead>
            <tbody>
              {auditLogs.slice(0, 20).map((lg) => (
                <tr key={lg.id} className="border-b border-slate-100">
                  <td className="p-2 font-mono text-[11px]">{new Date(lg.created_at).toLocaleString()}</td>
                  <td className="p-2 font-bold">{lg.action}</td>
                  <td className="p-2">{lg.resource_type}</td>
                  <td className="p-2 font-mono text-[11px]">{JSON.stringify(lg.details)}</td>
                </tr>
              ))}
              {auditLogs.length === 0 && (
                <tr>
                  <td colSpan={4} className="p-3 text-slate-500">
                    No DPDP audit entries logged yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
