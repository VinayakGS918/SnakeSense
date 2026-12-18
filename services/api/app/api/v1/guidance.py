from typing import Literal

from fastapi import APIRouter, Query

from app.schemas.guidance import FirstAidGuidanceResponse
from app.services.guidance_service import get_first_aid_guidance

router = APIRouter(prefix="/guidance", tags=["First Aid Guidance"])


@router.get("/first-aid", response_model=FirstAidGuidanceResponse)
def read_first_aid_guidance(
    lang: Literal["en", "kn", "hi", "ta"] = Query(default="en"),
) -> FirstAidGuidanceResponse:
    """
    Returns static clinician-reviewed WHO/MoHFW first-aid guidance without requiring authentication.
    """
    return get_first_aid_guidance(lang=lang)
