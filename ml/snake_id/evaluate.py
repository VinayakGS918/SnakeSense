"""Phase 2 evaluation metrics: Macro-F1, Top-3 Accuracy, Venomous-vs-Harmless CM, ECE, Per-Species."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import classification_report, confusion_matrix, f1_score

from ml.snake_id.calibration import expected_calibration_error


def compute_evaluation_metrics(
    species_probs_uncalibrated: np.ndarray,
    species_probs_calibrated: np.ndarray,
    species_labels: np.ndarray,
    venom_probs: np.ndarray,
    venom_labels: np.ndarray,
    species_ids: list[str],
    abstain_threshold: float = 0.55,
) -> dict:
    """Compute full suite of safety and clinical ML evaluation metrics."""
    n = len(species_labels)
    if n == 0:
        return {"error": "empty_test_set"}

    preds_top1 = np.argmax(species_probs_calibrated, axis=1)
    top1_acc = float(np.mean(preds_top1 == species_labels))

    k = min(3, species_probs_calibrated.shape[1])
    top3_indices = np.argsort(species_probs_calibrated, axis=1)[:, -k:]
    top3_hits = [int(species_labels[i] in top3_indices[i]) for i in range(n)]
    top3_acc = float(np.mean(top3_hits))

    macro_f1 = float(f1_score(species_labels, preds_top1, average="macro", zero_division=0))

    ece_before = expected_calibration_error(species_probs_uncalibrated, species_labels)
    ece_after = expected_calibration_error(species_probs_calibrated, species_labels)

    # Abstain rate
    max_confs = np.max(species_probs_calibrated, axis=1)
    abstain_mask = max_confs < abstain_threshold
    abstain_rate = float(np.mean(abstain_mask))

    # Venomous (1) vs Harmless (0) confusion matrix
    venom_preds = np.argmax(venom_probs, axis=1)
    cm = confusion_matrix(venom_labels, venom_preds, labels=[0, 1])
    tn, fp, fn, tp = (int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1]))
    venom_sensitivity = round(tp / max(1, tp + fn), 4)

    # Per-species breakdown
    present_labels = sorted(set(species_labels.tolist()) | set(preds_top1.tolist()))
    report = classification_report(
        species_labels,
        preds_top1,
        labels=present_labels,
        target_names=[species_ids[i] for i in present_labels],
        output_dict=True,
        zero_division=0,
    )
    per_species = {
        sp: {
            "precision": round(float(vals["precision"]), 4),
            "recall": round(float(vals["recall"]), 4),
            "f1": round(float(vals["f1-score"]), 4),
            "support": int(vals["support"]),
        }
        for sp, vals in report.items()
        if sp in species_ids
    }

    return {
        "num_samples": n,
        "top1_accuracy": round(top1_acc, 4),
        "top3_accuracy": round(top3_acc, 4),
        "macro_f1": round(macro_f1, 4),
        "ece_uncalibrated": ece_before,
        "ece_calibrated": ece_after,
        "abstain_threshold": abstain_threshold,
        "abstain_rate": round(abstain_rate, 4),
        "venomous_vs_harmless_confusion_matrix": {
            "labels": ["non_venomous (0)", "venomous (1)"],
            "matrix": [[tn, fp], [fn, tp]],
            "tn": tn,
            "fp": fp,
            "fn": fn,
            "tp": tp,
            "venomous_sensitivity": venom_sensitivity,
        },
        "per_species": per_species,
    }
