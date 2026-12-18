import type {
  AmbulanceDispatch,
  ExpiryAlert,
  HandoverCard,
  HospitalStockDashboard,
  Incident,
  IncidentCreatedResponse,
  Language,
  NearbyHospitalsResponse,
  RescuerDirectoryResponse,
  SnakeIdentifyResponse,
  StockBatch,
  SymptomTimelineEntry,
  UserProfile,
} from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

const TOKEN_KEY = "snakesense_jwt";
const USER_KEY = "snakesense_user";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): UserProfile | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as UserProfile;
  } catch {
    return null;
  }
}

export function storeAuth(token: string, user: UserProfile): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearAuth(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...((init?.headers as Record<string, string>) || {}),
  };
  if (token && !headers["Authorization"]) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const resp = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!resp.ok) {
    let detail = `Request failed (${resp.status})`;
    try {
      const errBody = await resp.json();
      if (errBody?.detail) {
        detail = typeof errBody.detail === "string" ? errBody.detail : JSON.stringify(errBody.detail);
      }
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  if (resp.status === 204) {
    return undefined as T;
  }
  return (await resp.json()) as T;
}

export async function loginUser(email: string, password: string): Promise<{ access_token: string; user: UserProfile }> {
  const res = await apiFetch<{ access_token: string; user: UserProfile }>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  storeAuth(res.access_token, res.user);
  return res;
}

export async function registerCitizen(payload: {
  email: string;
  password: string;
  full_name: string;
  phone?: string;
  preferred_language: Language;
}): Promise<{ access_token: string; user: UserProfile }> {
  const res = await apiFetch<{ access_token: string; user: UserProfile }>("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  storeAuth(res.access_token, res.user);
  return res;
}

export async function fetchNearbyHospitals(params: {
  lat: number;
  lon: number;
  radius_km?: number;
  symptoms?: string[];
}): Promise<NearbyHospitalsResponse> {
  const qs = new URLSearchParams({
    lat: String(params.lat),
    lon: String(params.lon),
    radius_km: String(params.radius_km ?? 100),
  });
  for (const s of params.symptoms || []) {
    qs.append("symptoms", s);
  }
  return apiFetch<NearbyHospitalsResponse>(`/hospitals/nearby?${qs.toString()}`);
}

export async function listHospitals(): Promise<Array<{ id: string; name: string; district: string; state: string; is_24x7: boolean; phone_primary: string; phone_emergency: string; last_confirmed_at: string | null }>> {
  return apiFetch("/hospitals");
}

export async function createHospital(payload: {
  name: string;
  district: string;
  state: string;
  address: string;
  latitude: number;
  longitude: number;
  services: string[];
  is_24x7: boolean;
  phone_primary: string;
  phone_emergency: string;
  sms_alert_number?: string;
}) {
  return apiFetch("/hospitals", { method: "POST", body: JSON.stringify(payload) });
}

export async function createIncidentReport(payload: {
  latitude: number;
  longitude: number;
  location_source: "gps" | "manual" | "district_fallback";
  location_label?: string;
  victim_age_band: string;
  reported_by_role?: string;
  symptoms: string[];
  symptom_timeline?: SymptomTimelineEntry[];
  bite_time_minutes_ago?: number;
  notes?: string;
  callback_phone?: string;
  assigned_hospital_id?: string;
  send_pre_alert?: boolean;
  consent_given?: boolean;
}): Promise<IncidentCreatedResponse> {
  return apiFetch<IncidentCreatedResponse>("/incidents", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function dispatch108Ambulance(
  incidentId: string,
  reporterToken?: string
): Promise<AmbulanceDispatch> {
  const headers: Record<string, string> = {};
  if (reporterToken) {
    headers["X-Reporter-Token"] = reporterToken;
  }
  return apiFetch<AmbulanceDispatch>(`/incidents/${incidentId}/dispatch-108`, {
    method: "POST",
    headers,
  });
}

export async function fetchHandoverCard(
  incidentId: string,
  reporterToken?: string
): Promise<HandoverCard> {
  const headers: Record<string, string> = {};
  if (reporterToken) {
    headers["X-Reporter-Token"] = reporterToken;
  }
  return apiFetch<HandoverCard>(`/incidents/${incidentId}/handover`, {
    headers,
  });
}

export async function withdrawIncidentConsent(
  incidentId: string,
  reporterToken?: string
): Promise<{ status: string; incident_id: string }> {
  const headers: Record<string, string> = {};
  if (reporterToken) {
    headers["X-Reporter-Token"] = reporterToken;
  }
  return apiFetch(`/dpdp/incidents/${incidentId}/withdraw-consent`, {
    method: "POST",
    headers,
  });
}

export async function updateHospitalReadiness(
  hospitalId: string,
  payload: {
    icu_beds_available: number;
    ventilators_available: number;
    blood_bank_ready: boolean;
    physician_on_duty: boolean;
  }
) {
  return apiFetch(`/hospitals/${hospitalId}/readiness`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function fetchVerifiedRescuers(district?: string): Promise<RescuerDirectoryResponse> {
  const qs = district ? `?district=${encodeURIComponent(district)}` : "";
  return apiFetch<RescuerDirectoryResponse>(`/community/rescuers${qs}`);
}

export async function subscribeSeasonalAlerts(payload: {
  phone: string;
  district: string;
  cell_id?: string;
  preferred_language: Language;
  consent_given: boolean;
}) {
  return apiFetch("/community/alerts/subscribe", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function unsubscribeSeasonalAlerts(phone: string) {
  return apiFetch("/community/alerts/unsubscribe", {
    method: "POST",
    body: JSON.stringify({ phone }),
  });
}

export async function recordCaseOutcome(
  incidentId: string,
  payload: {
    arrival_delay_minutes?: number;
    outcome: "recovered" | "referred" | "deceased" | "unknown";
    complications: string[];
    asv_reaction: boolean;
    vials_used: number;
  }
) {
  return apiFetch(`/incidents/${incidentId}/outcome`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchHospitalAccountability(): Promise<{
  freshness_threshold_hours: number;
  duplicate_warnings: string[];
  hospitals: Array<{
    id: string;
    name: string;
    district: string;
    approval_status: string;
    is_demo_record: boolean;
    is_stale_over_24h: boolean;
    last_confirmed_at: string | null;
    verification_prompts_sent: number;
    verification_confirmations: number;
    reliability_score: number;
    phone_primary: string;
  }>;
}> {
  return apiFetch("/admin/hospitals/accountability");
}

export async function sendVerificationPrompts(): Promise<{ prompts_sent: number }> {
  return apiFetch("/admin/stock/send-verification-prompts", { method: "POST" });
}

export async function approveHospitalOnboarding(
  hospitalId: string,
  approval_status: "approved" | "pending" | "rejected",
  is_demo_record: boolean
) {
  return apiFetch(`/hospitals/${hospitalId}/approve`, {
    method: "PATCH",
    body: JSON.stringify({ approval_status, is_demo_record }),
  });
}

export async function submitHospitalOnboarding(payload: {
  name: string;
  district: string;
  state: string;
  address: string;
  latitude: number;
  longitude: number;
  services: string[];
  is_24x7: boolean;
  phone_primary: string;
  phone_emergency: string;
}) {
  return apiFetch("/hospitals/onboard", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function proposeStockTransfer(payload: {
  from_hospital_id: string;
  to_hospital_id: string;
  suggested_vials: number;
  reason: string;
}) {
  return apiFetch("/admin/redistribution/propose-transfer", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchPendingRescuers() {
  return apiFetch<Array<{ id: string; full_name: string; district: string; phone: string; organization: string }>>(
    "/community/rescuers/pending"
  );
}

export async function verifyRescuerEntry(rescuerId: string, is_verified: boolean) {
  return apiFetch(`/community/rescuers/${rescuerId}/verify`, {
    method: "PATCH",
    body: JSON.stringify({ is_verified }),
  });
}

export async function sendSeasonalAlertBlast(payload: {
  district: string;
  message: string;
}) {
  return apiFetch<{ district: string; matched_subscribers: number; delivered: number }>("/community/alerts/send", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function downloadGovernmentReport(format: "csv" | "pdf"): Promise<void> {
  const token = getStoredToken();
  const resp = await fetch(`${API_BASE}/admin/reports/summary.${format}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!resp.ok) {
    throw new Error(`Failed to export ${format.toUpperCase()} report`);
  }
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `snakesense_district_summary.${format}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export async function fetchDpdpAuditLogs(): Promise<
  Array<{
    id: string;
    action: string;
    resource_type: string;
    resource_id: string;
    details: Record<string, unknown>;
    created_at: string;
  }>
> {
  return apiFetch("/dpdp/audit-logs");
}

export async function fetchIncomingIncidents(hospitalId?: string): Promise<Incident[]> {
  const qs = hospitalId ? `?hospital_id=${encodeURIComponent(hospitalId)}` : "";
  return apiFetch<Incident[]>(`/incidents/incoming${qs}`);
}

export async function updateIncidentStatus(incidentId: string, status: string, notes?: string): Promise<Incident> {
  return apiFetch<Incident>(`/incidents/${incidentId}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status, notes }),
  });
}

export async function fetchHospitalStock(hospitalId: string): Promise<HospitalStockDashboard> {
  return apiFetch<HospitalStockDashboard>(`/hospitals/${hospitalId}/stock`);
}

export async function verifyHospitalStockNow(hospitalId: string): Promise<HospitalStockDashboard> {
  return apiFetch<HospitalStockDashboard>(`/hospitals/${hospitalId}/stock/verify-now`, {
    method: "POST",
  });
}

export async function addStockBatch(
  hospitalId: string,
  payload: { product: string; batch_no: string; expiry_date: string; quantity: number; notes?: string; verify_now: boolean }
): Promise<StockBatch> {
  return apiFetch<StockBatch>(`/hospitals/${hospitalId}/stock`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateStockBatch(
  hospitalId: string,
  batchId: string,
  payload: { quantity?: number; verify_now: boolean; notes?: string }
): Promise<StockBatch> {
  return apiFetch<StockBatch>(`/hospitals/${hospitalId}/stock/${batchId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function fetchGlobalExpiryAlerts(): Promise<ExpiryAlert[]> {
  return apiFetch<ExpiryAlert[]>("/stock/expiry-alerts");
}

export async function fetchDemandPlan(): Promise<{
  planning_disclaimer: string;
  is_synthetic: boolean;
  total_real_outcomes_ingested?: number;
  selected_model: string;
  hospital_plans: Array<{
    hospital_id: string;
    hospital_name: string;
    district: string;
    forecast_month: string;
    current_valid_vials: number;
    expiring_within_45d_vials: number;
    predicted_vials: number;
    prediction_interval_95: [number, number];
    recommended_safety_stock_vials: number;
    target_stock_level_vials: number;
    suggested_reorder_vials: number;
    real_outcomes_count?: number;
  }>;
  redistribution_suggestions: Array<{
    from_hospital_id: string;
    from_hospital_name: string;
    to_hospital_id: string;
    to_hospital_name: string;
    suggested_vials: number;
    distance_km: number;
    reason: string;
    requires_human_approval: boolean;
  }>;
  pre_monsoon_surge_alerts?: Array<{
    hospital_id: string;
    hospital_name: string;
    district: string;
    current_valid_vials: number;
    safety_buffer_vials: number;
    projected_demand_vials: number;
    alert: string;
  }>;
}> {
  return apiFetch("/forecasts/hospitals");
}

export async function fetchForecastMetrics(): Promise<{
  evaluation_scheme: string;
  selected_model: string;
  models: Record<string, { wape: number; mape: number; mae: number }>;
}> {
  return apiFetch("/forecasts/metrics");
}

export async function identifySnakePhoto(file: File, lang: Language): Promise<SnakeIdentifyResponse> {
  const form = new FormData();
  form.append("file", file);
  const resp = await fetch(`${API_BASE}/identify?lang=${encodeURIComponent(lang)}`, {
    method: "POST",
    body: form,
  });
  if (!resp.ok) {
    let detail = `Identification failed (${resp.status})`;
    try {
      const errBody = await resp.json();
      if (errBody?.detail) detail = String(errBody.detail);
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return (await resp.json()) as SnakeIdentifyResponse;
}
