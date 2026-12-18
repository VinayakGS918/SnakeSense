"""Phase 4 Demand Forecasting, Safety-Stock Reorder, and Expiry-Aware Redistribution service.

All suggestions are planning aids for human review only — never automatic medical or procurement decisions.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.hospital import Hospital
from app.models.outcome import CaseOutcome
from app.services.hospital_ranking import haversine_km

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def _artifacts_dir() -> Path:
    candidates = [
        _REPO_ROOT / "ml" / "demand_forecast" / "artifacts",
        Path("/app/ml/demand_forecast/artifacts"),
    ]
    for c in candidates:
        if (c / "forecasts.json").exists():
            return c
    return candidates[0]


@lru_cache(maxsize=1)
def _load_or_run_forecasts() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    art_dir = _artifacts_dir()
    metrics_path = art_dir / "metrics.json"
    forecasts_path = art_dir / "forecasts.json"
    if not metrics_path.exists() or not forecasts_path.exists():
        from ml.demand_forecast.forecast import run_demand_forecasting

        run_demand_forecasting(art_dir, num_months=36)

    return (
        json.loads(metrics_path.read_text(encoding="utf-8")),
        json.loads(forecasts_path.read_text(encoding="utf-8")),
    )


def get_forecast_metrics() -> dict[str, Any]:
    metrics, _ = _load_or_run_forecasts()
    return metrics


def build_hospital_demand_plan(db: Session) -> dict[str, Any]:
    metrics, base_forecasts = _load_or_run_forecasts()
    by_name = {f["hospital_name"]: f for f in base_forecasts}

    now = datetime.now(UTC)
    today = now.date()
    soon_cutoff = today + timedelta(days=90)

    hospitals = list(
        db.scalars(
            select(Hospital)
            .where(
                Hospital.is_active.is_(True),
                Hospital.approval_status == "approved",
                Hospital.is_demo_record.is_(False),
            )
            .options(selectinload(Hospital.stock_batches))
        ).all()
    )
    outcomes = list(db.scalars(select(CaseOutcome)).all())
    real_vials_by_hosp: dict[str, list[int]] = {}
    for o in outcomes:
        if o.hospital_id is not None:
            real_vials_by_hosp.setdefault(str(o.hospital_id), []).append(int(o.vials_used or 0))

    hospital_plans: list[dict[str, Any]] = []
    donors: list[dict[str, Any]] = []
    receivers: list[dict[str, Any]] = []
    pre_monsoon_surge_alerts: list[dict[str, Any]] = []

    for hosp in hospitals:
        valid_batches = [b for b in hosp.stock_batches if b.expiry_date >= today and b.quantity > 0]
        current_vials = sum(b.quantity for b in valid_batches)
        expiring_soon_vials = sum(b.quantity for b in valid_batches if b.expiry_date <= soon_cutoff)

        fc = by_name.get(hosp.name)
        if fc:
            pred = float(fc["predicted_vials"])
            pi_95 = fc["prediction_interval_95"]
            safety_stock = int(fc["recommended_safety_stock_vials"])
            target_level = int(fc["target_stock_level_vials"])
            forecast_month = fc["forecast_month"]
        else:
            pred = 12.0
            pi_95 = [6.0, 18.0]
            safety_stock = 6
            target_level = 18
            forecast_month = "Next Month"

        real_vials_list = real_vials_by_hosp.get(str(hosp.id), [])
        using_real = len(real_vials_list) >= 3
        if using_real:
            avg_real = sum(real_vials_list) / len(real_vials_list)
            pred = round(max(pred * 0.5, sum(real_vials_list) + avg_real), 1)
            target_level = max(target_level, int(round(pred + safety_stock)))

        suggested_reorder = max(0, target_level - current_vials)
        surplus_vials = max(0, current_vials - target_level)

        if current_vials < safety_stock or suggested_reorder >= 10:
            pre_monsoon_surge_alerts.append(
                {
                    "hospital_id": str(hosp.id),
                    "hospital_name": hosp.name,
                    "district": hosp.district,
                    "current_valid_vials": current_vials,
                    "safety_buffer_vials": safety_stock,
                    "projected_demand_vials": pred,
                    "alert": "Pre-monsoon buffer shortfall: review reorder or redistribution.",
                }
            )

        plan_row = {
            "hospital_id": str(hosp.id),
            "hospital_name": hosp.name,
            "district": hosp.district,
            "forecast_month": forecast_month,
            "current_valid_vials": current_vials,
            "expiring_within_45d_vials": expiring_soon_vials,
            "predicted_vials": pred,
            "prediction_interval_95": pi_95,
            "recommended_safety_stock_vials": safety_stock,
            "target_stock_level_vials": target_level,
            "suggested_reorder_vials": suggested_reorder,
            "real_outcomes_count": len(real_vials_list),
            "is_synthetic_forecast": not using_real,
        }
        hospital_plans.append(plan_row)

        # Donor candidate if holding soon-to-expire stock (60-90d window) above safety buffer, or pure surplus
        if expiring_soon_vials > 0 and current_vials > safety_stock:
            offer_qty = min(expiring_soon_vials, max(1, current_vials - safety_stock))
            donors.append(
                {
                    "hospital": hosp,
                    "available_to_redistribute": offer_qty,
                    "reason": f"{expiring_soon_vials} vials expiring within 90 days at lower-utilization center",
                }
            )
        elif surplus_vials >= 4:
            donors.append(
                {
                    "hospital": hosp,
                    "available_to_redistribute": surplus_vials,
                    "reason": f"{surplus_vials} surplus vials above target safety buffer",
                }
            )

        if suggested_reorder > 0:
            receivers.append({"hospital": hosp, "deficit": suggested_reorder})

    # Greedy nearest-neighbor expiry-aware redistribution suggestions
    redistribution_suggestions: list[dict[str, Any]] = []
    for donor in donors:
        d_hosp: Hospital = donor["hospital"]
        remaining = int(donor["available_to_redistribute"])
        if remaining <= 0:
            continue

        # Sort receivers by distance
        sorted_rx = sorted(
            [r for r in receivers if r["hospital"].id != d_hosp.id and r["deficit"] > 0],
            key=lambda r: haversine_km(
                d_hosp.latitude, d_hosp.longitude, r["hospital"].latitude, r["hospital"].longitude
            ),
        )
        for rx in sorted_rx:
            if remaining <= 0:
                break
            transfer_qty = min(remaining, int(rx["deficit"]))
            if transfer_qty <= 0:
                continue
            r_hosp: Hospital = rx["hospital"]
            dist_km = round(
                haversine_km(d_hosp.latitude, d_hosp.longitude, r_hosp.latitude, r_hosp.longitude),
                1,
            )
            redistribution_suggestions.append(
                {
                    "from_hospital_id": str(d_hosp.id),
                    "from_hospital_name": d_hosp.name,
                    "to_hospital_id": str(r_hosp.id),
                    "to_hospital_name": r_hosp.name,
                    "suggested_vials": transfer_qty,
                    "distance_km": dist_km,
                    "reason": donor["reason"],
                    "requires_human_approval": True,
                }
            )
            remaining -= transfer_qty
            rx["deficit"] -= transfer_qty

    has_full_real = bool(hospital_plans) and all(not row["is_synthetic_forecast"] for row in hospital_plans)
    return {
        "planning_disclaimer": metrics.get(
            "planning_disclaimer",
            "Planning aid for human review only — not an automatic medical or procurement decision.",
        ),
        "is_synthetic": not has_full_real,
        "total_real_outcomes_ingested": len(outcomes),
        "selected_model": metrics.get("selected_model"),
        "hospital_plans": hospital_plans,
        "redistribution_suggestions": redistribution_suggestions,
        "pre_monsoon_surge_alerts": pre_monsoon_surge_alerts,
    }
