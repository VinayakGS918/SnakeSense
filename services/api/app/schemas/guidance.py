from typing import Literal

from pydantic import BaseModel


class GuidancePoint(BaseModel):
    id: str
    priority: int
    title: str
    detail: str


class RedFlagSign(BaseModel):
    id: str
    label: str


class FirstAidGuidanceResponse(BaseModel):
    version: str
    language: Literal["en", "kn", "hi", "ta"]
    source_standard: str
    clinical_review_status: str
    last_reviewed: str
    medical_disclaimer: str
    emergency_helplines: dict[str, str]
    dos: list[GuidancePoint]
    donts: list[GuidancePoint]
    red_flag_symptoms: list[RedFlagSign]
