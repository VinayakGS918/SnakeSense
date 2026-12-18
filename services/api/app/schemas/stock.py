import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field


class StockCreate(BaseModel):
    product: str = Field(min_length=2, max_length=200)
    batch_no: str = Field(min_length=1, max_length=100)
    expiry_date: date
    quantity: int = Field(ge=0, le=100000)
    notes: str | None = Field(default=None, max_length=500)
    verify_now: bool = True


class StockUpdate(BaseModel):
    product: str | None = Field(default=None, min_length=2, max_length=200)
    batch_no: str | None = Field(default=None, min_length=1, max_length=100)
    expiry_date: date | None = None
    quantity: int | None = Field(default=None, ge=0, le=100000)
    notes: str | None = Field(default=None, max_length=500)
    verify_now: bool = True


class StockRead(BaseModel):
    id: uuid.UUID
    hospital_id: uuid.UUID
    product: str
    batch_no: str
    expiry_date: date
    quantity: int
    verified_at: datetime | None
    verified_by: uuid.UUID | None
    notes: str | None
    is_expired: bool
    is_expiring_soon: bool
    is_stale: bool
    days_until_expiry: int
    created_at: datetime
    updated_at: datetime


class ExpiryAlertItem(BaseModel):
    stock_id: uuid.UUID
    hospital_id: uuid.UUID
    hospital_name: str
    product: str
    batch_no: str
    expiry_date: date
    quantity: int
    days_until_expiry: int
    severity: str  # "expired" | "critical_7d" | "warning_30d"


class HospitalStockDashboard(BaseModel):
    hospital_id: uuid.UUID
    hospital_name: str
    freshness_threshold_hours: int
    expiry_alert_days: int
    total_valid_vials: int
    fresh_valid_vials: int
    antivenom_status: str
    is_stock_stale: bool
    last_verified_at: datetime | None
    batches: list[StockRead]
    expiry_alerts: list[ExpiryAlertItem]
