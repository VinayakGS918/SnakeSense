"""Phase 3 Risk Mapping model comparison: Poisson/Negative-Binomial GLM vs LightGBM with Time-Based CV.

Reports calibration, MAE/RMSE by district/region, and exports aggregated GeoJSON risk layers.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import PoissonRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.model_selection import TimeSeriesSplit
from sklearn.preprocessing import StandardScaler

from ml.risk_map.pipeline import generate_synthetic_risk_panel

FEATURE_COLS = [
    "rainfall_mm",
    "avg_temp_c",
    "humidity_pct",
    "monsoon_flag",
    "sin_month",
    "cos_month",
    "population_density_per_km2",
    "rural_share",
    "reporting_coverage_score",
]


def _fit_predict_glm(X_train: np.ndarray, y_train: np.ndarray, X_val: np.ndarray) -> tuple[np.ndarray, str]:
    try:
        import statsmodels.api as sm

        X_tr_sm = sm.add_constant(X_train, has_constant="add")
        X_va_sm = sm.add_constant(X_val, has_constant="add")
        model = sm.GLM(y_train, X_tr_sm, family=sm.families.NegativeBinomial()).fit()
        preds = np.clip(model.predict(X_va_sm), 0.05, None)
        return preds, "statsmodels_negative_binomial"
    except Exception:
        scaler = StandardScaler()
        X_tr_s = scaler.fit_transform(X_train)
        X_va_s = scaler.transform(X_val)
        reg = PoissonRegressor(alpha=1.0, max_iter=500)
        reg.fit(X_tr_s, y_train)
        preds = np.clip(reg.predict(X_va_s), 0.05, None)
        return preds, "sklearn_poisson_glm"


def _fit_predict_gbm(X_train: np.ndarray, y_train: np.ndarray, X_val: np.ndarray) -> tuple[np.ndarray, str]:
    try:
        import lightgbm as lgb

        model = lgb.LGBMRegressor(
            objective="poisson",
            n_estimators=120,
            learning_rate=0.05,
            num_leaves=15,
            random_state=42,
            verbose=-1,
        )
        model.fit(X_train, y_train)
        preds = np.clip(model.predict(X_val), 0.05, None)
        return preds, "lightgbm_poisson"
    except ImportError:
        model = HistGradientBoostingRegressor(
            loss="poisson",
            max_iter=120,
            learning_rate=0.05,
            max_leaf_nodes=15,
            random_state=42,
        )
        model.fit(X_train, y_train)
        preds = np.clip(model.predict(X_val), 0.05, None)
        return preds, "hist_gbm_poisson_fallback"


def _risk_level(pred_count: float) -> str:
    if pred_count >= 7.0:
        return "very_high"
    if pred_count >= 4.5:
        return "high"
    if pred_count >= 2.2:
        return "moderate"
    return "low"


def _coverage_tier(score: float) -> str:
    if score >= 0.8:
        return "high_coverage"
    if score >= 0.6:
        return "moderate_coverage"
    return "low_coverage_high_uncertainty"


def train_compare_and_export(artifact_dir: Path, months: int = 36) -> dict:
    artifact_dir.mkdir(parents=True, exist_ok=True)
    df = generate_synthetic_risk_panel(num_months=months)
    df = df.sort_values(["year", "month", "cell_id"]).reset_index(drop=True)

    unique_ym = sorted(df["year_month"].unique())
    tscv = TimeSeriesSplit(n_splits=3)

    oof_rows: list[pd.DataFrame] = []
    glm_name = ""
    gbm_name = ""

    for train_ym_idx, val_ym_idx in tscv.split(unique_ym):
        train_yms = {unique_ym[i] for i in train_ym_idx}
        val_yms = {unique_ym[i] for i in val_ym_idx}

        tr_df = df[df["year_month"].isin(train_yms)]
        va_df = df[df["year_month"].isin(val_yms)].copy()

        X_tr = tr_df[FEATURE_COLS].to_numpy(dtype=np.float64)
        y_tr = tr_df["observed_incidents"].to_numpy(dtype=np.float64)
        X_va = va_df[FEATURE_COLS].to_numpy(dtype=np.float64)

        glm_pred, glm_name = _fit_predict_glm(X_tr, y_tr, X_va)
        gbm_pred, gbm_name = _fit_predict_gbm(X_tr, y_tr, X_va)

        va_df["pred_glm"] = glm_pred
        va_df["pred_gbm"] = gbm_pred
        oof_rows.append(va_df)

    oof_df = pd.concat(oof_rows, ignore_index=True)
    y_true = oof_df["observed_incidents"].to_numpy()
    p_glm = oof_df["pred_glm"].to_numpy()
    p_gbm = oof_df["pred_gbm"].to_numpy()

    glm_mae = float(mean_absolute_error(y_true, p_glm))
    glm_rmse = float(root_mean_squared_error(y_true, p_glm))
    gbm_mae = float(mean_absolute_error(y_true, p_gbm))
    gbm_rmse = float(root_mean_squared_error(y_true, p_gbm))

    glm_cal_ratio = float(np.sum(p_glm) / max(1.0, np.sum(y_true)))
    gbm_cal_ratio = float(np.sum(p_gbm) / max(1.0, np.sum(y_true)))

    # Regional breakdown
    by_region: dict[str, dict] = {}
    for district, grp in oof_df.groupby("district"):
        yt = grp["observed_incidents"].to_numpy()
        by_region[str(district)] = {
            "samples": int(len(grp)),
            "mean_observed": round(float(np.mean(yt)), 2),
            "glm_mae": round(float(mean_absolute_error(yt, grp["pred_glm"])), 3),
            "gbm_mae": round(float(mean_absolute_error(yt, grp["pred_gbm"])), 3),
            "glm_rmse": round(float(root_mean_squared_error(yt, grp["pred_glm"])), 3),
            "gbm_rmse": round(float(root_mean_squared_error(yt, grp["pred_gbm"])), 3),
            "coverage_score_mean": round(float(grp["reporting_coverage_score"].mean()), 2),
        }

    # Fit final models on full panel to produce 12-month seasonal aggregated GeoJSON layers
    X_all = df[FEATURE_COLS].to_numpy(dtype=np.float64)
    y_all = df["observed_incidents"].to_numpy(dtype=np.float64)

    # Latest 12 months feature averages per (month, cell_id)
    latest_year = df["year"].max()
    latest_df = df[df["year"] == latest_year].copy()
    X_latest = latest_df[FEATURE_COLS].to_numpy(dtype=np.float64)
    final_glm_preds, _ = _fit_predict_glm(X_all, y_all, X_latest)
    final_gbm_preds, _ = _fit_predict_gbm(X_all, y_all, X_latest)

    latest_df["pred_glm"] = final_glm_preds
    latest_df["pred_gbm"] = final_gbm_preds

    # Choose best model by time-CV MAE
    winner = "gbm" if gbm_mae <= glm_mae else "glm"
    latest_df["predicted_risk_count"] = np.round(
        latest_df["pred_gbm"] if winner == "gbm" else latest_df["pred_glm"], 2
    )

    # Residual dispersion for uncertainty intervals (widened when reporting coverage is lower)
    resid_std = float(np.std(y_true - (p_gbm if winner == "gbm" else p_glm)))

    layers_by_month: dict[str, dict] = {}
    for month_val, m_grp in latest_df.groupby("month"):
        features = []
        for _, row in m_grp.iterrows():
            pred = float(row["predicted_risk_count"])
            cov = float(row["reporting_coverage_score"])
            # Lower coverage widens uncertainty band
            half_width = max(0.8, resid_std * 1.96 * (1.5 - 0.5 * cov))
            ci_low = round(max(0.0, pred - half_width), 2)
            ci_high = round(pred + half_width, 2)

            lat = float(row["centroid_lat"])
            lon = float(row["centroid_lon"])
            d = float(row["half_deg"])
            # Polygon coordinates [lon, lat]
            poly = [
                [
                    [round(lon - d, 4), round(lat - d, 4)],
                    [round(lon + d, 4), round(lat - d, 4)],
                    [round(lon + d, 4), round(lat + d, 4)],
                    [round(lon - d, 4), round(lat + d, 4)],
                    [round(lon - d, 4), round(lat - d, 4)],
                ]
            ]
            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Polygon", "coordinates": poly},
                    "properties": {
                        "cell_id": row["cell_id"],
                        "district": row["district"],
                        "month": int(month_val),
                        "centroid_lat": lat,
                        "centroid_lon": lon,
                        "predicted_incidents": pred,
                        "uncertainty_low_95": ci_low,
                        "uncertainty_high_95": ci_high,
                        "risk_level": _risk_level(pred),
                        "reporting_coverage_score": cov,
                        "coverage_tier": _coverage_tier(cov),
                        "rainfall_mm": float(row["rainfall_mm"]),
                        "is_synthetic": True,
                    },
                }
            )
        layers_by_month[str(int(month_val))] = {
            "type": "FeatureCollection",
            "month": int(month_val),
            "is_synthetic": True,
            "synthetic_notice": (
                "SYNTHETIC DATA: Calibrated to seasonal and rural epidemiology patterns; "
                "not real victim surveillance data."
            ),
            "features": features,
        }

    metrics = {
        "evaluation_scheme": "TimeSeriesSplit (3 expanding temporal folds)",
        "is_synthetic": True,
        "selected_model": gbm_name if winner == "gbm" else glm_name,
        "models": {
            glm_name: {
                "mae": round(glm_mae, 4),
                "rmse": round(glm_rmse, 4),
                "calibration_pred_to_obs_ratio": round(glm_cal_ratio, 4),
            },
            gbm_name: {
                "mae": round(gbm_mae, 4),
                "rmse": round(gbm_rmse, 4),
                "calibration_pred_to_obs_ratio": round(gbm_cal_ratio, 4),
            },
        },
        "by_region": by_region,
    }

    (artifact_dir / "risk_layers.json").write_text(json.dumps(layers_by_month, indent=2), encoding="utf-8")
    (artifact_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact-dir", type=Path, default=Path("ml/risk_map/artifacts"))
    parser.add_argument("--months", type=int, default=36)
    args = parser.parse_args()
    res = train_compare_and_export(args.artifact_dir, months=args.months)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
