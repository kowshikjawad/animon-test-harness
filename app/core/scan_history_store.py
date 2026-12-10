"""
Scan history store — persists scan records globally and serves them to the
familiarity engine.

All scans are global (no user/player isolation). In production this data
would live on-device; for the prototype it uses the server database.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.familiarity import ScanTuple
from app.core.types import AnimalFamily
from app.models.animon import ScanHistoryEntry


SCAN_HISTORY_RETENTION_DAYS: int = 90


def _to_domain(entry: ScanHistoryEntry) -> ScanTuple:
    """Convert a DB row to a domain ScanTuple."""
    ts = entry.scanned_at
    if ts is not None and ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)

    embedding = None
    if entry.embedding_json:
        try:
            embedding = json.loads(entry.embedding_json)
        except (json.JSONDecodeError, TypeError):
            pass

    return ScanTuple(
        family=AnimalFamily(entry.family),
        latitude=entry.latitude,
        longitude=entry.longitude,
        timestamp=ts,
        coarse_feature_hash=entry.coarse_feature_hash,
        embedding=embedding,
    )


def add_scan(
    db: Session,
    family: AnimalFamily,
    latitude: float,
    longitude: float,
    coarse_feature_hash: int | None = None,
    embedding: list[float] | None = None,
    scanned_at: datetime | None = None,
) -> ScanHistoryEntry:
    """Record a new scan globally."""
    if scanned_at is None:
        scanned_at = datetime.now(timezone.utc)

    embedding_json = json.dumps(embedding) if embedding else None

    entry = ScanHistoryEntry(
        family=family.value,
        latitude=latitude,
        longitude=longitude,
        scanned_at=scanned_at,
        coarse_feature_hash=coarse_feature_hash,
        embedding_json=embedding_json,
    )
    db.add(entry)
    db.flush()
    return entry


def get_scan_history(
    db: Session,
    *,
    max_age: timedelta | None = None,
    family: AnimalFamily | None = None,
    limit: int = 200,
) -> Sequence[ScanTuple]:
    """Return all recent scan history as domain ScanTuples."""
    if max_age is None:
        max_age = timedelta(days=SCAN_HISTORY_RETENTION_DAYS)
    cutoff = datetime.now(timezone.utc) - max_age

    stmt = select(ScanHistoryEntry).where(ScanHistoryEntry.scanned_at >= cutoff)
    if family is not None:
        stmt = stmt.where(ScanHistoryEntry.family == family.value)
    stmt = stmt.order_by(ScanHistoryEntry.scanned_at.desc()).limit(limit)

    result = db.execute(stmt)
    return [_to_domain(row) for row in result.scalars().all()]


def count_recent_scans(db: Session, *, max_age: timedelta | None = None) -> int:
    """Count scans in the active history window."""
    if max_age is None:
        max_age = timedelta(days=SCAN_HISTORY_RETENTION_DAYS)
    cutoff = datetime.now(timezone.utc) - max_age
    stmt = select(ScanHistoryEntry).where(ScanHistoryEntry.scanned_at >= cutoff)
    return len(db.execute(stmt).scalars().all())


def prune_expired(db: Session) -> int:
    """Delete scan history entries older than the retention window."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=SCAN_HISTORY_RETENTION_DAYS)
    stmt = select(ScanHistoryEntry).where(ScanHistoryEntry.scanned_at < cutoff)
    rows = list(db.execute(stmt).scalars().all())
    for row in rows:
        db.delete(row)
    db.flush()
    return len(rows)