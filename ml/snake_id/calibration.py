"""Temperature scaling calibration, ECE calculation, and abstain thresholding."""

from __future__ import annotations

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


class TemperatureScaler(nn.Module):
    """Post-hoc temperature scaling for calibrated multi-class confidence."""

    def __init__(self, initial_temp: float = 1.0) -> None:
        super().__init__()
        self.log_temp = nn.Parameter(torch.tensor([np.log(max(initial_temp, 1e-3))], dtype=torch.float32))

    @property
    def temperature(self) -> float:
        return float(torch.exp(self.log_temp).clamp(0.1, 10.0).item())

    def forward(self, logits: torch.Tensor) -> torch.Tensor:
        temp = torch.exp(self.log_temp).clamp(0.1, 10.0)
        return logits / temp

    def fit(self, logits: torch.Tensor, labels: torch.Tensor, max_iter: int = 80) -> float:
        if logits.numel() == 0 or labels.numel() == 0:
            return 1.0
        criterion = nn.CrossEntropyLoss()
        optimizer = torch.optim.LBFGS([self.log_temp], lr=0.05, max_iter=max_iter)

        def _closure() -> torch.Tensor:
            optimizer.zero_grad()
            loss = criterion(self.forward(logits), labels)
            loss.backward()
            return loss

        optimizer.step(_closure)
        return self.temperature


def expected_calibration_error(probs: np.ndarray, labels: np.ndarray, n_bins: int = 10) -> float:
    """Compute Expected Calibration Error (ECE) across confidence bins."""
    if len(labels) == 0:
        return 0.0
    confidences = np.max(probs, axis=1)
    predictions = np.argmax(probs, axis=1)
    accuracies = (predictions == labels).astype(np.float64)

    bin_boundaries = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for i in range(n_bins):
        low, high = bin_boundaries[i], bin_boundaries[i + 1]
        if i == 0:
            mask = (confidences >= low) & (confidences <= high)
        else:
            mask = (confidences > low) & (confidences <= high)
        if np.any(mask):
            bin_acc = float(np.mean(accuracies[mask]))
            bin_conf = float(np.mean(confidences[mask]))
            ece += (float(np.sum(mask)) / len(labels)) * abs(bin_acc - bin_conf)
    return round(float(ece), 6)


def predict_with_abstain(
    species_logits: torch.Tensor,
    venom_logits: torch.Tensor,
    temperature: float,
    species_ids: list[str],
    abstain_threshold: float = 0.55,
    top_k: int = 3,
) -> dict:
    """
    Apply temperature scaling, extract top-3 calibrated predictions,
    and flag 'uncertain / unknown' when top-1 confidence is below abstain_threshold.
    """
    scaled_species = species_logits / max(temperature, 0.1)
    probs = F.softmax(scaled_species, dim=-1).squeeze(0)
    venom_probs = F.softmax(venom_logits / max(temperature, 0.1), dim=-1).squeeze(0)

    k = min(top_k, len(species_ids))
    top_vals, top_idxs = torch.topk(probs, k=k)

    top_predictions = [
        {
            "species_id": species_ids[int(idx.item())],
            "calibrated_confidence": round(float(val.item()), 4),
        }
        for val, idx in zip(top_vals, top_idxs, strict=False)
    ]

    top1_conf = top_predictions[0]["calibrated_confidence"] if top_predictions else 0.0
    is_uncertain = top1_conf < abstain_threshold

    return {
        "top_predictions": top_predictions,
        "venomous_probability": round(float(venom_probs[1].item()), 4) if venom_probs.numel() >= 2 else 0.5,
        "is_uncertain": is_uncertain,
        "outcome_status": "uncertain / unknown" if is_uncertain else "confident_top3",
        "abstain_threshold": abstain_threshold,
        "temperature_used": round(float(temperature), 4),
    }
