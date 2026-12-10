"""
Hybrid classifier: ResNet101 for family classification, DINOv2 for embeddings.

ResNet101 (cached locally, 170 MB) is used for classification because its
ImageNet class mapping to our 5 families is accurate and well-tested.

DINOv2 vits14 (cached locally, 88 MB) is used for the 384-d feature
embeddings because DINOv2's self-supervised features produce better
similarity comparisons for the re-identification system.

Both models are loaded once and cached (singletons).
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import torch
import torch.nn.functional as F
import torchvision.models as models
import torchvision.transforms as T
from PIL import Image

from app.core.types import AnimalFamily

logger = logging.getLogger(__name__)

EMBEDDING_DIM: int = 384  # DINOv2 vits14 output
CONFIDENCE_THRESHOLD: float = 0.25

# ── ImageNet class → AnimalFamily mapping ─────────────────────────────────
FAMILY_IMAGENET_INDICES: dict[AnimalFamily, list[int]] = {
    AnimalFamily.CANINE: list(range(151, 269)) + list(range(277, 283)),
    AnimalFamily.FELINE: list(range(281, 298)),
    AnimalFamily.AVIAN: list(range(7, 25)) + list(range(80, 101)) + list(range(127, 148)) + list(range(304, 315)),
    AnimalFamily.RODENT: list(range(374, 390)) + list(range(397, 406)),
    AnimalFamily.INSECT: list(range(300, 320)) + list(range(320, 330)) + list(range(72, 78)) + [309],
}

_imagenet_to_family: dict[int, AnimalFamily] = {}
for family, indices in FAMILY_IMAGENET_INDICES.items():
    for idx in indices:
        _imagenet_to_family[idx] = family


@dataclass
class ClassificationResult:
    family: AnimalFamily
    confidence: float
    all_scores: dict[str, float]
    embedding: list[float]          # 384-d DINOv2 embedding
    top_imagenet_class: int
    top_imagenet_score: float
    status: Literal["success", "uncertain"] = "success"


# ── Image preprocessing ──────────────────────────────────────────────────

_TRANSFORM = T.Compose([
    T.Resize(256),
    T.CenterCrop(224),
    T.ToTensor(),
    T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])


# ═══════════════════════════════════════════════════════════════════════════
# Model loaders (singletons)
# ═══════════════════════════════════════════════════════════════════════════

_resnet: torch.nn.Module | None = None
_dinov2: torch.nn.Module | None = None
_device: torch.device | None = None

_RESNET_CKPT = Path.home() / ".cache" / "torch" / "hub" / "checkpoints" / "resnet101-63fe2227.pth"
_DINOV2_CKPT = Path.home() / ".cache" / "torch" / "hub" / "checkpoints" / "dinov2_vits14_pretrain.pth"


def _load_resnet() -> torch.nn.Module:
    """Load ResNet101 from cached checkpoint."""
    global _resnet, _device
    if _resnet is not None:
        return _resnet

    if not _RESNET_CKPT.exists():
        raise RuntimeError(f"ResNet101 checkpoint not found at {_RESNET_CKPT}")

    logger.info("Loading ResNet101 from %s ...", _RESNET_CKPT)
    _device = torch.device("cpu")
    _resnet = models.resnet101(weights=None)
    state_dict = torch.load(str(_RESNET_CKPT), map_location=_device, weights_only=True)
    _resnet.load_state_dict(state_dict)
    _resnet.eval()
    _resnet.to(_device)
    logger.info("ResNet101 loaded (%d params)", sum(p.numel() for p in _resnet.parameters()))
    return _resnet


def _load_dinov2() -> torch.nn.Module:
    """Load DINOv2 vits14 from cached checkpoint."""
    global _dinov2, _device
    if _dinov2 is not None:
        return _dinov2

    if not _DINOV2_CKPT.exists():
        raise RuntimeError(f"DINOv2 checkpoint not found at {_DINOV2_CKPT}")

    logger.info("Loading DINOv2 vits14 from %s ...", _DINOV2_CKPT)
    _device = torch.device("cpu")
    _dinov2 = torch.hub.load("facebookresearch/dinov2", "dinov2_vits14", pretrained=False)
    state_dict = torch.load(str(_DINOV2_CKPT), map_location=_device, weights_only=True)
    _dinov2.load_state_dict(state_dict)
    _dinov2.eval()
    _dinov2.to(_device)
    logger.info("DINOv2 loaded (%d params)", sum(p.numel() for p in _dinov2.parameters()))
    return _dinov2


# ═══════════════════════════════════════════════════════════════════════════
# Classification
# ═══════════════════════════════════════════════════════════════════════════

def classify_image(image_bytes: bytes) -> ClassificationResult:
    """Classify an animal image.

    Uses ResNet101 for the family classification (accurate ImageNet mapping).
    Uses DINOv2 for the feature embedding (better similarity comparisons).
    """
    resnet = _load_resnet()
    dinov2 = _load_dinov2()

    try:
        pil_image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception as e:
        logger.warning("Failed to decode image: %s", e)
        return ClassificationResult(
            family=AnimalFamily.CANINE, confidence=0.0,
            all_scores={f.value: 0.0 for f in AnimalFamily},
            embedding=[0.0] * EMBEDDING_DIM,
            top_imagenet_class=0, top_imagenet_score=0.0,
            status="uncertain",
        )

    img_tensor = _TRANSFORM(pil_image).unsqueeze(0).to(_device)

    with torch.no_grad():
        # ── ResNet101: classification ────────────────────────────────
        resnet_logits = resnet(img_tensor)  # (1, 1000)

        # ── DINOv2: embedding extraction ─────────────────────────────
        dinov2_output = dinov2(img_tensor)  # (1, 384)
        embedding = dinov2_output[0, :]     # (384,)

    # Map 1000 ImageNet classes → 5 family scores
    logits_1d = resnet_logits.squeeze(0)
    family_logits = torch.full((len(AnimalFamily),), -999.0)
    families = list(AnimalFamily)

    for i, family in enumerate(families):
        indices = FAMILY_IMAGENET_INDICES.get(family, [])
        if indices:
            family_logits[i] = logits_1d[indices].max()

    family_scores = F.softmax(family_logits, dim=0)

    best_idx = family_scores.argmax().item()
    best_score = family_scores[best_idx].item()
    best_family = families[best_idx]

    top_imagenet_idx = logits_1d.argmax().item()
    top_imagenet_score = logits_1d[top_imagenet_idx].item()

    all_scores = {
        f.value: round(family_scores[i].item(), 4)
        for i, f in enumerate(families)
    }

    embedding_list = embedding.cpu().tolist()

    if best_score < CONFIDENCE_THRESHOLD:
        return ClassificationResult(
            family=best_family, confidence=round(best_score, 4),
            all_scores=all_scores, embedding=embedding_list,
            top_imagenet_class=top_imagenet_idx,
            top_imagenet_score=round(top_imagenet_score, 2),
            status="uncertain",
        )

    return ClassificationResult(
        family=best_family, confidence=round(best_score, 4),
        all_scores=all_scores, embedding=embedding_list,
        top_imagenet_class=top_imagenet_idx,
        top_imagenet_score=round(top_imagenet_score, 2),
    )