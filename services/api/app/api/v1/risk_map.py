from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.risk_map_service import get_risk_geojson_for_month, get_risk_model_metrics

router = APIRouter(prefix="/risk-map", tags=["Risk Mapping (Aggregated)"])


@router.get("")
def read_risk_map_geojson(
    month: int = Query(default=7, ge=1, le=12),
    district: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    """
    Serve aggregated monthly GeoJSON risk grid cells.
    Safety rule: Never exposes individual victim incident locations.
    """
    return get_risk_geojson_for_month(month=month, district=district, db=db)


@router.get("/metrics")
def read_risk_map_metrics() -> dict:
    """Return time-based cross-validation model comparison and per-region error/calibration metrics."""
    return get_risk_model_metrics()
