import io
from pathlib import Path

from fastapi.testclient import TestClient
from ml.snake_id.prepare_dataset import (
    clean_and_split_manifest,
    generate_synthetic_snake_dataset,
    load_roboflow_dir,
    load_snakeclef_csv,
    load_zenodo_indian_snakes_dir,
)
from ml.snake_id.train import train_and_evaluate
from PIL import Image

from app.services.identification_service import (
    IDENTIFICATION_SAFETY_BANNER,
    clear_model_cache,
)


def test_source_adapters_snakeclef_zenodo_and_roboflow(tmp_path: Path):
    import csv

    img_root = tmp_path / "imgs"
    img_root.mkdir()
    img_a = img_root / "cobra.png"
    img_b = img_root / "us_rattlesnake.png"
    Image.new("RGB", (32, 32), color=(180, 120, 60)).save(img_a)
    Image.new("RGB", (32, 32), color=(90, 90, 90)).save(img_b)

    sc_csv = tmp_path / "snakeclef.csv"
    with sc_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(
            fh, fieldnames=["binomial", "observation_id", "image_path", "country", "license"]
        )
        w.writeheader()
        w.writerow(
            {
                "binomial": "Naja naja",
                "observation_id": "SC-1",
                "image_path": "cobra.png",
                "country": "India",
                "license": "CC-BY-4.0",
            }
        )
        w.writerow(
            {
                "binomial": "Crotalus atrox",
                "observation_id": "SC-2",
                "image_path": "us_rattlesnake.png",
                "country": "USA",
                "license": "CC-BY-4.0",
            }
        )

    sc_recs = load_snakeclef_csv(sc_csv, img_root)
    assert len(sc_recs) == 1
    assert sc_recs[0]["source_dataset"] == "snakeclef_india_filtered"

    zen_dir = tmp_path / "zenodo" / "Daboia_russelii"
    zen_dir.mkdir(parents=True)
    Image.new("RGB", (32, 32), color=(150, 90, 50)).save(zen_dir / "obs10_1.png")
    zen_recs = load_zenodo_indian_snakes_dir(tmp_path / "zenodo")
    assert len(zen_recs) == 1
    assert zen_recs[0]["source_dataset"] == "indian_snakes_zenodo"

    rf_dir = tmp_path / "roboflow" / "train" / "Ptyas_mucosa"
    rf_dir.mkdir(parents=True)
    Image.new("RGB", (32, 32), color=(130, 145, 70)).save(rf_dir / "sample1.rf.abc123.jpg")
    rf_recs = load_roboflow_dir(tmp_path / "roboflow")
    assert len(rf_recs) == 1
    assert rf_recs[0]["source_dataset"] == "roboflow_optional"


def test_dataset_cleaning_dedup_and_observation_split(tmp_path: Path):
    raw_csv = generate_synthetic_snake_dataset(tmp_path, samples_per_species=6, seed=7)
    import csv

    with raw_csv.open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))

    # Inject an exact duplicate + a non-Indian species row
    rows.append(dict(rows[0]))
    rows.append(
        {
            "species": "Crotalus atrox",  # North American species -> filtered out
            "observation_id": "US-OBS-1",
            "image_path": rows[0]["image_path"],
            "source_dataset": "snakeclef_raw",
            "license": "CC-BY-4.0",
        }
    )

    report = clean_and_split_manifest(rows, tmp_path / "cleaned")
    assert report["rejected_breakdown"]["exact_duplicate_sha256"] == 1
    assert report["rejected_breakdown"]["non_indian_or_unknown_species"] == 1

    # Verify observation-level split has zero observation_id leakage across splits
    with (tmp_path / "cleaned" / "cleaned_manifest.csv").open("r", encoding="utf-8") as fh:
        cleaned_rows = list(csv.DictReader(fh))
    obs_splits: dict[str, set[str]] = {}
    for r in cleaned_rows:
        obs_splits.setdefault(r["observation_id"], set()).add(r["split"])
    assert all(len(sp_set) == 1 for sp_set in obs_splits.values())


def test_identify_endpoint_returns_top3_calibration_abstain_and_safety_banner(
    client: TestClient, tmp_path: Path, monkeypatch
):
    raw_csv = generate_synthetic_snake_dataset(tmp_path, samples_per_species=6, seed=11)
    import csv

    with raw_csv.open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    clean_dir = tmp_path / "cleaned"
    clean_and_split_manifest(rows, clean_dir)

    artifact_dir = tmp_path / "artifacts"
    metrics = train_and_evaluate(
        manifest_csv=clean_dir / "cleaned_manifest.csv",
        artifact_dir=artifact_dir,
        backbone="efficientnet_b0",
        pretrained=False,
        epochs=1,
        image_size=64,
        abstain_threshold=0.55,
        is_synthetic=True,
    )
    assert "macro_f1" in metrics
    assert "top3_accuracy" in metrics
    assert "venomous_vs_harmless_confusion_matrix" in metrics
    assert "ece_calibrated" in metrics

    monkeypatch.setenv("SNAKE_ID_WEIGHTS_PATH", str(artifact_dir / "weights.pt"))
    from app.core.config import get_settings

    get_settings.cache_clear()
    clear_model_cache()

    # Upload an image to POST /api/v1/identify
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(180, 120, 60)).save(buf, format="PNG")
    buf.seek(0)

    resp = client.post(
        "/api/v1/identify?lang=kn",
        files={"file": ("snake.png", buf, "image/png")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["safety_banner"] == IDENTIFICATION_SAFETY_BANNER
    assert len(body["top_predictions"]) == 3
    assert body["outcome_status"] in ("confident_top3", "uncertain / unknown")

    # Force high abstain threshold to confirm uncertain / unknown outcome works
    monkeypatch.setenv("SNAKE_ID_ABSTAIN_THRESHOLD", "0.9999")
    get_settings.cache_clear()
    buf.seek(0)
    uncertain_resp = client.post(
        "/api/v1/identify",
        files={"file": ("snake.png", buf, "image/png")},
    )
    assert uncertain_resp.status_code == 200
    ubody = uncertain_resp.json()
    assert ubody["is_uncertain"] is True
    assert ubody["outcome_status"] == "uncertain / unknown"
    assert ubody["safety_banner"] == IDENTIFICATION_SAFETY_BANNER

    get_settings.cache_clear()
    clear_model_cache()
