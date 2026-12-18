"""Phase 3 Risk Mapping service serving strictly aggregated GeoJSON risk layers (never victim coordinates)."""

from __future__ import annotations

import json
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.outcome import CaseOutcome

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def _artifacts_dir() -> Path:
    candidates = [
        _REPO_ROOT / "ml" / "risk_map" / "artifacts",
        Path("/app/ml/risk_map/artifacts"),
    ]
    for c in candidates:
        if (c / "risk_layers.json").exists():
            return c
    return candidates[0]


@lru_cache(maxsize=1)
def _load_or_generate_artifacts() -> tuple[dict[str, Any], dict[str, Any]]:
    art_dir = _artifacts_dir()
    layers_path = art_dir / "risk_layers.json"
    metrics_path = art_dir / "metrics.json"

    if not layers_path.exists() or not metrics_path.exists():
        from ml.risk_map.train_compare import train_compare_and_export

        train_compare_and_export(art_dir, months=36)

    layers = json.loads(layers_path.read_text(encoding="utf-8"))
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    return layers, metrics


def get_risk_geojson_for_month(
    month: int,
    district: str | None = None,
    db: Session | None = None,
) -> dict[str, Any]:
    layers, _ = _load_or_generate_artifacts()
    layer = layers.get(str(month))
    if not layer:
        return {
            "type": "FeatureCollection",
            "month": month,
            "is_synthetic": True,
            "synthetic_notice": "SYNTHETIC DATA",
            "features": [],
        }

    outcomes_by_district: Counter[str] = Counter()
    if db is not None:
        for o in db.scalars(select(CaseOutcome)).all():
            outcomes_by_district[o.district.strip().lower()] += 1

    raw_features = layer["features"]
    if district:
        d_low = district.strip().lower()
        raw_features = [f for f in raw_features if d_low in f["properties"]["district"].lower()]

    features = []
    for f in raw_features:
        props = dict(f["properties"])
        d_key = str(props.get("district", "")).strip().lower()
        real_count = outcomes_by_district.get(d_key, 0)
        props["real_outcomes_count"] = real_count
        props["data_coverage"] = "real_blended" if real_count >= 5 else "synthetic_baseline"
        features.append({**f, "properties": props})

    total_real = sum(outcomes_by_district.values())
    notice = layer["synthetic_notice"]
    if total_real > 0:
        notice = (
            f"{layer['synthetic_notice']} | {total_real} anonymized real case outcome(s) blended; "
            "synthetic notice remains until real reports cover every region."
        )

    return {
        "type": "FeatureCollection",
        "month": layer["month"],
        "is_synthetic": layer["is_synthetic"],
        "synthetic_notice": notice,
        "total_real_outcomes": total_real,
        "features": features,
    }


def get_risk_model_metrics() -> dict[str, Any]:
    _, metrics = _load_or_generate_artifacts()
    return metrics
