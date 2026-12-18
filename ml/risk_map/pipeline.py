"""Phase 3 Risk Mapping data pipeline: district/grid-cell monthly aggregation + seasonal/weather/population features.

SAFETY NOTE: Never outputs individual victim coordinates; aggregates strictly to spatial grid cells.
SYNTHETIC DATA NOTICE: When real epidemiological surveillance data is unavailable, generates clearly
labelled synthetic data calibrated to Indian monsoon & rural-agricultural seasonality.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

# Representative grid cells across southern Karnataka districts (approx 0.15° x 0.15° cells)
GRID_CELL_DEFINITIONS = [
    {
        "cell_id": "BLR-N1", "district": "Bengaluru Urban",
        "lat": 13.05, "lon": 77.55, "pop_density": 4200, "rural_share": 0.12, "coverage": 0.92, "base_rate": 1.1,
    },
    {
        "cell_id": "BLR-S1", "district": "Bengaluru Urban",
        "lat": 12.90, "lon": 77.60, "pop_density": 3800, "rural_share": 0.18, "coverage": 0.90, "base_rate": 1.3,
    },
    {
        "cell_id": "RMG-W1", "district": "Ramanagara",
        "lat": 12.72, "lon": 77.28, "pop_density": 480, "rural_share": 0.72, "coverage": 0.68, "base_rate": 3.4,
    },
    {
        "cell_id": "RMG-S1", "district": "Ramanagara",
        "lat": 12.55, "lon": 77.42, "pop_density": 390, "rural_share": 0.79, "coverage": 0.61, "base_rate": 3.9,
    },
    {
        "cell_id": "MND-C1", "district": "Mandya",
        "lat": 12.52, "lon": 76.90, "pop_density": 620, "rural_share": 0.81, "coverage": 0.76, "base_rate": 4.6,
    },
    {
        "cell_id": "MND-E1", "district": "Mandya",
        "lat": 12.60, "lon": 77.05, "pop_density": 540, "rural_share": 0.84, "coverage": 0.64, "base_rate": 4.2,
    },
    {
        "cell_id": "MYS-C1", "district": "Mysuru",
        "lat": 12.31, "lon": 76.65, "pop_density": 950, "rural_share": 0.56, "coverage": 0.85, "base_rate": 3.1,
    },
    {
        "cell_id": "MYS-W1", "district": "Mysuru",
        "lat": 12.25, "lon": 76.45, "pop_density": 410, "rural_share": 0.86, "coverage": 0.52, "base_rate": 4.4,
    },
    {
        "cell_id": "TMK-C1", "district": "Tumakuru",
        "lat": 13.34, "lon": 77.11, "pop_density": 520, "rural_share": 0.77, "coverage": 0.69, "base_rate": 3.5,
    },
    {
        "cell_id": "TMK-N1", "district": "Tumakuru",
        "lat": 13.52, "lon": 76.95, "pop_density": 330, "rural_share": 0.88, "coverage": 0.45, "base_rate": 3.8,
    },
]

# Monsoon & harvest seasonality weights (June-Sept peak, Oct-Nov secondary harvest peak)
SEASONAL_MULTIPLIERS = {
    1: 0.48,
    2: 0.52,
    3: 0.68,
    4: 0.82,
    5: 1.05,
    6: 1.55,
    7: 1.85,
    8: 1.78,
    9: 1.62,
    10: 1.38,
    11: 1.08,
    12: 0.58,
}

RAINFALL_BY_MONTH_MM = {
    1: 4.0,
    2: 6.0,
    3: 15.0,
    4: 45.0,
    5: 105.0,
    6: 185.0,
    7: 245.0,
    8: 220.0,
    9: 195.0,
    10: 145.0,
    11: 65.0,
    12: 14.0,
}


@dataclass
class GridCellMonthRecord:
    year: int
    month: int
    year_month: str
    cell_id: str
    district: str
    centroid_lat: float
    centroid_lon: float
    half_deg: float
    rainfall_mm: float
    avg_temp_c: float
    humidity_pct: float
    monsoon_flag: int
    sin_month: float
    cos_month: float
    population_density_per_km2: float
    rural_share: float
    reporting_coverage_score: float
    observed_incidents: int
    is_synthetic: bool = True


def generate_synthetic_risk_panel(
    start_year: int = 2023,
    num_months: int = 36,
    seed: int = 42,
) -> pd.DataFrame:
    """
    Generate clearly labelled SYNTHETIC monthly snakebite counts per grid cell
    calibrated to published Indian seasonal & rural incidence patterns.
    """
    rng = np.random.default_rng(seed)
    records: list[dict] = []

    for step in range(num_months):
        year = start_year + (step // 12)
        month = (step % 12) + 1
        ym = f"{year:04d}-{month:02d}"
        monsoon = 1 if month in (6, 7, 8, 9, 10) else 0
        sin_m = math.sin(2.0 * math.pi * month / 12.0)
        cos_m = math.cos(2.0 * math.pi * month / 12.0)

        for cell in GRID_CELL_DEFINITIONS:
            rain = max(0.0, RAINFALL_BY_MONTH_MM[month] * (0.85 + 0.3 * rng.random()))
            temp = 24.0 + 4.5 * math.sin(2.0 * math.pi * (month - 2) / 12.0) + rng.normal(0.0, 0.8)
            humidity = min(96.0, max(38.0, 52.0 + 0.16 * rain + rng.normal(0.0, 3.0)))

            # Expected rate driven by rural share, rainfall, seasonal multiplier, and reporting coverage
            season_mult = SEASONAL_MULTIPLIERS[month]
            rain_effect = 1.0 + (rain / 250.0) * 0.45
            rural_effect = 0.7 + 1.1 * cell["rural_share"]
            expected_true = cell["base_rate"] * season_mult * rain_effect * rural_effect
            expected_observed = max(0.15, expected_true * (0.55 + 0.45 * cell["coverage"]))

            # Overdispersed negative-binomial-like draw via Gamma-Poisson mixture
            gamma_rate = rng.gamma(shape=4.0, scale=expected_observed / 4.0)
            count = int(rng.poisson(lam=gamma_rate))

            rec = GridCellMonthRecord(
                year=year,
                month=month,
                year_month=ym,
                cell_id=cell["cell_id"],
                district=cell["district"],
                centroid_lat=cell["lat"],
                centroid_lon=cell["lon"],
                half_deg=0.075,
                rainfall_mm=round(float(rain), 1),
                avg_temp_c=round(float(temp), 1),
                humidity_pct=round(float(humidity), 1),
                monsoon_flag=monsoon,
                sin_month=round(sin_m, 4),
                cos_month=round(cos_m, 4),
                population_density_per_km2=float(cell["pop_density"]),
                rural_share=float(cell["rural_share"]),
                reporting_coverage_score=float(cell["coverage"]),
                observed_incidents=count,
                is_synthetic=True,
            )
            records.append(asdict(rec))

    return pd.DataFrame(records)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Phase 3 synthetic risk mapping panel.")
    parser.add_argument("--output-csv", type=Path, default=Path("ml/risk_map/artifacts/risk_panel.csv"))
    parser.add_argument("--months", type=int, default=36)
    args = parser.parse_args()

    df = generate_synthetic_risk_panel(num_months=args.months)
    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output_csv, index=False)
    print(json.dumps({"rows": len(df), "cells": df["cell_id"].nunique(), "is_synthetic": True}, indent=2))


if __name__ == "__main__":
    main()
