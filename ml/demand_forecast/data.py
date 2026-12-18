"""Synthetic monthly ASV vial consumption generator per hospital (Phase 4).

SYNTHETIC DATA NOTICE: All consumption histories generated here are synthetic planning fixtures
incorporating seasonality, rainfall effects, random noise, and occasional demand spikes.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from ml.risk_map.pipeline import RAINFALL_BY_MONTH_MM, SEASONAL_MULTIPLIERS

HOSPITAL_CONSUMPTION_PROFILES = [
    {"hospital_key": "Victoria Hospital & Snakebite Care Unit", "district": "Bengaluru Urban", "base_vials": 22.0, "spike_prob": 0.08},
    {"hospital_key": "St. John's Medical College Hospital", "district": "Bengaluru Urban", "base_vials": 16.0, "spike_prob": 0.06},
    {"hospital_key": "Ramanagara District Hospital", "district": "Ramanagara", "base_vials": 28.0, "spike_prob": 0.10},
    {"hospital_key": "Mandya Institute of Medical Sciences (MIMS)", "district": "Mandya", "base_vials": 36.0, "spike_prob": 0.12},
    {"hospital_key": "Kanakapura Taluk General Hospital", "district": "Ramanagara", "base_vials": 14.0, "spike_prob": 0.08},
    {"hospital_key": "K.R. Hospital (Mysuru Medical College)", "district": "Mysuru", "base_vials": 32.0, "spike_prob": 0.10},
]


def generate_synthetic_consumption_series(
    start_year: int = 2023,
    num_months: int = 36,
    seed: int = 42,
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows: list[dict] = []

    for step in range(num_months):
        year = start_year + (step // 12)
        month = (step % 12) + 1
        ym = f"{year:04d}-{month:02d}"
        season_mult = SEASONAL_MULTIPLIERS[month]
        rain_base = RAINFALL_BY_MONTH_MM[month]

        for prof in HOSPITAL_CONSUMPTION_PROFILES:
            rain = max(0.0, rain_base * (0.85 + 0.3 * rng.random()))
            rain_factor = 1.0 + (rain / 260.0) * 0.35
            noise = float(rng.normal(0.0, 2.5))
            spike = float(rng.integers(12, 26)) if rng.random() < prof["spike_prob"] else 0.0

            vials = max(
                2,
                round(prof["base_vials"] * season_mult * rain_factor + noise + spike),
            )
            rows.append(
                {
                    "hospital_name": prof["hospital_key"],
                    "district": prof["district"],
                    "step_index": step,
                    "year": year,
                    "month": month,
                    "year_month": ym,
                    "rainfall_mm": round(float(rain), 1),
                    "sin_month": round(math.sin(2.0 * math.pi * month / 12.0), 4),
                    "cos_month": round(math.cos(2.0 * math.pi * month / 12.0), 4),
                    "vials_consumed": int(vials),
                    "spike_occurred": spike > 0.0,
                    "is_synthetic": True,
                }
            )

    return pd.DataFrame(rows)


def main() -> None:
    df = generate_synthetic_consumption_series()
    out = Path("ml/demand_forecast/artifacts/synthetic_consumption.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    print(f"Generated {len(df)} synthetic monthly consumption rows -> {out}")


if __name__ == "__main__":
    main()
