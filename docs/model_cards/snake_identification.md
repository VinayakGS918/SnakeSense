# Model Card: SnakeSense Optional Snake Species Classifier (Phase 2)

## Model Details
- **Architecture:** `VenomAwareSnakeClassifier` — `convnext_tiny` or `efficientnet_b0` backbone (`timm` with `torchvision` fallback) featuring a primary Indian snake species classification head (28 major Indian species) and an auxiliary binary venom-awareness head (`venomous` vs `non_venomous`).
- **Calibration & Abstain:** Post-hoc temperature scaling (`TemperatureScaler`) fitted on validation logits to minimize NLL and reduce Expected Calibration Error (ECE). Predictions whose calibrated top-1 confidence falls below `abstain_threshold` (default `0.40`) return `"uncertain / unknown"`.
- **Export:** PyTorch checkpoint (`weights.pt`) and optional ONNX export (`ml/snake_id/export_onnx.py`).

## Intended Use
- **Primary Intended Use:** Optional, informational visual aid to display top-3 calibrated Indian snake candidates when a user chooses to upload an already-captured image.
- **Strictly Out-of-Scope Uses:**
  - Must **never** be used to decide whether to go to a hospital.
  - Must **never** be used to choose antivenom, select treatment, or rule out envenomation.
  - Must **never** replace clinical observation (e.g., 20-minute whole blood clotting test, neurotoxicity checks) performed by physicians.

## Training & Evaluation Data
- **Supported Sources:**
  1. SnakeCLEF filtered to Indian species
  2. Indian Snakes Dataset (Zenodo)
  3. Optional Roboflow exports
  4. Clearly labelled synthetic image fixture (`ml/snake_id/prepare_dataset.py --generate-synthetic`) for CI verification only.
- **Leakage Prevention:** `prepare_dataset.py` enforces exact SHA-256 deduplication, perceptual dHash near-duplicate filtering, license manifest logging (`license_manifest.json`), and strict **observation-level** `train / val / test` splitting via `GroupShuffleSplit` so multiple photos of the same sighting never cross splits.

## Metrics Tracked
`ml/snake_id/evaluate.py` logs the following metrics (to MLflow when configured and JSON artifacts):
- Top-1 & Top-3 accuracy
- Macro-F1 across species
- Venomous vs. harmless confusion matrix & venomous sensitivity (recall)
- Expected Calibration Error (ECE) before and after temperature scaling
- Per-species precision, recall, F1, and support

## Mandatory Safety & UI Controls
- Every API response from `POST /api/v1/identify` and every identification screen displays the fixed banner:
  > *"Do not wait for identification. Go to the hospital now. This result must not be used to choose treatment."*
- Identification is never a prerequisite for incident reporting, hospital search, or first-aid guidance.

## Limitations
- Poor lighting, motion blur, partial snake visibility, juvenile colour variants, and mimicry (e.g., harmless Wolf Snake vs. Common Krait) can cause misclassifications.
- Models trained on the synthetic CI fixture are **not clinically valid** and are explicitly flagged `trained_on_synthetic_data: true`.
