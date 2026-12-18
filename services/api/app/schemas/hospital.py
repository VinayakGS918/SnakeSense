import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HospitalBase(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    district: str = Field(min_length=2, max_length=120)
    state: str = Field(default="Karnataka", max_length=120)
    address: str = Field(min_length=4, max_length=1000)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    services: list[str] = Field(default_factory=list)
    is_24x7: bool = True
    phone_primary: str = Field(min_length=3, max_length=32)
    phone_emergency: str = Field(min_length=3, max_length=32)
    sms_alert_number: str | None = Field(default=None, max_length=32)


class HospitalCreate(HospitalBase):
    pass


class HospitalUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    district: str | None = Field(default=None, min_length=2, max_length=120)
    address: str | None = None
    services: list[str] | None = None
    is_24x7: bool | None = None
    phone_primary: str | None = None
    phone_emergency: str | None = None
    sms_alert_number: str | None = None
    is_active: bool | None = None


class HospitalReadinessUpdate(BaseModel):
    icu_beds_available: int = Field(ge=0, le=500)
    ventilators_available: int = Field(ge=0, le=500)
    blood_bank_ready: bool = False
    physician_on_duty: bool = True


class HospitalRead(HospitalBase):
    id: uuid.UUID
    last_confirmed_at: datetime | None
    icu_beds_available: int = 0
    ventilators_available: int = 0
    blood_bank_ready: bool = False
    physician_on_duty: bool = True
    readiness_updated_at: datetime | None = None
    approval_status: str = "approved"
    is_demo_record: bool = False
    reliability_score: float = 1.0
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


AntivenomStatus = Literal["available", "stale", "unknown", "out_of_stock"]
SuitabilityTier = Literal["recommended", "suitable_verify_stock", "call_ahead", "limited"]


class RankedHospitalRead(BaseModel):
    id: uuid.UUID
    name: str
    district: str
    state: str
    address: str
    latitude: float
    longitude: float
    services: list[str]
    is_24x7: bool
    phone_primary: str
    phone_emergency: str
    last_confirmed_at: datetime | None

    icu_beds_available: int = 0
    ventilators_available: int = 0
    blood_bank_ready: bool = False
    physician_on_duty: bool = True
    readiness_updated_at: datetime | None = None

    distance_km: float
    eta_minutes: int
    routing_source: Literal["osrm", "haversine_estimate"]

    antivenom_status: AntivenomStatus
    available_vials: int
    is_stock_stale: bool
    stock_verified_at: datetime | None
    stock_freshness_hours_threshold: int
    stock_freshness_label: str
    has_expiring_soon_batches: bool

    suitability_score: float
    score_breakdown: dict[str, float] = Field(default_factory=dict)
    suitability_tier: SuitabilityTier
    ranking_reasons: list[str]


class NearbyHospitalsResponse(BaseModel):
    query_latitude: float
    query_longitude: float
    radius_km: float
    freshness_threshold_hours: int
    total_found: int
    hospitals: list[RankedHospitalRead]
