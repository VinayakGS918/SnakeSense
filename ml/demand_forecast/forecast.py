"""Phase 4 Demand Forecasting: Seasonal Naive vs SARIMA/Seasonal-Regression vs LightGBM with Lag Features.

Uses rolling-origin evaluation, WAPE, MAPE, and 95% prediction intervals.
All outputs are planning aids for human review — never automatic medical or procurement decisions.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge

from ml.demand_forecast.data import generate_synthetic_consumption_series
from ml.risk_map.pipeline import RAINFALL_BY_MONTH_MM


def _build_lag_features(series_df: pd.DataFrame) -> pd.DataFrame:
    df = series_df.sort_values("step_index").copy()
    df["lag_1"] = df["vials_consumed"].shift(1)
    df["lag_2"] = df["vials_consumed"].shift(2)
    df["lag_3"] = df["vials_consumed"].shift(3)
    df["lag_12"] = df["vials_consumed"].shift(12)
    df["rolling_mean_3"] = df["vials_consumed"].shift(1).rolling(3).mean()
    return df


LAG_FEATURE_COLS = [
    "lag_1",
    "lag_2",
    "lag_3",
    "lag_12",
    "rolling_mean_3",
    "rainfall_mm",
    "sin_month",
    "cos_month",
]


def _predict_seasonal_naive(history: pd.DataFrame) -> float:
    if len(history) >= 12:
        return float(history.iloc[-12]["vials_consumed"])
    return float(history["vials_consumed"].mean())


def _predict_sarima_or_seasonal(history: pd.DataFrame, next_row: pd.Series) -> tuple[float, str]:
    y = history["vials_consumed"].to_numpy(dtype=np.float64)
    try:
        from statsmodels.tsa.statespace.sarimax import SARIMAX

        mod = SARIMAX(y, order=(1, 0, 0), seasonal_order=(1, 0, 0, 12), enforce_stationarity=False, enforce_invertibility=False)
        fit = mod.fit(disp=False)
        pred = float(fit.forecast(steps=1)[0])
        return max(1.0, pred), "sarima"
    except Exception:
        X = history[["sin_month", "cos_month", "rainfall_mm"]].to_numpy(dtype=np.float64)
        reg = Ridge(alpha=1.0)
        reg.fit(X, y)
        X_next = np.array([[next_row["sin_month"], next_row["cos_month"], next_row["rainfall_mm"]]], dtype=np.float64)
        pred = float(reg.predict(X_next)[0])
        return max(1.0, pred), "seasonal_ridge_fallback"


def _predict_gbm_lags(feat_df: pd.DataFrame, origin_step: int) -> tuple[float, str]:
    train_part = feat_df[(feat_df["step_index"] < origin_step)].dropna(subset=LAG_FEATURE_COLS)
    target_row = feat_df[feat_df["step_index"] == origin_step]
    if len(train_part) < 6 or target_row.empty or target_row[LAG_FEATURE_COLS].isna().any().any():
        return float(feat_df[feat_df["step_index"] < origin_step]["vials_consumed"].mean()), "gbm_insufficient_history"

    X_tr = train_part[LAG_FEATURE_COLS].to_numpy(dtype=np.float64)
    y_tr = train_part["vials_consumed"].to_numpy(dtype=np.float64)
    X_te = target_row[LAG_FEATURE_COLS].to_numpy(dtype=np.float64)

    try:
        import lightgbm as lgb

        model = lgb.LGBMRegressor(n_estimators=60, learning_rate=0.08, num_leaves=8, random_state=42, verbose=-1)
        model.fit(X_tr, y_tr)
        return max(1.0, float(model.predict(X_te)[0])), "lightgbm_lags"
    except ImportError:
        model = HistGradientBoostingRegressor(max_iter=60, learning_rate=0.08, max_leaf_nodes=8, random_state=42)
        model.fit(X_tr, y_tr)
        return max(1.0, float(model.predict(X_te)[0])), "hist_gbm_lags_fallback"


def _wape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sum(np.abs(y_true - y_pred)) / max(1e-6, np.sum(np.abs(y_true))))


def _mape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.mean(np.abs(y_true - y_pred) / np.maximum(1.0, np.abs(y_true))))


def run_demand_forecasting(artifact_dir: Path, num_months: int = 36) -> tuple[dict, list[dict]]:
    artifact_dir.mkdir(parents=True, exist_ok=True)
    df = generate_synthetic_consumption_series(num_months=num_months)

    eval_records: list[dict] = []
    sarima_label = "sarima"
    gbm_label = "lightgbm_lags"

    # Rolling-origin evaluation over the last 10 months
    start_eval_step = max(15, num_months - 10)
    for hosp_name, hosp_df in df.groupby("hospital_name"):
        feat_df = _build_lag_features(hosp_df)
        for origin in range(start_eval_step, num_months):
            history = feat_df[feat_df["step_index"] < origin]
            target_row = feat_df[feat_df["step_index"] == origin].iloc[0]

            p_naive = _predict_seasonal_naive(history)
            p_sarima, sarima_label = _predict_sarima_or_seasonal(history, target_row)
            p_gbm, gbm_label = _predict_gbm_lags(feat_df, origin)

            eval_records.append(
                {
                    "hospital_name": str(hosp_name),
                    "step_index": int(origin),
                    "actual": float(target_row["vials_consumed"]),
                    "seasonal_naive": p_naive,
                    "sarima_baseline": p_sarima,
                    "gbm_lags": p_gbm,
                }
            )

    ev_df = pd.DataFrame(eval_records)
    y_true = ev_df["actual"].to_numpy()
    naive_p = ev_df["seasonal_naive"].to_numpy()
    sarima_p = ev_df["sarima_baseline"].to_numpy()
    gbm_p = ev_df["gbm_lags"].to_numpy()

    model_scores = {
        "seasonal_naive": {
            "wape": round(_wape(y_true, naive_p), 4),
            "mape": round(_mape(y_true, naive_p), 4),
            "mae": round(float(np.mean(np.abs(y_true - naive_p))), 2),
            "resid_std": round(float(np.std(y_true - naive_p)), 2),
        },
        sarima_label: {
            "wape": round(_wape(y_true, sarima_p), 4),
            "mape": round(_mape(y_true, sarima_p), 4),
            "mae": round(float(np.mean(np.abs(y_true - sarima_p))), 2),
            "resid_std": round(float(np.std(y_true - sarima_p)), 2),
        },
        gbm_label: {
            "wape": round(_wape(y_true, gbm_p), 4),
            "mape": round(_mape(y_true, gbm_p), 4),
            "mae": round(float(np.mean(np.abs(y_true - gbm_p))), 2),
            "resid_std": round(float(np.std(y_true - gbm_p)), 2),
        },
    }

    best_model_name = min(model_scores, key=lambda k: model_scores[k]["wape"])
    best_std = max(2.0, model_scores[best_model_name]["resid_std"])

    # Forecast next month (step = num_months) per hospital
    next_month = (num_months % 12) + 1
    next_sin = math.sin(2.0 * math.pi * next_month / 12.0)
    next_cos = math.cos(2.0 * math.pi * next_month / 12.0)
    next_rain = RAINFALL_BY_MONTH_MM[next_month]

    hospital_forecasts: list[dict] = []
    for hosp_name, hosp_df in df.groupby("hospital_name"):
        feat_df = _build_lag_features(hosp_df)
        last_step = int(feat_df["step_index"].max())
        next_step = last_step + 1

        # Append future row for feature extraction
        future_row = {
            "hospital_name": hosp_name,
            "district": hosp_df.iloc[0]["district"],
            "step_index": next_step,
            "year": 2026,
            "month": next_month,
            "year_month": f"2026-{next_month:02d}",
            "rainfall_mm": next_rain,
            "sin_month": next_sin,
            "cos_month": next_cos,
            "vials_consumed": np.nan,
        }
        ext_df = _build_lag_features(pd.concat([hosp_df, pd.DataFrame([future_row])], ignore_index=True))
        hist_all = ext_df[ext_df["step_index"] < next_step]
        next_series = ext_df[ext_df["step_index"] == next_step].iloc[0]

        if best_model_name == "seasonal_naive":
            point = _predict_seasonal_naive(hist_all)
        elif best_model_name == sarima_label:
            point, _ = _predict_sarima_or_seasonal(hist_all, next_series)
        else:
            point, _ = _predict_gbm_lags(ext_df, next_step)

        # Hospital-specific residual std from rolling evaluation
        hosp_ev = ev_df[ev_df["hospital_name"] == hosp_name]
        col_key = (
            "seasonal_naive"
            if best_model_name == "seasonal_naive"
            else ("sarima_baseline" if best_model_name == sarima_label else "gbm_lags")
        )
        hosp_std = max(2.0, float(np.std(hosp_ev["actual"] - hosp_ev[col_key])))
        pi_half = 1.96 * hosp_std
        safety_stock = math.ceil(1.65 * hosp_std)

        hospital_forecasts.append(
            {
                "hospital_name": str(hosp_name),
                "district": str(hosp_df.iloc[0]["district"]),
                "forecast_month": f"Next Month (M{next_month:02d})",
                "predicted_vials": round(point, 1),
                "prediction_interval_95": [
                    max(0.0, round(point - pi_half, 1)),
                    round(point + pi_half, 1),
                ],
                "recommended_safety_stock_vials": int(safety_stock),
                "target_stock_level_vials": int(math.ceil(point) + safety_stock),
                "recent_3m_avg_vials": round(float(hosp_df.tail(3)["vials_consumed"].mean()), 1),
                "is_synthetic": True,
            }
        )

    metrics_payload = {
        "evaluation_scheme": f"Rolling-origin evaluation ({num_months - start_eval_step} monthly origins per hospital)",
        "is_synthetic": True,
        "selected_model": best_model_name,
        "best_residual_std": best_std,
        "models": model_scores,
        "planning_disclaimer": (
            "Forecasts, safety stock, and redistribution outputs are planning aids for human review only — "
            "not automatic medical or procurement decisions."
        ),
    }

    (artifact_dir / "metrics.json").write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")
    (artifact_dir / "forecasts.json").write_text(json.dumps(hospital_forecasts, indent=2), encoding="utf-8")
    return metrics_payload, hospital_forecasts


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact-dir", type=Path, default=Path("ml/demand_forecast/artifacts"))
    parser.add_argument("--months", type=int, default=36)
    args = parser.parse_args()
    metrics, forecasts = run_demand_forecasting(args.artifact_dir, num_months=args.months)
    print(json.dumps({"metrics": metrics, "hospital_count": len(forecasts)}, indent=2))


if __name__ == "__main__":
    main()
