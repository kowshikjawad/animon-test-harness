"""
Animal family classifier using a pre-trained ResNet101 (cached locally).

Strategy: ResNet101 was trained on ImageNet. Many ImageNet classes map to
our 5 animal families. We aggregate the model's 1000-class logits into
5 family scores, then apply softmax with temperature to get confidence.

Also extracts a feature embedding (2048-d from the average pooling layer)
for the familiarity system's visual similarity tiebreaker.

The model is loaded once and cached (singleton). No network downloads
are needed — the cached checkpoint is at:
  ~/.cache/torch/hub/checkpoints/resnet101-63fe2227.pth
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

# ── ImageNet class index → our AnimalFamily mapping ──────────────────────
# These are manually-curated ImageNet synset ranges that correspond to each
# of our 5 families. Indexes are 0-based (as used by torchvision models).

FAMILY_IMAGENET_INDICES: dict[AnimalFamily, list[int]] = {
    # Canine: dogs (151-268), foxes (277-282), wolves (269-276), coyotes
    AnimalFamily.CANINE: list(range(151, 269)) + list(range(277, 283)),
    # Feline: cats (281-285), big cats (286-297)
    AnimalFamily.FELINE: list(range(281, 298)),
    # Avian: birds (7-24, 80-100, 127-147, etc.)
    AnimalFamily.AVIAN: (
        list(range(7, 25)) + list(range(80, 101)) +
        list(range(127, 148)) + list(range(304, 315)) +
        [130, 131, 132, 133, 134, 135, 136, 137, 138, 139] +
        [18, 19, 20, 21, 22, 23, 24]
    ),
    # Rodent: squirrels (374-379), rats (380-384), mice (385-389), beavers
    AnimalFamily.RODENT: list(range(374, 390)) + list(range(397, 406)),
    # Insect: beetles (300-319), butterflies (320-329), spiders (72-77), bees (309)
    AnimalFamily.INSECT: (
        list(range(300, 320)) + list(range(320, 330)) +
        list(range(72, 78)) + [309]
    ),
}

# Build a reverse mapping: ImageNet class → AnimalFamily
_imagenet_to_family: dict[int, AnimalFamily] = {}
for family, indices in FAMILY_IMAGENET_INDICES.items():
    for idx in indices:
        _imagenet_to_family[idx] = family

# Confidence threshold below which we return "uncertain"
CONFIDENCE_THRESHOLD: float = 0.25


# ── Dataclasses ───────────────────────────────────────────────────────────

@dataclass
class ClassificationResult:
    family: AnimalFamily
    confidence: float
    all_scores: dict[str, float]   # family → softmax score
    top_imagenet_class: int        # the raw ImageNet class with highest score
    top_imagenet_score: float      # its raw logit (before softmax)
    embedding: list[float]          # 2048-d feature vector from avg pool
    status: Literal["success", "uncertain"] = "success"


# ── Image preprocessing ──────────────────────────────────────────────────

_TRANSFORM = T.Compose([
    T.Resize(256),
    T.CenterCrop(224),
    T.ToTensor(),
    T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])


# ── Model loader (singleton) ─────────────────────────────────────────────

_model: torch.nn.Module | None = None
_device: torch.device | None = None

CKPT_PATH = Path.home() / ".cache" / "torch" / "hub" / "checkpoints" / "resnet101-63fe2227.pth"


def _load_model() -> tuple[torch.nn.Module, torch.device]:
    """Load ResNet101 from the cached checkpoint once."""
    global _model, _device
    if _model is not None:
        return _model, _device

    if not CKPT_PATH.exists():
        logger.error("Cached model not found at %s", CKPT_PATH)
        raise RuntimeError(f"Cached ResNet101 checkpoint not found at {CKPT_PATH}")

    logger.info("Loading ResNet101 from %s ...", CKPT_PATH)
    _device = torch.device("cpu")
    _model = models.resnet101(weights=None)
    state_dict = torch.load(str(CKPT_PATH), map_location=_device, weights_only=True)
    _model.load_state_dict(state_dict)
    _model.eval()
    _model.to(_device)
    logger.info("ResNet101 loaded (%d params)", sum(p.numel() for p in _model.parameters()))
    return _model, _device


def _extract_embedding(model: torch.nn.Module, x: torch.Tensor) -> torch.Tensor:
    """Extract the 2048-d feature vector from the average pooling layer.

    This is the representation right before the final FC classifier head.
    We use it as the visual embedding for the familiarity system.
    """
    # Forward up to avgpool
    x = model.conv1(x)
    x = model.bn1(x)
    x = model.relu(x)
    x = model.maxpool(x)
    x = model.layer1(x)
    x = model.layer2(x)
    x = model.layer3(x)
    x = model.layer4(x)
    x = model.avgpool(x)         # (B, 2048, 1, 1)
    x = torch.flatten(x, 1)      # (B, 2048)
    return x


# ── Main classification function ─────────────────────────────────────────

def classify_image(image_bytes: bytes) -> ClassificationResult:
    """Classify an animal image using ResNet101's ImageNet knowledge.

    Args:
        image_bytes: Raw image bytes (JPEG, PNG, etc.).

    Returns:
        ClassificationResult with family, confidence, per-family scores,
        embedding, and status.
    """
    model, device = _load_model()

    # Decode image
    try:
        pil_image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception as e:
        logger.warning("Failed to decode image: %s", e)
        return ClassificationResult(
            family=AnimalFamily.CANINE,
            confidence=0.0,
            all_scores={f.value: 0.0 for f in AnimalFamily},
            top_imagenet_class=0,
            top_imagenet_score=0.0,
            embedding=[0.0] * 2048,
            status="uncertain",
        )

    # Preprocess
    img_tensor = _TRANSFORM(pil_image).unsqueeze(0).to(device)

    with torch.no_grad():
        # Full forward pass to get 1000-class logits
        logits = model(img_tensor)                     # (1, 1000)
        # Also extract embedding
        embedding = _extract_embedding(model, img_tensor)  # (1, 2048)

    # Map 1000 ImageNet classes → 5 family scores
    logits_1d = logits.squeeze(0)                     # (1000,)
    family_logits = torch.zeros(len(AnimalFamily))
    family_counts = torch.zeros(len(AnimalFamily))

    for imagenet_idx, logit_val in enumerate(logits_1d):
        if imagenet_idx in _imagenet_to_family:
            family = _imagenet_to_family[imagenet_idx]
            family_idx = list(AnimalFamily).index(family)
            # Max-pool: take the highest logit among all ImageNet classes
            # that map to this family (rather than averaging)
            if logit_val > family_logits[family_idx]:
                family_logits[family_idx] = logit_val
            family_counts[family_idx] += 1

    # Families with no matching ImageNet classes get a very low score
    for i in range(len(AnimalFamily)):
        if family_counts[i] == 0:
            family_logits[i] = -999.0

    # Softmax over the 5 family scores
    family_scores = F.softmax(family_logits, dim=0)   # (5,)

    best_idx = family_scores.argmax().item()
    best_score = family_scores[best_idx].item()
    best_family = list(AnimalFamily)[best_idx]

    # Also record the top raw ImageNet class for debugging
    top_imagenet_idx = logits_1d.argmax().item()
    top_imagenet_score = logits_1d[top_imagenet_idx].item()

    all_scores = {
        f.value: round(family_scores[i].item(), 4)
        for i, f in enumerate(AnimalFamily)
    }

    embedding_list = embedding.squeeze(0).cpu().tolist()

    if best_score < CONFIDENCE_THRESHOLD:
        return ClassificationResult(
            family=best_family,
            confidence=round(best_score, 4),
            all_scores=all_scores,
            top_imagenet_class=top_imagenet_idx,
            top_imagenet_score=round(top_imagenet_score, 2),
            embedding=embedding_list,
            status="uncertain",
        )

    return ClassificationResult(
        family=best_family,
        confidence=round(best_score, 4),
        all_scores=all_scores,
        top_imagenet_class=top_imagenet_idx,
        top_imagenet_score=round(top_imagenet_score, 2),
        embedding=embedding_list,
    )