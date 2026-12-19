"""
Scan history store — persists scan records globally.

Each scan records a DINOv2 embedding + location + timestamp for
re-identification via cosine similarity.

All scans are global (no user/player isolation).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.animon import ScanHistoryEntry


SCAN_HISTORY_RETENTION_DAYS: int = 90


@dataclass
class ScanRecord:
    """A historical scan record for similarity comparison."""
    id: str
    embedding: list[float] | None
    latitude: float
    longitude: float
    timestamp: datetime
    family: str | None = None  # kept for backward compat, not used for matching


def _to_record(entry: ScanHistoryEntry) -> ScanRecord:
    ts = entry.scanned_at
    if ts is not None and ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    embedding = None
    if entry.embedding_json:
        try:
            embedding = json.loads(entry.embedding_json)
        except (json.JSONDecodeError, TypeError):
            pass
    return ScanRecord(
        id=entry.id,
        embedding=embedding,
        latitude=entry.latitude,
        longitude=entry.longitude,
        timestamp=ts,
        family=entry.family,
    )


def add_scan(
    db: Session,
    family: str | None,
    latitude: float,
    longitude: float,
    embedding: list[float] | None = None,
    scanned_at: datetime | None = None,
) -> ScanHistoryEntry:
    if scanned_at is None:
        scanned_at = datetime.now(timezone.utc)
    embedding_json = json.dumps(embedding) if embedding else None
    entry = ScanHistoryEntry(
        family=family or "unknown",
        latitude=latitude,
        longitude=longitude,
        scanned_at=scanned_at,
        embedding_json=embedding_json,
    )
    db.add(entry)
    db.flush()
    return entry


def get_scan_history(
    db: Session,
    *,
    max_age: timedelta | None = None,
    limit: int = 200,
) -> Sequence[ScanRecord]:
    if max_age is None:
        max_age = timedelta(days=SCAN_HISTORY_RETENTION_DAYS)
    cutoff = datetime.now(timezone.utc) - max_age
    stmt = (
        select(ScanHistoryEntry)
        .where(ScanHistoryEntry.scanned_at >= cutoff)
        .order_by(ScanHistoryEntry.scanned_at.desc())
        .limit(limit)
    )
    return [_to_record(row) for row in db.execute(stmt).scalars().all()]


def count_recent_scans(db: Session, *, max_age: timedelta | None = None) -> int:
    if max_age is None:
        max_age = timedelta(days=SCAN_HISTORY_RETENTION_DAYS)
    cutoff = datetime.now(timezone.utc) - max_age
    stmt = select(ScanHistoryEntry).where(ScanHistoryEntry.scanned_at >= cutoff)
    return len(db.execute(stmt).scalars().all())


def prune_expired(db: Session) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(days=SCAN_HISTORY_RETENTION_DAYS)
    stmt = select(ScanHistoryEntry).where(ScanHistoryEntry.scanned_at < cutoff)
    rows = list(db.execute(stmt).scalars().all())
    for row in rows:
        db.delete(row)
    db.flush()
    return len(rows)