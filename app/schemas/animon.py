"""Pydantic schemas for the re-identification API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ScanRequest(BaseModel):
    image_base64: str = Field(..., max_length=10_000_000)
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)


class ScanResponse(BaseModel):
    status: Literal["success", "error"]
    message: str

    similarity: float | None = None         # cosine similarity to best match
    best_match_id: str | None = None        # scan history ID of the best match
    scans_checked: int | None = None        # how many past scans were compared
    embedding_norm: float | None = None     # magnitude of the embedding vector


class DebugRequest(BaseModel):
    image_base64: str = Field(..., max_length=10_000_000)


class DebugResponse(BaseModel):
    status: str = "success"
    embedding_norm: float
    embedding_first_10: list[float]
    dinov2_params: int
    image_size: tuple[int, int]


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "0.1.0"