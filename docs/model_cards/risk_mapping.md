# Model Card: SnakeSense Seasonal & Spatial Risk Mapping (Phase 3)

## Model Details
- **Models Compared:** Poisson / Negative-Binomial Generalized Linear Model baseline vs. LightGBM Poisson regressor (`HistGradientBoostingRegressor(loss="poisson")` fallback when `lightgbm` is absent).
- **Features:** Monthly rainfall (mm), ambient temperature, relative humidity, monsoon indicator, cyclical month (`sin`/`cos`), grid-cell population density, rural share, and reporting coverage score.
- **Validation:** 3-fold expanding-window temporal cross-validation (`TimeSeriesSplit`) with per-district MAE/RMSE and overall calibration ratio (`sum(predicted) / sum(observed)`).

## Intended Use
- Public health planning, seasonal awareness, and pre-positioning outreach across aggregated ~0.15° spatial grid cells.
- **Out-of-Scope:** Must never be used to deny hospital stock or expose individual victim locations.

## Privacy & Uncertainty Controls
- **No Individual Coordinates:** Outputs strictly aggregated GeoJSON `Polygon` grid cells.
- **Coverage & Uncertainty:** Every cell displays `reporting_coverage_score` and widened 95% uncertainty bounds (`uncertainty_low_95`, `uncertainty_high_95`) where reporting coverage is low.
- **Synthetic Data Disclosure:** When historical state surveillance data is unavailable, the pipeline generates clearly labelled synthetic counts (`is_synthetic: true`) calibrated to Indian monsoon and rural incidence patterns.
