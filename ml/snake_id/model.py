"""Venom-aware snake classification architecture (EfficientNet / ConvNeXt backbone + auxiliary venom head)."""

from __future__ import annotations

import torch
import torch.nn as nn


class VenomAwareSnakeClassifier(nn.Module):
    """Multi-task image classifier with primary species head and auxiliary venom-status head."""

    def __init__(
        self,
        num_species: int,
        backbone_name: str = "efficientnet_b0",
        pretrained: bool = False,
        dropout: float = 0.25,
    ) -> None:
        super().__init__()
        self.backbone_name = backbone_name
        self.num_species = num_species
        self.backbone, feat_dim = self._build_backbone(backbone_name, pretrained)
        self.dropout = nn.Dropout(p=dropout)
        self.species_head = nn.Linear(feat_dim, num_species)
        self.venom_head = nn.Linear(feat_dim, 2)  # 0 = non_venomous, 1 = venomous

    @staticmethod
    def _build_backbone(backbone_name: str, pretrained: bool) -> tuple[nn.Module, int]:
        try:
            import timm

            model = timm.create_model(backbone_name, pretrained=pretrained, num_classes=0)
            feat_dim = int(model.num_features)
            return model, feat_dim
        except ImportError:
            from torchvision import models

            if "convnext" in backbone_name:
                weights = models.ConvNeXt_Tiny_Weights.DEFAULT if pretrained else None
                m = models.convnext_tiny(weights=weights)
                feat_dim = int(m.classifier[2].in_features)
                m.classifier[2] = nn.Identity()
                return m, feat_dim

            weights = models.EfficientNet_B0_Weights.DEFAULT if pretrained else None
            m = models.efficientnet_b0(weights=weights)
            feat_dim = int(m.classifier[1].in_features)
            m.classifier = nn.Identity()
            return m, feat_dim

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        features = self.dropout(self.backbone(x))
        species_logits = self.species_head(features)
        venom_logits = self.venom_head(features)
        return species_logits, venom_logits
