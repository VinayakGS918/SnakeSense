import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class VerifiedRescuerCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    district: str = Field(..., min_length=2, max_length=100)
    state: str = Field(default="Karnataka", max_length=100)
    phone: str = Field(..., min_length=8, max_length=32)
    organization: str = Field(default="Forest Department / Authorized Wildlife Rescuer", max_length=160)
    authorization_id: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=400)
    verify_immediately: bool = False


class VerifiedRescuerRead(BaseModel):
    id: uuid.UUID
    full_name: str
    district: str
    state: str
    phone: str
    organization: str
    authorization_id: str | None
    notes: str | None
    is_verified: bool
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class RescuerDirectoryResponse(BaseModel):
    hospital_first_notice: str
    total_verified: int
    rescuers: list[VerifiedRescuerRead]


class RescuerVerifyRequest(BaseModel):
    is_verified: bool = True


class SeasonalAlertSubscribeRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=32)
    district: str = Field(..., min_length=2, max_length=100)
    cell_id: str | None = Field(default=None, max_length=64)
    preferred_language: Literal["en", "kn", "hi", "ta"] = "en"
    consent_given: bool = False


class SeasonalAlertUnsubscribeRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=32)


class SeasonalAlertSendRequest(BaseModel):
    district: str = Field(..., min_length=2, max_length=100)
    cell_id: str | None = None
    message: str = Field(..., min_length=10, max_length=320)
