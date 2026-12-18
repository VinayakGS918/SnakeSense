# Model Card: SnakeSense Antivenom Demand Forecasting & Redistribution (Phase 4)

## Model Details
- **Models Compared:** Seasonal Naive ($y_{t-12}$), SARIMA / Seasonal Ridge baseline, and LightGBM with lag & rainfall features (`lag_1`, `lag_2`, `lag_3`, `lag_12`, `rolling_mean_3`, `rainfall_mm`, `sin_month`, `cos_month`; `HistGradientBoostingRegressor` fallback when `lightgbm` is absent).
- **Evaluation:** Rolling-origin evaluation across the final 10 monthly origins per hospital, reporting WAPE, MAPE, MAE, and empirical 95% prediction intervals.

## Intended Use
- Administrative supply-chain planning aid for hospital pharmacy coordinators and district health officers:
  - Suggested next-month safety stock (`1.65 * residual_std`) and reorder quantities.
  - Expiry-aware redistribution suggestions pairing hospitals holding batches expiring within 45 days with nearby deficit hospitals.
- **Strictly Out-of-Scope:** Must **never** trigger automatic procurement orders, override clinical emergency judgment, or prescribe antivenom to individual patients.

## Data & Limitations
- Uses clearly labelled **synthetic monthly consumption series** (`is_synthetic: true`) calibrated with seasonality, rainfall effects, noise, and occasional demand spikes until real hospital ERP consumption logs are connected.
- Sudden local snakebite clusters can exceed historical upper prediction intervals; human review is mandatory.
