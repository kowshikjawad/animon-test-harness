"""Scan endpoint — the core re-identification loop.

POST /api/v1/scan
    Accepts a cropped image, extracts a DINOv2 embedding, compares it
    via cosine similarity to all past scan embeddings, and returns
    the match result.

GET /api/v1/scan/history/count
    Returns the total number of scans recorded.
"""

from __future__ import annotations

import base64
import logging
from datetime import datetime, timezone

import torch
import torch.nn.functional as F
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.classifier import extract_embedding
from app.core.scan_history_store import add_scan, count_recent_scans, get_scan_history
from app.models.database import get_db
from app.schemas.animon import ScanRequest, ScanResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["scan"])


class ScanCountResponse(BaseModel):
    count: int


# ── Similarity threshold for "match" ─────────────────────────────────────
# Cosine similarity ranges from -1 to 1. For the same animal under different
# conditions (lighting, angle), we typically see 0.7-0.95.
SIMILARITY_THRESHOLD_MATCH: float = 0.85


@router.get("/scan/history/count", response_model=ScanCountResponse)
def scan_count(db: Session = Depends(get_db)):
    return ScanCountResponse(count=count_recent_scans(db))


@router.post("/scan", response_model=ScanResponse)
def scan(body: ScanRequest, db: Session = Depends(get_db)):
    """Extract a DINOv2 embedding and compare against all past scans."""
    # Decode image
    try:
        image_bytes = base64.b64decode(body.image_base64)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid base64: {e}")

    # Extract DINOv2 embedding
    result = extract_embedding(image_bytes)
    if result.status == "error":
        raise HTTPException(status_code=400, detail=result.error or "Failed to process image")

    embedding = result.embedding
    emb_tensor = torch.tensor(embedding, dtype=torch.float32)
    emb_norm = float(emb_tensor.norm().item())

    # Load all past scan history
    history = list(get_scan_history(db))
    now = datetime.now(timezone.utc)

    # Find best match by cosine similarity
    best_similarity = 0.0
    best_match_id = None

    for past in history:
        if past.embedding is None:
            continue

        past_tensor = torch.tensor(past.embedding, dtype=torch.float32)
        sim = float(F.cosine_similarity(emb_tensor.unsqueeze(0), past_tensor.unsqueeze(0)).item())

        if sim > best_similarity:
            best_similarity = sim
            best_match_id = past.id

    # Record this scan
    add_scan(
        db,
        family=None,  # no family — just recording the embedding
        latitude=body.latitude or 0.0,
        longitude=body.longitude or 0.0,
        embedding=embedding,
        scanned_at=now,
    )
    db.commit()

    # Build response
    if best_similarity >= SIMILARITY_THRESHOLD_MATCH and len(history) > 0:
        message = (
            f"Match found — {best_similarity:.1%} similar to a previous scan "
            f"(checked {len(history)} past scan{'' if len(history) == 1 else 's'})"
        )
    elif len(history) == 0:
        message = "First scan recorded — nothing to compare against yet."
    else:
        message = (
            f"No match found (highest similarity: {best_similarity:.1%}, "
            f"checked {len(history)} past scan{'' if len(history) == 1 else 's'})"
        )

    return ScanResponse(
        status="success",
        message=message,
        similarity=round(best_similarity, 4),
        best_match_id=best_match_id,
        scans_checked=len(history),
        embedding_norm=round(emb_norm, 4),
    )