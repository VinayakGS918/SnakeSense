from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.user import User, UserRole
from app.services.forecast_service import build_hospital_demand_plan, get_forecast_metrics

router = APIRouter(prefix="/forecasts", tags=["Demand Forecasting (Planning Aid)"])


@router.get("/hospitals")
def read_hospital_demand_plan(
    _staff: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOSPITAL_STAFF)),
    db: Session = Depends(get_db),
) -> dict:
    """
    Returns per-hospital demand forecasts, safety-stock reorder suggestions,
    and expiry-aware redistribution proposals for human review.
    """
    return build_hospital_demand_plan(db)


@router.get("/metrics")
def read_forecast_model_metrics(
    _staff: User = Depends(require_roles(UserRole.ADMIN, UserRole.HOSPITAL_STAFF)),
) -> dict:
    """Returns rolling-origin evaluation comparison (Seasonal Naive vs SARIMA vs LightGBM/HistGBM)."""
    return get_forecast_metrics()
