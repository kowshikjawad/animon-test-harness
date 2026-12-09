"""
Pydantic schemas for the re-identification API.

Minimal: scan request/response, health check.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.core.types import AnimalFamily, FamiliarityTier


class ScanRequest(BaseModel):
    """Request body for the scan endpoint."""
    image_base64: str = Field(
        ...,
        description="Base64-encoded cropped image region containing the animal.",
        max_length=5_000_000,
    )
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)


class ScanResponse(BaseModel):
    """Response from a scan attempt."""
    status: Literal["success", "uncertain", "error"] = Field(...)
    message: str = Field(..., description="User-facing flavor text.")
    animal_family: AnimalFamily | None = None
    familiarity_tier: FamiliarityTier | None = None


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "0.1.0"