import json
from functools import lru_cache
from typing import Any, Literal

from app.core.config import get_settings
from app.schemas.guidance import FirstAidGuidanceResponse, GuidancePoint, RedFlagSign


@lru_cache
def _load_static_guidance() -> dict[str, Any]:
    path = get_settings().resolved_guidance_path
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def get_first_aid_guidance(lang: Literal["en", "kn", "hi", "ta"] = "en") -> FirstAidGuidanceResponse:
    """
    Serve clinician-reviewed WHO/MoHFW static first-aid guidance.
    Safety rule: Never uses an LLM to generate medical advice.
    """
    raw = _load_static_guidance()

    def _pick(mapping: dict[str, str]) -> str:
        return mapping.get(lang) or mapping["en"]

    dos = [
        GuidancePoint(
            id=item["id"],
            priority=item["priority"],
            title=_pick(item["title"]),
            detail=_pick(item["detail"]),
        )
        for item in sorted(raw["dos"], key=lambda x: x["priority"])
    ]
    donts = [
        GuidancePoint(
            id=item["id"],
            priority=item["priority"],
            title=_pick(item["title"]),
            detail=_pick(item["detail"]),
        )
        for item in sorted(raw["donts"], key=lambda x: x["priority"])
    ]
    red_flags = [
        RedFlagSign(id=item["id"], label=_pick(item["label"])) for item in raw["red_flag_symptoms"]
    ]

    return FirstAidGuidanceResponse(
        version=raw["version"],
        language=lang,
        source_standard=raw["source_standard"],
        clinical_review_status=raw["clinical_review_status"],
        last_reviewed=raw["last_reviewed"],
        medical_disclaimer=_pick(raw["medical_disclaimer"]),
        emergency_helplines=raw["emergency_helplines"],
        dos=dos,
        donts=donts,
        red_flag_symptoms=red_flags,
    )
