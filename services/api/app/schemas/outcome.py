import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class CaseOutcomeCreate(BaseModel):
    arrival_delay_minutes: int | None = Field(default=None, ge=0, le=20000)
    outcome: Literal["recovered", "referred", "deceased", "unknown"] = "recovered"
    complications: list[str] = Field(default_factory=list)
    asv_reaction: bool = False
    vials_used: int = Field(default=0, ge=0, le=200)


class CaseOutcomeRead(BaseModel):
    id: uuid.UUID
    incident_id: uuid.UUID
    hospital_id: uuid.UUID | None
    district: str
    arrival_delay_minutes: int | None
    outcome: str
    complications: list[str]
    asv_reaction: bool
    vials_used: int
    created_at: datetime

    model_config = {"from_attributes": True}
