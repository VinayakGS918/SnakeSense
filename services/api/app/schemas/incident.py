import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.models.incident import IncidentStatus

AgeBand = Literal["0-5", "6-12", "13-17", "18-40", "41-60", "60+", "unknown"]
LocationSource = Literal["gps", "manual", "district_fallback"]
ReporterRole = Literal["citizen", "asha_worker", "bystander", "hospital_staff"]


class SymptomTimelineEntry(BaseModel):
    symptom: str = Field(min_length=1, max_length=80)
    recorded_at: datetime


class IncidentCreate(BaseModel):
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    location_source: LocationSource = "gps"
    location_label: str | None = Field(default=None, max_length=255)
    victim_age_band: AgeBand = "unknown"
    reported_by_role: ReporterRole = "citizen"
    symptoms: list[str] = Field(default_factory=list, max_length=20)
    symptom_timeline: list[SymptomTimelineEntry] = Field(default_factory=list, max_length=30)
    bite_time_minutes_ago: int | None = Field(default=None, ge=0, le=10080)
    notes: str | None = Field(default=None, max_length=1000)
    callback_phone: str | None = Field(default=None, max_length=32)
    assigned_hospital_id: uuid.UUID | None = None
    send_pre_alert: bool = True
    consent_given: bool = True


class IncidentEventRead(BaseModel):
    id: uuid.UUID
    event_type: str
    old_status: str | None
    new_status: str | None
    actor_user_id: uuid.UUID | None
    details: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class IncidentRead(BaseModel):
    """Detailed incident view — ONLY returned to the owning reporter, assigned hospital staff, or admin."""

    id: uuid.UUID
    reference_code: str
    assigned_hospital_id: uuid.UUID | None
    assigned_hospital_name: str | None = None
    reported_at: datetime
    latitude: float
    longitude: float
    location_source: str
    location_label: str | None
    victim_age_band: str
    reported_by_role: str = "citizen"
    symptoms: list[str]
    symptom_timeline: list[dict[str, Any]] = Field(default_factory=list)
    severity_flags: list[str] = Field(default_factory=list)
    bite_time_minutes_ago: int | None
    notes: str | None
    callback_phone: str | None
    consent_given: bool = True
    consent_timestamp: datetime | None = None
    retention_expires_at: datetime | None = None
    status: IncidentStatus
    pre_alert_sent_at: datetime | None
    sms_fallback_payload: str | None
    created_at: datetime
    updated_at: datetime
    events: list[IncidentEventRead] = Field(default_factory=list)


class IncidentCreatedResponse(BaseModel):
    incident: IncidentRead
    reporter_token: str
    pre_alert_delivered: bool
    pre_alert_provider: str | None = None
    sms_fallback_payload: str
    eta_minutes: int | None = None


class IncidentStatusUpdate(BaseModel):
    status: IncidentStatus
    notes: str | None = Field(default=None, max_length=500)


class IncidentPreAlertRequest(BaseModel):
    hospital_id: uuid.UUID | None = None
    message_override: str | None = Field(default=None, max_length=320)


class AmbulanceDispatchRead(BaseModel):
    id: uuid.UUID
    incident_id: uuid.UUID
    hospital_id: uuid.UUID | None
    adapter_name: str
    status: str
    request_payload: dict[str, Any]
    response_payload: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class HandoverCardResponse(BaseModel):
    reference_code: str
    reported_at: datetime
    victim_age_band: str
    reported_by_role: str
    bite_time_minutes_ago: int | None
    severity_flags: list[str]
    chronological_symptoms: list[dict[str, Any]]
    assigned_hospital_name: str | None
    status: str
    handover_summary_text: str
    disclaimer: str
