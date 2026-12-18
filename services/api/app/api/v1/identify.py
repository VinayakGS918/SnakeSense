import json
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, File, Query, UploadFile

from app.schemas.identify import SnakeIdentifyResponse
from app.services.identification_service import identify_snake_image

router = APIRouter(tags=["Optional Snake Identification"])


@router.post("/identify", response_model=SnakeIdentifyResponse)
async def identify_snake(
    file: UploadFile = File(...),
    lang: Literal["en", "kn", "hi", "ta"] = Query(default="en"),
) -> SnakeIdentifyResponse:
    """
    Optional Phase 2 snake identification endpoint.
    Never delays hospital transport and always returns the required safety banner.
    """
    content = await file.read()
    return identify_snake_image(content, lang=lang)


@router.get("/identify/metrics")
def read_identification_metrics() -> dict:
    """Return latest evaluation metrics (Macro-F1, Top-3, ECE, per-species) for the active snake ID model."""
    repo_root = Path(__file__).resolve().parents[5]
    candidates = [
        repo_root / "ml" / "snake_id" / "artifacts_real" / "metrics.json",
        Path("/app/ml/snake_id/artifacts_real/metrics.json"),
        repo_root / "ml" / "snake_id" / "artifacts_demo" / "metrics.json",
        Path("/app/ml/snake_id/artifacts_demo/metrics.json"),
    ]
    for p in candidates:
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    return {"status": "metrics_not_generated"}
