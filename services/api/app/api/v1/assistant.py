from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services.assistant_service import query_approved_guidance

router = APIRouter(prefix="/assistant", tags=["Multilingual Guidance Assistant (Retrieval Only)"])


class AssistantQueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    lang: Literal["en", "kn", "hi", "ta"] = "en"


@router.post("/query")
def ask_guidance_assistant(payload: AssistantQueryRequest) -> dict:
    """
    Retrieval-only multilingual guidance over static approved WHO/MoHFW content.
    Never generates free-form medical advice or antivenom dosage.
    """
    return query_approved_guidance(query=payload.query, lang=payload.lang)
