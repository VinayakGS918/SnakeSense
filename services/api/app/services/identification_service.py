"""Optional Phase 2 snake identification inference service with temperature calibration and abstain threshold."""

from __future__ import annotations

import io
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from fastapi import HTTPException, status
from PIL import Image, UnidentifiedImageError

from app.core.config import get_settings
from app.schemas.identify import SnakeIdentifyResponse, SpeciesPredictionItem

IDENTIFICATION_SAFETY_BANNER = (
    "Do not wait for identification. Go to the hospital now. "
    "This result must not be used to choose treatment."
)

TREATMENT_DISCLAIMER = (
    "Informational visual estimate only. SnakeSense never prescribes antivenom or dosage instructions."
)

# Ensure repo root is importable for shared ml.snake_id catalog/model modules
_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def _resolve_weights_path() -> Path | None:
    settings = get_settings()
    candidates = []
    if settings.SNAKE_ID_WEIGHTS_PATH:
        candidates.append(Path(settings.SNAKE_ID_WEIGHTS_PATH))
    candidates.extend(
        [
            _REPO_ROOT / "ml" / "snake_id" / "artifacts_real" / "weights.pt",
            Path("/app/ml/snake_id/artifacts_real/weights.pt"),
            _REPO_ROOT / "ml" / "snake_id" / "artifacts_demo" / "weights.pt",
            Path("/app/ml/snake_id/artifacts_demo/weights.pt"),
        ]
    )
    for c in candidates:
        if c.exists():
            return c
    return None


@lru_cache(maxsize=1)
def _load_model_bundle() -> dict[str, Any] | None:
    weights_path = _resolve_weights_path()
    if weights_path is None:
        return None
    try:
        import torch
        from ml.snake_id.model import VenomAwareSnakeClassifier

        ckpt = torch.load(weights_path, map_location="cpu", weights_only=False)
        species_ids: list[str] = ckpt["species_ids"]
        backbone: str = ckpt["backbone"]
        image_size = int(ckpt.get("image_size", 128))
        temperature = float(ckpt.get("temperature", 1.0))
        trained_on_synthetic = bool(ckpt.get("trained_on_synthetic_data", False))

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
        return {
            "model": model,
            "species_ids": species_ids,
            "backbone": backbone,
            "image_size": image_size,
            "temperature": temperature,
            "trained_on_synthetic": trained_on_synthetic,
        }
    except Exception:
        return None


def clear_model_cache() -> None:
    _load_model_bundle.cache_clear()


LOOKALIKE_WARNINGS: dict[str, list[str]] = {
    "daboia_russelii": [
        "Russell's Viper can be confused with Indian Rock Python or Rough-scaled Sand Boa (non-venomous) or Saw-scaled Viper."
    ],
    "echis_carinatus": [
        "Saw-scaled Viper can resemble young Russell's Viper, Common Cat Snake, or Sand Boa."
    ],
    "bungarus_caeruleus": [
        "Common Krait closely mimics the harmless Indian Wolf Snake (Lycodon aulicus); clinical neurotoxicity signs govern care."
    ],
    "lycodon_aulicus": [
        "Indian Wolf Snake closely mimics the highly venomous Common Krait — never assume harmless from a photo."
    ],
    "naja_naja": [
        "Spectacled Cobra without a flared hood can resemble Indian Rat Snake (Ptyas mucosa)."
    ],
    "ptyas_mucosa": [
        "Indian Rat Snake can resemble Cobras when moving fast; seek medical evaluation if bitten."
    ],
}


def identify_snake_image(
    image_bytes: bytes,
    lang: Literal["en", "kn", "hi", "ta"] = "en",
    abstain_override: float | None = None,
) -> SnakeIdentifyResponse:
    from ml.snake_id.species_catalog import INDIAN_SNAKE_CATALOG, SPECIES_BY_ID

    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            rgb_img = img.convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or unsupported image file",
        ) from exc

    settings = get_settings()
    abstain_threshold = (
        abstain_override if abstain_override is not None else settings.SNAKE_ID_ABSTAIN_THRESHOLD
    )

    SPECIES_NAMES_TA: dict[str, str] = {
        "naja_naja": "நல்ல பாம்பு (இந்திய நாகம்)",
        "daboia_russelii": "கண்ணாடி விரியன் (ரஸ்ஸல் விரியன்)",
        "bungarus_caeruleus": "கட்டுவிரியன் (பொது கிரைட்)",
        "echis_carinatus": "சுருட்டை விரியன்",
        "naja_kaouthia": "ஒற்றைக் கண் நாகம்",
        "naja_oxiana": "கரு நாகம்",
        "ophiophagus_hannah": "ராஜ நாகம்",
        "bungarus_fasciatus": "பட்டை கட்டுவிரியன்",
        "bungarus_niger": "பெரிய கருப்பு கட்டுவிரியன்",
        "hypnale_hypnale": "கூன் மூக்கு குழி விரியன்",
        "trimeresurus_gramineus": "மூங்கில் பச்சை விரியன்",
        "trimeresurus_malabaricus": "மலபார் குழி விரியன்",
        "trimeresurus_albolabris": "வெள்ளை உதடு பச்சை விரியன்",
        "calliophis_melanurus": "மெல்லிய பவளப் பாம்பு",
        "rhabdophis_subminiatus": "செங்கழுத்து நீர்ப்பாம்பு",
        "ahaetulla_nasuta": "பச்சைக் கொடிப் பாம்பு",
        "boiga_trigonata": "பூனைக் கண் பாம்பு",
        "cerberus_rynchops": "நாய் முக நீர்ப்பாம்பு",
        "ptyas_mucosa": "சாரைப்பாம்பு",
        "lycodon_aulicus": "வெள்ளிப் பாம்பு (விஷமற்றது)",
        "fowlea_piscator": "தண்ணீர்ப் பாம்பு",
        "python_molurus": "மலைப்பாம்பு",
        "eryx_conicus": "மண்ணுளிப் பாம்பு",
        "eryx_johnii": "செம்மண்ணுளிப் பாம்பு",
        "coelognathus_helena": "அழகுப் பாம்பு (டிரிங்கெட்)",
        "oligodon_arnensis": "பட்டைக் குக்ரி பாம்பு",
        "dendrelaphis_tristis": "மரப் பாம்பு",
        "amphiesma_stolatum": "கோட்டுத் தண்ணீர்ப் பாம்பு",
    }

    def _common_name(species_id: str) -> str:
        meta = SPECIES_BY_ID[species_id]
        if lang == "kn":
            return meta.common_name_kn
        if lang == "hi":
            return meta.common_name_hi
        if lang == "ta":
            return SPECIES_NAMES_TA.get(species_id, meta.common_name_en)
        return meta.common_name_en

    bundle = _load_model_bundle()
    if bundle is None:
        # Honest, safe abstain fallback when no model weights are deployed
        fallback_top3 = [
            SpeciesPredictionItem(
                rank=idx + 1,
                species_id=m.species_id,
                scientific_name=m.scientific_name,
                common_name=_common_name(m.species_id),
                venom_status=m.venom_status,
                is_big_four=m.is_big_four,
                calibrated_confidence=0.0,
            )
            for idx, m in enumerate(INDIAN_SNAKE_CATALOG[:3])
        ]
        return SnakeIdentifyResponse(
            safety_banner=IDENTIFICATION_SAFETY_BANNER,
            treatment_disclaimer=TREATMENT_DISCLAIMER,
            outcome_status="uncertain / unknown",
            is_uncertain=True,
            abstain_threshold=abstain_threshold,
            temperature_used=1.0,
            top_predictions=fallback_top3,
            venomous_probability=None,
            model_version="unconfigured-abstain-safe",
            inference_backend="none_abstain_safe",
            trained_on_synthetic_data=False,
        )

    import torch
    from ml.snake_id.calibration import predict_with_abstain
    from torchvision import transforms

    tf = transforms.Compose(
        [
            transforms.Resize((bundle["image_size"], bundle["image_size"])),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ]
    )
    tensor = tf(rgb_img).unsqueeze(0)
    flipped_tensor = tf(rgb_img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)).unsqueeze(0)
    with torch.no_grad():
        sp_1, vn_1 = bundle["model"](tensor)
        sp_2, vn_2 = bundle["model"](flipped_tensor)
        sp_logits = 0.5 * (sp_1 + sp_2)
        vn_logits = 0.5 * (vn_1 + vn_2)

    calibrated = predict_with_abstain(
        species_logits=sp_logits,
        venom_logits=vn_logits,
        temperature=bundle["temperature"],
        species_ids=bundle["species_ids"],
        abstain_threshold=abstain_threshold,
        top_k=3,
    )

    top_items: list[SpeciesPredictionItem] = []
    for idx, pred in enumerate(calibrated["top_predictions"]):
        meta = SPECIES_BY_ID[pred["species_id"]]
        top_items.append(
            SpeciesPredictionItem(
                rank=idx + 1,
                species_id=meta.species_id,
                scientific_name=meta.scientific_name,
                common_name=_common_name(meta.species_id),
                venom_status=meta.venom_status,
                is_big_four=meta.is_big_four,
                calibrated_confidence=pred["calibrated_confidence"],
            )
        )

    lookalike_notes: list[str] = []
    for item in top_items:
        for w in LOOKALIKE_WARNINGS.get(item.species_id, []):
            if w not in lookalike_notes:
                lookalike_notes.append(w)

    return SnakeIdentifyResponse(
        safety_banner=IDENTIFICATION_SAFETY_BANNER,
        treatment_disclaimer=TREATMENT_DISCLAIMER,
        outcome_status=calibrated["outcome_status"],
        is_uncertain=calibrated["is_uncertain"],
        abstain_threshold=calibrated["abstain_threshold"],
        temperature_used=calibrated["temperature_used"],
        top_predictions=top_items,
        venomous_probability=calibrated["venomous_probability"],
        model_version=f"{bundle['backbone']}-venom-aware-v1",
        inference_backend="pytorch_calibrated",
        trained_on_synthetic_data=bundle["trained_on_synthetic"],
        lookalike_warnings=lookalike_notes,
    )
