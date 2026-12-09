"""
Pydantic schemas for API request/response models.

Maps to PRD §3 Feature 1 (scan endpoint) and Feature 3 (battle state).
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.core.types import AnimalFamily, Element, FamiliarityTier


# ── Scan endpoint ─────────────────────────────────────────────────────────

class ScanRequest(BaseModel):
    """Request body for the /api/v1/scan endpoint.

    The client sends a cropped image region (base64-encoded) plus minimal metadata.
    Full-frame images are never sent (per PRD §5.3 privacy guidelines).
    """
    player_id: str = Field(
        ...,
        description="Player ID (UUID, generated client-side and persisted in localStorage).",
    )
    image_base64: str = Field(
        ...,
        description="Base64-encoded cropped image region containing the animal.",
        max_length=5_000_000,  # ~3.75 MB for a JPEG
    )
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    time_of_day: Literal["day", "night"] | None = Field(None)


class ScanResponse(BaseModel):
    """Response from a scan attempt."""
    status: Literal["success", "uncertain", "error"] = Field(...)
    message: str = Field(..., description="User-facing flavor text.")

    # Present only on success
    animal_family: AnimalFamily | None = None
    animon_species_id: str | None = None
    element: Element | None = None
    familiarity_tier: FamiliarityTier | None = None
    stats: AnimonStats | None = None


class AnimonStats(BaseModel):
    """Stats for a newly created or existing Animon."""
    hp: int = Field(..., ge=1)
    attack: int = Field(..., ge=1)
    defense: int = Field(..., ge=1)
    speed: int = Field(..., ge=1)
    agility: int = Field(..., ge=1)


# ── Player / Roster ───────────────────────────────────────────────────────

class PlayerCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_]+$")


class PlayerResponse(BaseModel):
    id: str
    username: str
    created_at: datetime


class RosterEntryResponse(BaseModel):
    id: str
    species_name: str
    nickname: str | None
    level: int
    element: Element
    stats: AnimonStats
    squad_position: int | None


# ── Battle ────────────────────────────────────────────────────────────────

class BattleAction(BaseModel):
    """A single action in a battle turn."""
    roster_entry_id: str
    action_type: Literal["basic_attack", "skill_1", "skill_2"]
    target_id: str | None = None  # None for self-target abilities


class BattleResponse(BaseModel):
    battle_id: str
    wave: int
    status: Literal["in_progress", "won", "lost"]
    player_team: list[RosterEntryResponse]
    enemy_team: list[AnimonStats]
    log: list[BattleLogEntry]


class BattleLogEntry(BaseModel):
    turn: int
    actor_name: str
    action: str
    damage: int | None
    target_name: str | None
    effectiveness: float | None


# ── Health ────────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "0.1.0"