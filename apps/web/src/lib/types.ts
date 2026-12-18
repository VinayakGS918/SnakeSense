export type Language = "en" | "kn" | "hi" | "ta";

export type ReporterRole = "citizen" | "asha_worker" | "bystander" | "hospital_staff";

export interface SymptomTimelineEntry {
  symptom: string;
  recorded_at: string;
}

export interface HospitalScoreBreakdown {
  distance_travel_score: number;
  stock_freshness_score: number;
  readiness_score: number;
  total_score: number;
}

export interface RankedHospital {
  id: string;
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
  last_confirmed_at: string | null;
  distance_km: number;
  eta_minutes: number;
  routing_source: "osrm" | "haversine_estimate";
  antivenom_status: "available" | "stale" | "unknown" | "out_of_stock";
  available_vials: number;
  is_stock_stale: boolean;
  stock_verified_at: string | null;
  stock_freshness_hours_threshold: number;
  stock_freshness_label: string;
  has_expiring_soon_batches: boolean;
  icu_beds_available: number;
  ventilators_available: number;
  blood_bank_ready: boolean;
  physician_on_duty: boolean;
  readiness_updated_at: string | null;
  suitability_score: number;
  suitability_tier: "recommended" | "suitable_verify_stock" | "call_ahead" | "limited";
  ranking_reasons: string[];
  score_breakdown?: HospitalScoreBreakdown;
}

export interface NearbyHospitalsResponse {
  query_latitude: number;
  query_longitude: number;
  radius_km: number;
  freshness_threshold_hours: number;
  total_found: number;
  hospitals: RankedHospital[];
}

export interface IncidentEvent {
  id: string;
  event_type: string;
  old_status: string | null;
  new_status: string | null;
  actor_user_id: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export interface Incident {
  id: string;
  reference_code: string;
  assigned_hospital_id: string | null;
  assigned_hospital_name: string | null;
  reported_at: string;
  latitude: number;
  longitude: number;
  location_source: string;
  location_label: string | null;
  victim_age_band: string;
  reported_by_role?: string;
  symptoms: string[];
  symptom_timeline?: SymptomTimelineEntry[];
  severity_flags?: string[];
  consent_given?: boolean;
  consent_timestamp?: string | null;
  retention_expires_at?: string | null;
  bite_time_minutes_ago: number | null;
  notes: string | null;
  callback_phone: string | null;
  status: string;
  pre_alert_sent_at: string | null;
  sms_fallback_payload: string | null;
  created_at: string;
  updated_at: string;
  events: IncidentEvent[];
}

export interface IncidentCreatedResponse {
  incident: Incident;
  reporter_token: string;
  pre_alert_delivered: boolean;
  pre_alert_provider: string | null;
  eta_minutes?: number | null;
  sms_fallback_payload: string;
}

export interface AmbulanceDispatch {
  id: string;
  incident_id: string;
  hospital_id: string | null;
  adapter_name: string;
  status: string;
  request_payload: Record<string, unknown>;
  response_payload: Record<string, unknown>;
  created_at: string;
}

export interface HandoverCard {
  reference_code: string;
  reported_at: string;
  victim_age_band: string;
  reported_by_role: string;
  bite_time_minutes_ago: number | null;
  severity_flags: string[];
  chronological_symptoms: SymptomTimelineEntry[];
  assigned_hospital_name: string | null;
  status: string;
  handover_summary_text: string;
  disclaimer: string;
}

export interface StockBatch {
  id: string;
  hospital_id: string;
  product: string;
  batch_no: string;
  expiry_date: string;
  quantity: number;
  verified_at: string | null;
  verified_by: string | null;
  notes: string | null;
  is_expired: boolean;
  is_expiring_soon: boolean;
  is_stale: boolean;
  days_until_expiry: number;
  created_at: string;
  updated_at: string;
}

export interface ExpiryAlert {
  stock_id: string;
  hospital_id: string;
  hospital_name: string;
  product: string;
  batch_no: string;
  expiry_date: string;
  quantity: number;
  days_until_expiry: number;
  severity: "expired" | "critical_7d" | "warning_30d";
}

export interface HospitalStockDashboard {
  hospital_id: string;
  hospital_name: string;
  freshness_threshold_hours: number;
  expiry_alert_days: number;
  total_valid_vials: number;
  fresh_valid_vials: number;
  antivenom_status: string;
  is_stock_stale: boolean;
  last_verified_at: string | null;
  batches: StockBatch[];
  expiry_alerts: ExpiryAlert[];
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  phone: string | null;
  role: "citizen" | "hospital_staff" | "admin";
  hospital_id: string | null;
  preferred_language: Language;
  is_active: boolean;
}

export interface SpeciesPrediction {
  rank: number;
  species_id: string;
  scientific_name: string;
  common_name: string;
  venom_status: string;
  is_big_four: boolean;
  calibrated_confidence: number;
}

export interface SnakeIdentifyResponse {
  safety_banner: string;
  treatment_disclaimer: string;
  outcome_status: "confident_top3" | "uncertain / unknown";
  is_uncertain: boolean;
  abstain_threshold: number;
  temperature_used: number;
  top_predictions: SpeciesPrediction[];
  venomous_probability: number | null;
  model_version: string;
  inference_backend: string;
  trained_on_synthetic_data: boolean;
  clinical_symptom_notice?: string;
  lookalike_warnings?: string[];
}

export interface VerifiedRescuer {
  id: string;
  full_name: string;
  district: string;
  state: string;
  phone: string;
  organization: string;
  authorization_id: string | null;
  notes: string | null;
  is_verified: boolean;
  is_active: boolean;
  created_at: string;
}

export interface RescuerDirectoryResponse {
  hospital_first_notice: string;
  total_verified: number;
  rescuers: VerifiedRescuer[];
}
