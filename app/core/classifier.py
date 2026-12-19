"""
DINOv2 embedding extractor — no classification, just feature vectors.

Takes an image, runs it through DINOv2 vits14, returns a 384-d embedding.
The embedding is used for cosine-similarity comparison in the re-identification
system. No family labels, no ImageNet classes, no classification head.

Model loaded once and cached (singleton).
Checkpoint: ~/.cache/torch/hub/checkpoints/dinov2_vits14_pretrain.pth
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import torch
import torchvision.transforms as T
from PIL import Image

logger = logging.getLogger(__name__)

EMBEDDING_DIM: int = 384

_TRANSFORM = T.Compose([
    T.Resize(256),
    T.CenterCrop(224),
    T.ToTensor(),
    T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])

_model: torch.nn.Module | None = None
_device: torch.device | None = None
_CKPT = Path.home() / ".cache" / "torch" / "hub" / "checkpoints" / "dinov2_vits14_pretrain.pth"


def _load_model() -> tuple[torch.nn.Module, torch.device]:
    global _model, _device
    if _model is not None:
        return _model, _device

    if not _CKPT.exists():
        raise RuntimeError(f"DINOv2 checkpoint not found at {_CKPT}")

    logger.info("Loading DINOv2 vits14 from %s ...", _CKPT)
    _device = torch.device("cpu")
    _model = torch.hub.load("facebookresearch/dinov2", "dinov2_vits14", pretrained=False)
    state_dict = torch.load(str(_CKPT), map_location=_device, weights_only=True)
    _model.load_state_dict(state_dict)
    _model.eval()
    _model.to(_device)
    logger.info("DINOv2 loaded (%d params)", sum(p.numel() for p in _model.parameters()))
    return _model, _device


@dataclass
class EmbeddingResult:
    embedding: list[float]       # 384-d feature vector
    status: Literal["success", "error"] = "success"
    error: str | None = None


def extract_embedding(image_bytes: bytes) -> EmbeddingResult:
    """Extract a DINOv2 embedding from image bytes.

    No classification — just returns the 384-d feature vector for
    similarity comparison.
    """
    model, device = _load_model()

    try:
        pil_image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception as e:
        logger.warning("Failed to decode image: %s", e)
        return EmbeddingResult(
            embedding=[0.0] * EMBEDDING_DIM,
            status="error",
            error=str(e),
        )

    img_tensor = _TRANSFORM(pil_image).unsqueeze(0).to(device)
    with torch.no_grad():
        embedding = model(img_tensor).squeeze(0)  # (384,)

    return EmbeddingResult(
        embedding=embedding.cpu().tolist(),
    )