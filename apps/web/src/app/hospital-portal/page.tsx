"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Plus, RefreshCw } from "lucide-react";
import { useApp } from "@/components/AppContext";
import {
  addStockBatch,
  fetchHospitalStock,
  fetchIncomingIncidents,
  listHospitals,
  recordCaseOutcome,
  submitHospitalOnboarding,
  updateHospitalReadiness,
  updateIncidentStatus,
  updateStockBatch,
  verifyHospitalStockNow,
} from "@/lib/api";
import type { HospitalStockDashboard, Incident } from "@/lib/types";

export default function HospitalPortalPage() {
  const { user } = useApp();
  const [selectedHospitalId, setSelectedHospitalId] = useState<string>("");
  const [hospitals, setHospitals] = useState<Array<{ id: string; name: string }>>([]);
  const [dashboard, setDashboard] = useState<HospitalStockDashboard | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [error, setError] = useState<string>("");
  const [notice, setNotice] = useState<string>("");

  // Add batch form state
  const [product, setProduct] = useState("Polyvalent Anti-Snake Venom (ASV) - Lyophilized");
  const [batchNo, setBatchNo] = useState("");
  const [expiryDate, setExpiryDate] = useState("");
  const [quantity, setQuantity] = useState(10);

  // Live readiness controls
  const [icuBeds, setIcuBeds] = useState(4);
  const [ventilators, setVentilators] = useState(2);
  const [bloodBankReady, setBloodBankReady] = useState(true);
  const [physicianOnDuty, setPhysicianOnDuty] = useState(true);

  // Batch QR / Barcode quick-lookup filter & anonymized outcome form
  const [batchLookup, setBatchLookup] = useState("");
  const [barcodeScanInput, setBarcodeScanInput] = useState("");
  const [outcomeIncId, setOutcomeIncId] = useState<string | null>(null);
  const [outcomeDelay, setOutcomeDelay] = useState("30");
  const [outcomeStatus, setOutcomeStatus] = useState<"recovered" | "referred" | "deceased" | "unknown">("recovered");
  const [outcomeAsvReaction, setOutcomeAsvReaction] = useState(false);
  const [outcomeVialsUsed, setOutcomeVialsUsed] = useState("10");

  // Facility self-onboarding form (held pending until Admin approves)
  const [onbName, setOnbName] = useState("");
  const [onbDistrict, setOnbDistrict] = useState("Ramanagara");
  const [onbAddress, setOnbAddress] = useState("");
  const [onbPhone, setOnbPhone] = useState("+918027271199");

  useEffect(() => {
    if (!user) return;
    if (user.role === "hospital_staff" && user.hospital_id) {
      setSelectedHospitalId(user.hospital_id);
    } else if (user.role === "admin") {
      listHospitals().then((list) => {
        setHospitals(list);
        if (list.length > 0 && !selectedHospitalId) {
          setSelectedHospitalId(list[0].id);
        }
      });
    }
  }, [user]);

  const loadPortalData = async (hospId: string) => {
    if (!hospId) return;
    setError("");
    try {
      const [stockRes, incRes] = await Promise.all([
        fetchHospitalStock(hospId),
        fetchIncomingIncidents(hospId),
      ]);
      setDashboard(stockRes);
      setIncidents(incRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load hospital portal");
    }
  };

  useEffect(() => {
    if (selectedHospitalId) {
      loadPortalData(selectedHospitalId);
    }
  }, [selectedHospitalId]);

  if (!user || (user.role !== "hospital_staff" && user.role !== "admin")) {
    return (
      <div className="p-6 bg-white rounded-xl border border-slate-200 text-slate-900">
        <h1 className="text-xl font-bold">Hospital Staff Portal</h1>
        <p className="text-sm text-slate-600 mt-1">
          Please sign in with a Hospital Staff or Admin account to manage antivenom inventory and incoming incidents.
        </p>
      </div>
    );
  }

  const handleVerifyNow = async () => {
    if (!selectedHospitalId) return;
    setNotice("");
    const res = await verifyHospitalStockNow(selectedHospitalId);
    setDashboard(res);
    setNotice("Inventory verified now! Timestamp recorded.");
  };

  const handleQuickAdjust = async (batchId: string, nextQty: number) => {
    if (!selectedHospitalId || nextQty < 0) return;
    await updateStockBatch(selectedHospitalId, batchId, { quantity: nextQty, verify_now: true });
    await loadPortalData(selectedHospitalId);
  };

  const handleBarcodeApply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!dashboard || !selectedHospitalId || !barcodeScanInput.trim()) return;
    // Supports scanned format "BATCH_NO=QTY" or "BATCH_NO" (+5 verify)
    const [rawBatch, rawQty] = barcodeScanInput.trim().split(/[:=]/);
    const target = dashboard.batches.find(
      (b) => b.batch_no.toLowerCase() === rawBatch.trim().toLowerCase()
    );
    if (!target) {
      setError(`Batch code "${rawBatch.trim()}" not found in current inventory.`);
      return;
    }
    const nextQty = rawQty !== undefined && rawQty.trim() !== "" ? Number(rawQty.trim()) : target.quantity;
    if (Number.isNaN(nextQty) || nextQty < 0) {
      setError("Invalid vial count in scanned batch string.");
      return;
    }
    await updateStockBatch(selectedHospitalId, target.id, { quantity: nextQty, verify_now: true });
    setBarcodeScanInput("");
    setNotice(`Barcode verified batch ${target.batch_no} at ${nextQty} vials.`);
    await loadPortalData(selectedHospitalId);
  };

  const handleAddBatch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedHospitalId) return;
    await addStockBatch(selectedHospitalId, {
      product,
      batch_no: batchNo,
      expiry_date: expiryDate,
      quantity,
      verify_now: true,
    });
    setBatchNo("");
    setExpiryDate("");
    setNotice("New antivenom batch added and verified.");
    await loadPortalData(selectedHospitalId);
  };

  const handleIncidentStatus = async (incId: string, status: string) => {
    await updateIncidentStatus(incId, status);
    await loadPortalData(selectedHospitalId);
  };

  const handleSaveReadiness = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedHospitalId) return;
    setNotice("");
    await updateHospitalReadiness(selectedHospitalId, {
      icu_beds_available: icuBeds,
      ventilators_available: ventilators,
      blood_bank_ready: bloodBankReady,
      physician_on_duty: physicianOnDuty,
    });
    setNotice("Live readiness (ICU, ventilators, blood bank, physician) updated.");
  };

  const handleSaveOutcome = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!outcomeIncId) return;
    await recordCaseOutcome(outcomeIncId, {
      arrival_delay_minutes: outcomeDelay ? Number(outcomeDelay) : undefined,
      outcome: outcomeStatus,
      complications: [],
      asv_reaction: outcomeAsvReaction,
      vials_used: Number(outcomeVialsUsed || 0),
    });
    setOutcomeIncId(null);
    setNotice("Anonymized clinical outcome logged for epidemiological forecasting (zero PII).");
  };

  const handleSubmitOnboarding = async (e: React.FormEvent) => {
    e.preventDefault();
    await submitHospitalOnboarding({
      name: onbName,
      district: onbDistrict,
      state: "Karnataka",
      address: onbAddress,
      latitude: 12.7209,
      longitude: 77.2799,
      services: ["emergency", "antivenom_polyvalent"],
      is_24x7: true,
      phone_primary: onbPhone,
      phone_emergency: "108",
    });
    setOnbName("");
    setOnbAddress("");
    setNotice("Facility onboarding submitted as PENDING — an Admin must approve before it appears publicly.");
  };

  return (
    <div className="space-y-6 text-slate-900">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold">Hospital Staff Portal</h1>
          <p className="text-xs text-slate-600">
            {dashboard?.hospital_name || "Manage antivenom stock & incoming snakebite alerts"}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {user.role === "admin" && hospitals.length > 0 && (
            <select
              value={selectedHospitalId}
              onChange={(e) => setSelectedHospitalId(e.target.value)}
              className="rounded-md border border-slate-300 px-3 py-2 text-xs bg-white"
            >
              {hospitals.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.name}
                </option>
              ))}
            </select>
          )}
          <button
            type="button"
            onClick={handleVerifyNow}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-700 text-white font-bold text-sm hover:bg-emerald-800"
          >
            <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
            <span>Verify Stock Now</span>
          </button>
          <button
            type="button"
            onClick={() => loadPortalData(selectedHospitalId)}
            className="inline-flex items-center gap-1 px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold hover:bg-slate-100"
          >
            <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {notice && (
        <div role="status" className="p-3 rounded-lg bg-emerald-100 border border-emerald-300 text-emerald-950 text-xs font-bold">
          {notice}
        </div>
      )}
      {error && (
        <div role="alert" className="p-3 rounded-lg bg-red-100 border border-red-300 text-red-950 text-xs font-bold">
          {error}
        </div>
      )}

      {dashboard && (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="p-4 rounded-xl bg-white border border-slate-200">
              <div className="text-xs text-slate-500">Fresh Verified Vials</div>
              <div className="text-2xl font-extrabold text-emerald-700">{dashboard.fresh_valid_vials}</div>
            </div>
            <div className="p-4 rounded-xl bg-white border border-slate-200">
              <div className="text-xs text-slate-500">Public Status</div>
              <div className="text-lg font-extrabold uppercase">{dashboard.antivenom_status}</div>
            </div>
            <div className="p-4 rounded-xl bg-white border border-slate-200">
              <div className="text-xs text-slate-500">Expiry Alerts</div>
              <div className="text-2xl font-extrabold text-amber-700">{dashboard.expiry_alerts.length}</div>
            </div>
            <div className="p-4 rounded-xl bg-white border border-slate-200">
              <div className="text-xs text-slate-500">Last Verified</div>
              <div className="text-xs font-bold mt-1">
                {dashboard.last_verified_at
                  ? new Date(dashboard.last_verified_at).toLocaleString()
                  : "Never"}
              </div>
            </div>
          </div>

          {dashboard.expiry_alerts.length > 0 && (
            <div className="p-4 rounded-xl bg-amber-50 border border-amber-300 space-y-1.5">
              <div className="flex items-center gap-1.5 font-bold text-sm text-amber-950">
                <AlertTriangle className="w-4 h-4" aria-hidden="true" />
                <span>Batch Expiry Alerts</span>
              </div>
              {dashboard.expiry_alerts.map((a) => (
                <div key={a.stock_id} className="text-xs text-amber-950">
                  Batch <strong>{a.batch_no}</strong> ({a.quantity} vials) —{" "}
                  <strong>{a.severity.toUpperCase()}</strong> ({a.days_until_expiry} days remaining, exp {a.expiry_date})
                </div>
              ))}
            </div>
          )}

          {/* Batch & Expiry Table with Quick Batch / Barcode Lookup */}
          <section className="bg-white rounded-xl border border-slate-200 overflow-x-auto">
            <div className="p-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
              <span className="font-bold text-sm">Antivenom Stock Batches</span>
              <div className="flex flex-wrap items-center gap-2">
                <form onSubmit={handleBarcodeApply} className="flex items-center gap-1">
                  <input
                    type="text"
                    value={barcodeScanInput}
                    onChange={(e) => setBarcodeScanInput(e.target.value)}
                    placeholder="Scan BATCH:QTY (e.g. ASV-2026-A1:20)"
                    className="rounded-md border border-slate-300 px-2.5 py-1.5 text-xs bg-white w-56"
                  />
                  <button
                    type="submit"
                    className="px-2.5 py-1.5 rounded-md bg-blue-700 text-white font-bold text-xs hover:bg-blue-800"
                  >
                    Scan &amp; Verify
                  </button>
                </form>
                <input
                  type="text"
                  value={batchLookup}
                  onChange={(e) => setBatchLookup(e.target.value)}
                  placeholder="Filter Batch No..."
                  className="rounded-md border border-slate-300 px-3 py-1.5 text-xs bg-white"
                />
              </div>
            </div>
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200">
                <tr>
                  <th className="p-3">Product</th>
                  <th className="p-3">Batch</th>
                  <th className="p-3">Expiry</th>
                  <th className="p-3">Qty (Vials)</th>
                  <th className="p-3">Freshness</th>
                  <th className="p-3">Quick Update</th>
                </tr>
              </thead>
              <tbody>
                {dashboard.batches
                  .filter(
                    (b) =>
                      !batchLookup.trim() ||
                      b.batch_no.toLowerCase().includes(batchLookup.trim().toLowerCase()) ||
                      b.product.toLowerCase().includes(batchLookup.trim().toLowerCase())
                  )
                  .map((b) => (
                  <tr key={b.id} className="border-b border-slate-100">
                    <td className="p-3 font-medium">{b.product}</td>
                    <td className="p-3 font-mono">{b.batch_no}</td>
                    <td className="p-3">
                      {b.expiry_date}{" "}
                      {b.is_expired && <span className="text-red-700 font-bold">(EXPIRED)</span>}
                      {!b.is_expired && b.is_expiring_soon && (
                        <span className="text-amber-700 font-bold">({b.days_until_expiry}d)</span>
                      )}
                    </td>
                    <td className="p-3 font-bold">{b.quantity}</td>
                    <td className="p-3">
                      {b.is_stale ? (
                        <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-900 font-bold">Stale</span>
                      ) : (
                        <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-900 font-bold">Fresh</span>
                      )}
                    </td>
                    <td className="p-3 flex gap-1.5">
                      <button
                        type="button"
                        onClick={() => handleQuickAdjust(b.id, Math.max(0, b.quantity - 1))}
                        className="px-2 py-1 rounded border border-slate-300 font-bold hover:bg-slate-100"
                      >
                        -1
                      </button>
                      <button
                        type="button"
                        onClick={() => handleQuickAdjust(b.id, b.quantity + 5)}
                        className="px-2 py-1 rounded border border-slate-300 font-bold hover:bg-slate-100"
                      >
                        +5
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          {/* Live Readiness Controls */}
          <form onSubmit={handleSaveReadiness} className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
            <div className="font-bold text-sm">Live Hospital Readiness Controls</div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div>
                <label className="block font-semibold mb-1">ICU Beds Available</label>
                <input
                  type="number"
                  min={0}
                  value={icuBeds}
                  onChange={(e) => setIcuBeds(Number(e.target.value))}
                  className="w-full rounded-md border border-slate-300 px-3 py-2"
                />
              </div>
              <div>
                <label className="block font-semibold mb-1">Ventilators Available</label>
                <input
                  type="number"
                  min={0}
                  value={ventilators}
                  onChange={(e) => setVentilators(Number(e.target.value))}
                  className="w-full rounded-md border border-slate-300 px-3 py-2"
                />
              </div>
              <label className="flex items-center gap-2 font-semibold pt-5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={bloodBankReady}
                  onChange={(e) => setBloodBankReady(e.target.checked)}
                  className="w-4 h-4 accent-emerald-700"
                />
                <span>Blood Bank Ready</span>
              </label>
              <label className="flex items-center gap-2 font-semibold pt-5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={physicianOnDuty}
                  onChange={(e) => setPhysicianOnDuty(e.target.checked)}
                  className="w-4 h-4 accent-emerald-700"
                />
                <span>Physician On Duty</span>
              </label>
            </div>
            <button
              type="submit"
              className="px-4 py-2 min-h-[44px] rounded-lg bg-blue-700 text-white font-bold text-xs hover:bg-blue-800"
            >
              Update Live Readiness
            </button>
          </form>

          {/* Add Batch Form */}
          <form onSubmit={handleAddBatch} className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
            <div className="font-bold text-sm flex items-center gap-1.5">
              <Plus className="w-4 h-4" aria-hidden="true" />
              <span>Add New Antivenom Batch</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
              <input
                type="text"
                required
                value={product}
                onChange={(e) => setProduct(e.target.value)}
                placeholder="Product"
                className="rounded-md border border-slate-300 px-3 py-2 text-xs"
              />
              <input
                type="text"
                required
                value={batchNo}
                onChange={(e) => setBatchNo(e.target.value)}
                placeholder="Batch No (e.g. ASV-2026-99)"
                className="rounded-md border border-slate-300 px-3 py-2 text-xs"
              />
              <input
                type="date"
                required
                value={expiryDate}
                onChange={(e) => setExpiryDate(e.target.value)}
                className="rounded-md border border-slate-300 px-3 py-2 text-xs"
              />
              <input
                type="number"
                required
                min={0}
                value={quantity}
                onChange={(e) => setQuantity(Number(e.target.value))}
                placeholder="Vials"
                className="rounded-md border border-slate-300 px-3 py-2 text-xs"
              />
            </div>
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-slate-900 text-white font-bold text-xs hover:bg-slate-800"
            >
              Save & Verify Batch
            </button>
          </form>
        </>
      )}

      {/* Incoming Incidents View */}
      <section className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
        <h2 className="font-bold text-base">Incoming Snakebite Incidents ({incidents.length})</h2>
        {incidents.length === 0 ? (
          <p className="text-xs text-slate-500">No incoming incidents currently assigned to this hospital.</p>
        ) : (
          <div className="space-y-3">
            {incidents.map((inc) => (
              <div key={inc.id} className="p-3 rounded-lg border border-slate-200 flex flex-wrap items-center justify-between gap-3">
                <div className="text-xs space-y-1">
                  <div className="font-bold text-sm">
                    {inc.reference_code} — <span className="uppercase text-red-700">{inc.status}</span>
                  </div>
                  <div>
                    Age: <strong>{inc.victim_age_band}</strong> | Role:{" "}
                    <strong>{inc.reported_by_role || "citizen"}</strong> | Symptoms:{" "}
                    <strong>{inc.symptoms.join(", ") || "unspecified"}</strong>
                  </div>
                  {inc.severity_flags && inc.severity_flags.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {inc.severity_flags.map((f, i) => (
                        <span key={i} className="px-2 py-0.5 rounded bg-red-100 text-red-900 font-bold">
                          {f}
                        </span>
                      ))}
                    </div>
                  )}
                  <div className="text-slate-600">
                    Location ({inc.location_source}): {inc.latitude.toFixed(4)}, {inc.longitude.toFixed(4)}{" "}
                    {inc.location_label ? `(${inc.location_label})` : ""}
                  </div>
                  {inc.callback_phone && <div>Callback: {inc.callback_phone}</div>}
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {["arrived", "admitted", "resolved"].map((nextStatus) => (
                    <button
                      key={nextStatus}
                      type="button"
                      onClick={() => handleIncidentStatus(inc.id, nextStatus)}
                      className="px-3 py-1.5 rounded bg-slate-900 text-white text-xs font-bold hover:bg-slate-700 uppercase"
                    >
                      Mark {nextStatus}
                    </button>
                  ))}
                  <button
                    type="button"
                    onClick={() => setOutcomeIncId(outcomeIncId === inc.id ? null : inc.id)}
                    className="px-3 py-1.5 rounded bg-emerald-700 text-white text-xs font-bold hover:bg-emerald-800"
                  >
                    Record Outcome
                  </button>
                </div>
                {outcomeIncId === inc.id && (
                  <form onSubmit={handleSaveOutcome} className="w-full mt-2 p-3 rounded-lg bg-slate-50 border border-slate-200 grid grid-cols-2 sm:grid-cols-5 gap-2 text-xs items-end">
                    <div>
                      <label className="block font-semibold mb-1">Arrival Delay (m)</label>
                      <input
                        type="number"
                        min={0}
                        value={outcomeDelay}
                        onChange={(e) => setOutcomeDelay(e.target.value)}
                        className="w-full rounded border border-slate-300 px-2 py-1.5 bg-white"
                      />
                    </div>
                    <div>
                      <label className="block font-semibold mb-1">Outcome</label>
                      <select
                        value={outcomeStatus}
                        onChange={(e) => setOutcomeStatus(e.target.value as "recovered" | "referred" | "deceased" | "unknown")}
                        className="w-full rounded border border-slate-300 px-2 py-1.5 bg-white"
                      >
                        <option value="recovered">Recovered</option>
                        <option value="referred">Referred</option>
                        <option value="deceased">Deceased</option>
                        <option value="unknown">Unknown</option>
                      </select>
                    </div>
                    <div>
                      <label className="block font-semibold mb-1">Vials Used (Log)</label>
                      <input
                        type="number"
                        min={0}
                        value={outcomeVialsUsed}
                        onChange={(e) => setOutcomeVialsUsed(e.target.value)}
                        className="w-full rounded border border-slate-300 px-2 py-1.5 bg-white"
                      />
                    </div>
                    <label className="flex items-center gap-1.5 font-semibold pb-1.5 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={outcomeAsvReaction}
                        onChange={(e) => setOutcomeAsvReaction(e.target.checked)}
                        className="w-4 h-4 accent-red-700"
                      />
                      <span>ASV Reaction</span>
                    </label>
                    <button
                      type="submit"
                      className="px-3 py-2 rounded bg-emerald-700 text-white font-bold hover:bg-emerald-800"
                    >
                      Save Anonymized Outcome
                    </button>
                  </form>
                )}
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Self-Service Hospital Onboarding (Pending Admin Approval) */}
      <section className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
        <h2 className="font-bold text-sm">Submit New Hospital Onboarding (Admin Approval Required)</h2>
        <form onSubmit={handleSubmitOnboarding} className="grid grid-cols-1 sm:grid-cols-4 gap-2 text-xs">
          <input
            type="text"
            required
            value={onbName}
            onChange={(e) => setOnbName(e.target.value)}
            placeholder="Clinic / PHC Name"
            className="rounded border border-slate-300 px-3 py-2"
          />
          <input
            type="text"
            required
            value={onbDistrict}
            onChange={(e) => setOnbDistrict(e.target.value)}
            placeholder="District"
            className="rounded border border-slate-300 px-3 py-2"
          />
          <input
            type="text"
            required
            value={onbAddress}
            onChange={(e) => setOnbAddress(e.target.value)}
            placeholder="Address"
            className="rounded border border-slate-300 px-3 py-2"
          />
          <input
            type="tel"
            required
            value={onbPhone}
            onChange={(e) => setOnbPhone(e.target.value)}
            placeholder="Phone"
            className="rounded border border-slate-300 px-3 py-2"
          />
          <button
            type="submit"
            className="sm:col-span-4 py-2 rounded-lg bg-slate-900 text-white font-bold hover:bg-slate-800"
          >
            Submit Hospital for Admin Review
          </button>
        </form>
      </section>
    </div>
  );
}
