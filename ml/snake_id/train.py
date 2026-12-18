"""Training, class-balanced sampling, temperature-scaling calibration, and MLflow logging for Phase 2."""

from __future__ import annotations

import argparse
import copy
import csv
import json
from collections import Counter
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler
from torchvision import transforms

from ml.snake_id.calibration import TemperatureScaler
from ml.snake_id.evaluate import compute_evaluation_metrics
from ml.snake_id.model import VenomAwareSnakeClassifier
from ml.snake_id.species_catalog import INDIAN_SNAKE_CATALOG

SPECIES_IDS = [s.species_id for s in INDIAN_SNAKE_CATALOG]
SPECIES_TO_IDX = {sid: idx for idx, sid in enumerate(SPECIES_IDS)}


class SnakeManifestDataset(Dataset):
    def __init__(self, rows: list[dict], image_size: int = 224, augment: bool = False) -> None:
        self.rows = rows
        if augment:
            ops = [
                transforms.RandomResizedCrop(image_size, scale=(0.65, 1.0), ratio=(0.8, 1.25)),
                transforms.RandomHorizontalFlip(),
                transforms.RandomRotation(degrees=15),
                transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.15),
            ]
        else:
            ops = [transforms.Resize((image_size, image_size))]
        ops.extend(
            [
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
            ]
        )
        self.tf = transforms.Compose(ops)

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, int, int]:
        row = self.rows[idx]
        with Image.open(row["image_path"]) as img:
            x = self.tf(img.convert("RGB"))
        y_species = SPECIES_TO_IDX[row["species_id"]]
        y_venom = int(row["venom_label"])
        return x, y_species, y_venom


def _collect_logits(
    model: VenomAwareSnakeClassifier, loader: DataLoader, device: torch.device
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
    model.eval()
    sp_logits_all, vn_logits_all, sp_labels_all, vn_labels_all = [], [], [], []
    with torch.no_grad():
        for x, y_sp, y_vn in loader:
            x = x.to(device)
            sp_l, vn_l = model(x)
            sp_logits_all.append(sp_l.cpu())
            vn_logits_all.append(vn_l.cpu())
            sp_labels_all.append(y_sp)
            vn_labels_all.append(y_vn)
    if not sp_logits_all:
        return torch.empty(0), torch.empty(0), torch.empty(0, dtype=torch.long), torch.empty(0, dtype=torch.long)
    return (
        torch.cat(sp_logits_all, dim=0),
        torch.cat(vn_logits_all, dim=0),
        torch.cat(sp_labels_all, dim=0),
        torch.cat(vn_labels_all, dim=0),
    )


def train_and_evaluate(
    manifest_csv: Path,
    artifact_dir: Path,
    backbone: str = "efficientnet_b0",
    pretrained: bool = False,
    epochs: int = 3,
    batch_size: int = 16,
    lr: float = 8e-4,
    image_size: int = 128,
    abstain_threshold: float = 0.45,
    is_synthetic: bool = False,
) -> dict:
    artifact_dir.mkdir(parents=True, exist_ok=True)
    with manifest_csv.open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))

    train_rows = [r for r in rows if r["split"] == "train"]
    val_rows = [r for r in rows if r["split"] == "val"] or train_rows[: max(1, len(train_rows) // 4)]
    test_rows = [r for r in rows if r["split"] == "test"] or val_rows

    train_ds = SnakeManifestDataset(train_rows, image_size=image_size, augment=True)
    val_ds = SnakeManifestDataset(val_rows, image_size=image_size, augment=False)
    test_ds = SnakeManifestDataset(test_rows, image_size=image_size, augment=False)

    # Class-balanced sampling across all species
    counts = Counter(r["species_id"] for r in train_rows)
    sample_weights = [1.0 / max(1, counts[r["species_id"]]) for r in train_rows]
    sampler = WeightedRandomSampler(sample_weights, num_samples=len(train_rows), replacement=True)

    train_loader = DataLoader(train_ds, batch_size=batch_size, sampler=sampler)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)
    test_loader = DataLoader(test_ds, batch_size=batch_size, shuffle=False)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = VenomAwareSnakeClassifier(
        num_species=len(SPECIES_IDS),
        backbone_name=backbone,
        pretrained=pretrained,
    ).to(device)

    # Freeze early low-level edge/texture filters when using pretrained weights to speed up CPU
    # fine-tuning and reduce overfitting on real wildlife photos.
    if pretrained and hasattr(model.backbone, "features"):
        n_blocks = len(model.backbone.features)
        freeze_until = max(4, n_blocks - 2)
        for idx, block in enumerate(model.backbone.features):
            if idx < freeze_until:
                for p in block.parameters():
                    p.requires_grad = False

    trainable_backbone_params = [p for p in model.backbone.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(
        [
            {"params": trainable_backbone_params, "lr": lr * 0.35},
            {"params": model.species_head.parameters(), "lr": lr},
            {"params": model.venom_head.parameters(), "lr": lr},
        ],
        weight_decay=5e-3,
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(1, epochs))
    ce_species = nn.CrossEntropyLoss(label_smoothing=0.08)
    ce_venom = nn.CrossEntropyLoss()

    best_val_acc = -1.0
    best_state = copy.deepcopy(model.state_dict())

    for epoch in range(epochs):
        model.train()
        total_loss = 0.0
        for x, y_sp, y_vn in train_loader:
            x, y_sp, y_vn = x.to(device), y_sp.to(device), y_vn.to(device)
            optimizer.zero_grad()
            sp_logits, vn_logits = model(x)
            loss = ce_species(sp_logits, y_sp) + 0.35 * ce_venom(vn_logits, y_vn)
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item())
        scheduler.step()

        val_sp_l, _, val_sp_y, _ = _collect_logits(model, val_loader, device)
        val_acc = float((val_sp_l.argmax(dim=1) == val_sp_y).float().mean().item()) if len(val_sp_y) > 0 else 0.0
        if val_acc >= best_val_acc:
            best_val_acc = val_acc
            best_state = copy.deepcopy(model.state_dict())
        print(
            f"Epoch {epoch + 1}/{epochs} | loss={total_loss / max(1, len(train_loader)):.4f} | val_acc={val_acc:.4f}",
            flush=True,
        )

    model.load_state_dict(best_state)

    # Post-hoc temperature scaling on validation logits
    val_sp_logits, _, val_sp_labels, _ = _collect_logits(model, val_loader, device)
    scaler = TemperatureScaler(initial_temp=1.2)
    temperature = scaler.fit(val_sp_logits, val_sp_labels)

    # Test evaluation
    test_sp_logits, test_vn_logits, test_sp_labels, test_vn_labels = _collect_logits(model, test_loader, device)
    uncal_probs = F.softmax(test_sp_logits, dim=-1).numpy()
    cal_probs = F.softmax(test_sp_logits / max(temperature, 0.1), dim=-1).numpy()
    vn_probs = F.softmax(test_vn_logits / max(temperature, 0.1), dim=-1).numpy()

    metrics = compute_evaluation_metrics(
        species_probs_uncalibrated=uncal_probs,
        species_probs_calibrated=cal_probs,
        species_labels=test_sp_labels.numpy(),
        venom_probs=vn_probs,
        venom_labels=test_vn_labels.numpy(),
        species_ids=SPECIES_IDS,
        abstain_threshold=abstain_threshold,
    )
    metrics["temperature"] = round(temperature, 4)
    metrics["backbone"] = backbone
    metrics["best_val_accuracy"] = round(best_val_acc, 4)
    metrics["trained_on_synthetic_data"] = is_synthetic

    weights_path = artifact_dir / "weights.pt"
    compact_state = {
        k: (v.half() if v.is_floating_point() else v)
        for k, v in model.state_dict().items()
    }
    torch.save(
        {
            "state_dict": compact_state,
            "backbone": backbone,
            "species_ids": SPECIES_IDS,
            "image_size": image_size,
            "temperature": temperature,
            "abstain_threshold": abstain_threshold,
            "trained_on_synthetic_data": is_synthetic,
        },
        weights_path,
    )

    meta_path = artifact_dir / "model_meta.json"
    meta = {
        "model_version": f"{backbone}-venom-aware-v2",
        "backbone": backbone,
        "num_species": len(SPECIES_IDS),
        "species_ids": SPECIES_IDS,
        "image_size": image_size,
        "temperature": round(temperature, 4),
        "abstain_threshold": abstain_threshold,
        "trained_on_synthetic_data": is_synthetic,
        "weights_path": str(weights_path.resolve()),
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (artifact_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    try:
        import mlflow

        mlflow.set_experiment("snakesense-phase2-snake-id")
        with mlflow.start_run():
            mlflow.log_params(
                {
                    "backbone": backbone,
                    "epochs": epochs,
                    "image_size": image_size,
                    "abstain_threshold": abstain_threshold,
                    "is_synthetic": is_synthetic,
                }
            )
            mlflow.log_metrics(
                {
                    "top1_accuracy": metrics.get("top1_accuracy", 0.0),
                    "top3_accuracy": metrics.get("top3_accuracy", 0.0),
                    "macro_f1": metrics.get("macro_f1", 0.0),
                    "ece_calibrated": metrics.get("ece_calibrated", 0.0),
                    "temperature": temperature,
                }
            )
            mlflow.log_artifact(str(meta_path))
    except ImportError:
        pass

    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Train Phase 2 venom-aware snake classifier.")
    parser.add_argument("--manifest-csv", type=Path, required=True)
    parser.add_argument("--artifact-dir", type=Path, required=True)
    parser.add_argument("--backbone", type=str, default="efficientnet_b0")
    parser.add_argument("--pretrained", action="store_true")
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--lr", type=float, default=8e-4)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--image-size", type=int, default=192)
    parser.add_argument("--abstain-threshold", type=float, default=0.45)
    parser.add_argument("--synthetic", action="store_true")
    args = parser.parse_args()

    res = train_and_evaluate(
        manifest_csv=args.manifest_csv,
        artifact_dir=args.artifact_dir,
        backbone=args.backbone,
        pretrained=args.pretrained,
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
        image_size=args.image_size,
        abstain_threshold=args.abstain_threshold,
        is_synthetic=args.synthetic,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
