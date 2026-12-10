"""
SQLAlchemy models for the re-identification system.

A single table: scan_history — records every scan globally (no user concept).
Images are never persisted, only metadata and an optional coarse fingerprint.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import json

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ScanHistoryEntry(Base):
    """A record of a past scan. All scans are global (no player isolation).

    Used by the spatiotemporal familiarity engine to detect whether a new
    scan likely matches a previously-seen animal at a nearby location.
    """

    __tablename__ = "scan_history"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    family: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    scanned_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    coarse_feature_hash: Mapped[int | None] = mapped_column(Integer, nullable=True)
    embedding_json: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON-encoded 2048-d vector