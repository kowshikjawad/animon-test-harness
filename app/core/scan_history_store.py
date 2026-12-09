"""
Scan history store — persists scan records and serves them to the
familiarity engine.

In production this is an on-device store. For MVP development it uses
the server database, keyed by player ID, to simulate device-local storage.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.familiarity import ScanTuple
from app.core.types import AnimalFamily
from app.models.animon import ScanHistoryEntry


# How long to retain scan history entries before they are pruned.
# After this period the recency score is effectively zero anyway.
SCAN_HISTORY_RETENTION_DAYS: int = 90


def _to_domain(entry: ScanHistoryEntry) -> ScanTuple:
    """Convert a DB row to a domain ScanTuple.

    SQLite stores datetime values as naive UTC. We reattach the timezone
    so the familiarity engine's aware-datetime arithmetic works.
    """
    ts = entry.scanned_at
    if ts is not None and ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)

    return ScanTuple(
        family=AnimalFamily(entry.family),
        latitude=entry.latitude,
        longitude=entry.longitude,
        timestamp=ts,
        coarse_feature_hash=entry.coarse_feature_hash,
    )


# ── Write ─────────────────────────────────────────────────────────────────

def add_scan(
    db: Session,
    player_id: str,
    family: AnimalFamily,
    latitude: float,
    longitude: float,
    coarse_feature_hash: int | None = None,
    scanned_at: datetime | None = None,
) -> ScanHistoryEntry:
    """Record a new scan in the player's history.

    Returns the created ORM object (already flushed, not committed).
    Caller is responsible for committing the transaction.
    """
    if scanned_at is None:
        scanned_at = datetime.now(timezone.utc)

    entry = ScanHistoryEntry(
        player_id=player_id,
        family=family.value,
        latitude=latitude,
        longitude=longitude,
        scanned_at=scanned_at,
        coarse_feature_hash=coarse_feature_hash,
    )
    db.add(entry)
    db.flush()
    return entry


# ── Read ──────────────────────────────────────────────────────────────────

def get_scan_history(
    db: Session,
    player_id: str,
    *,
    max_age: timedelta | None = None,
    family: AnimalFamily | None = None,
    limit: int = 200,
) -> Sequence[ScanTuple]:
    """Return the player's scan history as domain ScanTuples.

    Args:
        db: SQLAlchemy session.
        player_id: Scoped to this player (simulating on-device isolation).
        max_age: Only return scans newer than this. Defaults to
                 SCAN_HISTORY_RETENTION_DAYS.
        family: Optional family filter.
        limit: Maximum number of records to return (most recent first).

    Returns:
        List of ScanTuples ordered by most recent first.
    """
    if max_age is None:
        max_age = timedelta(days=SCAN_HISTORY_RETENTION_DAYS)

    cutoff = datetime.now(timezone.utc) - max_age

    stmt = select(ScanHistoryEntry).where(
        ScanHistoryEntry.player_id == player_id,
        ScanHistoryEntry.scanned_at >= cutoff,
    )

    if family is not None:
        stmt = stmt.where(ScanHistoryEntry.family == family.value)

    stmt = stmt.order_by(ScanHistoryEntry.scanned_at.desc()).limit(limit)

    result = db.execute(stmt)
    return [_to_domain(row) for row in result.scalars().all()]


def count_recent_scans(
    db: Session,
    player_id: str,
    *,
    max_age: timedelta | None = None,
) -> int:
    """Count how many scans the player has in their active history window."""
    if max_age is None:
        max_age = timedelta(days=SCAN_HISTORY_RETENTION_DAYS)

    cutoff = datetime.now(timezone.utc) - max_age

    stmt = (
        select(ScanHistoryEntry)
        .where(
            ScanHistoryEntry.player_id == player_id,
            ScanHistoryEntry.scanned_at >= cutoff,
        )
    )

    result = db.execute(stmt)
    return len(result.scalars().all())


# ── Maintenance ───────────────────────────────────────────────────────────

def prune_expired(db: Session) -> int:
    """Delete scan history entries older than the retention window.

    Returns the number of deleted rows.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=SCAN_HISTORY_RETENTION_DAYS)

    stmt = select(ScanHistoryEntry).where(
        ScanHistoryEntry.scanned_at < cutoff
    )
    result = db.execute(stmt)
    rows = list(result.scalars().all())
    count = len(rows)

    for row in rows:
        db.delete(row)
    db.flush()
    return count