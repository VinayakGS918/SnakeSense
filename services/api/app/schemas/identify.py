from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SpeciesPredictionItem(BaseModel):
    rank: int
    species_id: str
    scientific_name: str
    common_name: str
    venom_status: str
    is_big_four: bool
    calibrated_confidence: float = Field(ge=0.0, le=1.0)


class SnakeIdentifyResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    safety_banner: str
    treatment_disclaimer: str
    outcome_status: Literal["confident_top3", "uncertain / unknown"]
    is_uncertain: bool
    abstain_threshold: float
    temperature_used: float
    top_predictions: list[SpeciesPredictionItem]
    venomous_probability: float | None = None
    model_version: str
    inference_backend: str
    trained_on_synthetic_data: bool = False
    clinical_symptom_notice: str = (
        "Doctors treat clinical symptoms, not just photo matches. Never delay hospital travel to take a photo."
    )
    lookalike_warnings: list[str] = Field(default_factory=list)
