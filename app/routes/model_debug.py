"""Model debug endpoint — inspect DINOv2 embeddings."""

from __future__ import annotations

import base64
import io
import logging

import torch
import torchvision.transforms as T
from fastapi import APIRouter, HTTPException
from PIL import Image

from app.core.classifier import _load_model
from app.schemas.animon import DebugRequest, DebugResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["model"])

_TRANSFORM = T.Compose([
    T.Resize(256),
    T.CenterCrop(224),
    T.ToTensor(),
    T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])


@router.post("/model/debug", response_model=DebugResponse)
def debug_model(body: DebugRequest):
    """Extract a DINOv2 embedding from an image and return debug info."""
    try:
        image_bytes = base64.b64decode(body.image_base64)
        pil_image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid image: {e}")

    model, device = _load_model()
    img_tensor = _TRANSFORM(pil_image).unsqueeze(0).to(device)

    with torch.no_grad():
        embedding = model(img_tensor).squeeze(0)  # (384,)

    return DebugResponse(
        embedding_norm=round(float(embedding.norm().item()), 4),
        embedding_first_10=[round(float(v), 4) for v in embedding[:10].tolist()],
        dinov2_params=sum(p.numel() for p in model.parameters()),
        image_size=(pil_image.width, pil_image.height),
    )