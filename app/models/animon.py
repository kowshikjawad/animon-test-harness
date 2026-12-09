"""
SQLAlchemy models for Animon entities.

Covers: player accounts, animon definitions, player rosters, battle state.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.types import AnimalFamily, Element
from app.models.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ── Player ────────────────────────────────────────────────────────────────

class Player(Base):
    __tablename__ = "players"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Relationships
    rosters: Mapped[list[RosterEntry]] = relationship(
        "RosterEntry", back_populates="player", cascade="all, delete-orphan"
    )


# ── Animon definition (template for a species/variant) ────────────────────

class AnimonSpecies(Base):
    """A template/species definition — e.g. "Hydro-Avian" or "Shadow Feline"."""

    __tablename__ = "animon_species"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    family: Mapped[str] = mapped_column(String(32), nullable=False)  # AnimalFamily value
    element: Mapped[str] = mapped_column(String(16), nullable=False)  # Element value
    base_hp: Mapped[int] = mapped_column(Integer, nullable=False)
    base_attack: Mapped[int] = mapped_column(Integer, nullable=False)
    base_defense: Mapped[int] = mapped_column(Integer, nullable=False)
    base_speed: Mapped[int] = mapped_column(Integer, nullable=False)
    base_agility: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Abilities (stored as simple names; full ability system in Phase 2) ──
    basic_attack_name: Mapped[str] = mapped_column(String(64), nullable=False)
    skill_1_name: Mapped[str] = mapped_column(String(64), nullable=False)
    skill_2_name: Mapped[str] = mapped_column(String(64), nullable=False)
    passive_name: Mapped[str] = mapped_column(String(64), nullable=True)


# ── Player-owned Animon (roster entry) ────────────────────────────────────

class RosterEntry(Base):
    """A specific Animon owned by a player — has level, XP, individual stats."""

    __tablename__ = "roster_entries"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    player_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("players.id"), nullable=False, index=True
    )
    species_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("animon_species.id"), nullable=False
    )
    nickname: Mapped[str | None] = mapped_column(String(64), nullable=True)

    # Progression
    level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    xp: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Individual stats (calculated from base + level + environmental modifiers)
    hp: Mapped[int] = mapped_column(Integer, nullable=False)
    attack: Mapped[int] = mapped_column(Integer, nullable=False)
    defense: Mapped[int] = mapped_column(Integer, nullable=False)
    speed: Mapped[int] = mapped_column(Integer, nullable=False)
    agility: Mapped[int] = mapped_column(Integer, nullable=False)

    # Element assigned at scan time (influenced by environmental modifiers)
    element: Mapped[str | None] = mapped_column(String(16), nullable=True)

    # Scan metadata (the conditions under which this Animon was caught)
    scanned_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    scan_latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    scan_longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    scan_time_of_day: Mapped[str | None] = mapped_column(String(16), nullable=True)  # "day"|"night"

    # Squad position (1-3 for active squad, null for bench)
    squad_position: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Relationships
    player: Mapped[Player] = relationship("Player", back_populates="rosters")


# ── Scan history (for familiarity heuristic, Feature 2b) ──────────────────

class ScanHistoryEntry(Base):
    """A record of a past scan, used by the spatiotemporal familiarity engine.

    In production this lives on-device. For MVP development it is stored
    server-side, keyed by player ID, simulating what the device would hold.
    Images are never persisted — only metadata and an optional coarse
    fingerprint hash.
    """

    __tablename__ = "scan_history"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    player_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("players.id"), nullable=False, index=True
    )
    family: Mapped[str] = mapped_column(String(32), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    scanned_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    coarse_feature_hash: Mapped[int | None] = mapped_column(Integer, nullable=True)


# ── Battle state (for PvE gauntlet persistence) ──────────────────────────

class BattleRecord(Base):
    """Persisted state for an in-progress or completed PvE gauntlet run."""

    __tablename__ = "battle_records"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    player_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("players.id"), nullable=False, index=True
    )
    wave: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), default="in_progress", nullable=False
    )  # in_progress | won | lost
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)