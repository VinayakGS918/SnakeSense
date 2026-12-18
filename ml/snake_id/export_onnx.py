"""Export trained VenomAwareSnakeClassifier checkpoint to ONNX for portable/browser inference."""

from __future__ import annotations

import argparse
from pathlib import Path

import torch

from ml.snake_id.model import VenomAwareSnakeClassifier


def export_checkpoint_to_onnx(weights_path: Path, onnx_path: Path) -> bool:
    ckpt = torch.load(weights_path, map_location="cpu", weights_only=False)
    species_ids = ckpt["species_ids"]
    backbone = ckpt["backbone"]
    image_size = int(ckpt.get("image_size", 224))

    model = VenomAwareSnakeClassifier(
        num_species=len(species_ids),
        backbone_name=backbone,
        pretrained=False,
    )
    state_dict = {
        k: (v.float() if v.is_floating_point() else v)
        for k, v in ckpt["state_dict"].items()
    }
    model.load_state_dict(state_dict)
    model.eval()

    dummy = torch.randn(1, 3, image_size, image_size)
    onnx_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        torch.onnx.export(
            model,
            dummy,
            str(onnx_path),
            input_names=["image"],
            output_names=["species_logits", "venom_logits"],
            dynamic_axes={"image": {0: "batch"}, "species_logits": {0: "batch"}, "venom_logits": {0: "batch"}},
            opset_version=17,
        )
        return True
    except ImportError as exc:
        print(f"ONNX export skipped because optional 'onnx' package is not installed: {exc}")
        return False


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    ok = export_checkpoint_to_onnx(args.weights, args.output)
    print("ONNX exported:" if ok else "ONNX skipped:", args.output)


if __name__ == "__main__":
    main()
