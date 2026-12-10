"""
Pydantic schemas for the re-identification API.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.core.types import AnimalFamily, FamiliarityTier


class ScanRequest(BaseModel):
    image_base64: str = Field(
        ...,
        description="Base64-encoded cropped image region containing the animal.",
        max_length=10_000_000,
    )
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)


class FamilyScore(BaseModel):
    """Confidence score for a single animal family."""
    family: AnimalFamily
    score: float


class ScanResponse(BaseModel):
    status: Literal["success", "uncertain", "error"]
    message: str

    # ── Classification info ──────────────────────────────────────────────
    animal_family: AnimalFamily | None = None
    confidence: float | None = None           # softmax confidence for the top family
    all_scores: list[FamilyScore] | None = None  # confidence per family
    top_imagenet_class: int | None = None     # raw ImageNet class index
    top_imagenet_label: str | None = None     # raw ImageNet class label
    top_imagenet_score: float | None = None   # raw logit before softmax

    # ── Familiarity / re-identification info ─────────────────────────────
    familiarity_tier: FamiliarityTier | None = None
    familiarity_score: float | None = None       # the raw score 0-1
    best_match_similarity: float | None = None   # cosine similarity to closest past scan
    best_match_id: str | None = None             # scan history ID of the best match
    scans_checked: int | None = None             # how many past scans were compared


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "0.1.0"