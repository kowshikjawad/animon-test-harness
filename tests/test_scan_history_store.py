"""Tests for the scan history store (Feature 2b persistence layer)."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.familiarity import ScanTuple
from app.core.scan_history_store import (
    SCAN_HISTORY_RETENTION_DAYS,
    add_scan,
    count_recent_scans,
    get_scan_history,
    prune_expired,
    _to_domain,
)
from app.core.types import AnimalFamily
from app.models.animon import ScanHistoryEntry
from app.models.database import Base


# ═══════════════════════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════════════════════

@pytest.fixture(scope="module")
def engine():
    """In-memory SQLite engine for testing."""
    e = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(bind=e)
    yield e
    e.dispose()


@pytest.fixture
def session(engine):
    """Fresh transaction-scoped session per test."""
    conn = engine.connect()
    tx = conn.begin()
    sess = Session(bind=conn)
    yield sess
    sess.close()
    tx.rollback()
    conn.close()


_TEST_PLAYER_ID = "player-001"
_NOW = datetime(2026, 12, 9, 12, 0, 0, tzinfo=timezone.utc)
_LAT, _LNG = 51.5, -0.12


# ═══════════════════════════════════════════════════════════════════════════
# Unit: _to_domain conversion
# ═══════════════════════════════════════════════════════════════════════════

class TestToDomain:
    def test_converts_orm_to_scan_tuple(self, session):
        entry = ScanHistoryEntry(
            id="abc-123",
            player_id=_TEST_PLAYER_ID,
            family="feline",
            latitude=51.5,
            longitude=-0.12,
            scanned_at=_NOW,
            coarse_feature_hash=42,
        )
        domain = _to_domain(entry)
        assert isinstance(domain, ScanTuple)
        assert domain.family == AnimalFamily.FELINE
        assert domain.latitude == 51.5
        assert domain.longitude == -0.12
        assert domain.timestamp == _NOW
        assert domain.coarse_feature_hash == 42

    def test_none_hash(self, session):
        entry = ScanHistoryEntry(
            id="abc-124",
            player_id=_TEST_PLAYER_ID,
            family="avian",
            latitude=50.0,
            longitude=0.0,
            scanned_at=_NOW,
            coarse_feature_hash=None,
        )
        domain = _to_domain(entry)
        assert domain.coarse_feature_hash is None


# ═══════════════════════════════════════════════════════════════════════════
# Integration: add_scan
# ═══════════════════════════════════════════════════════════════════════════

class TestAddScan:
    def test_adds_and_returns_entry(self, session):
        entry = add_scan(
            session, _TEST_PLAYER_ID, AnimalFamily.FELINE, _LAT, _LNG,
            scanned_at=_NOW,
        )
        assert entry.player_id == _TEST_PLAYER_ID
        assert entry.family == "feline"
        assert entry.latitude == _LAT
        assert entry.longitude == _LNG
        assert entry.coarse_feature_hash is None

    def test_with_hash(self, session):
        entry = add_scan(
            session, _TEST_PLAYER_ID, AnimalFamily.AVIAN, _LAT, _LNG,
            coarse_feature_hash=12345,
            scanned_at=_NOW,
        )
        assert entry.coarse_feature_hash == 12345

    def test_default_timestamp(self, session):
        entry = add_scan(
            session, _TEST_PLAYER_ID, AnimalFamily.RODENT, _LAT, _LNG,
        )
        assert entry.scanned_at is not None
        assert entry.id is not None


# ═══════════════════════════════════════════════════════════════════════════
# Integration: get_scan_history
# ═══════════════════════════════════════════════════════════════════════════

class TestGetScanHistory:
    def test_empty_history(self, session):
        history = get_scan_history(session, _TEST_PLAYER_ID)
        assert history == []

    def test_returns_scan_tuples_for_player(self, session):
        add_scan(session, _TEST_PLAYER_ID, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=_NOW)
        add_scan(session, _TEST_PLAYER_ID, AnimalFamily.AVIAN, _LAT + 0.1, _LNG, scanned_at=_NOW)

        history = get_scan_history(session, _TEST_PLAYER_ID)
        assert len(history) == 2
        assert all(isinstance(h, ScanTuple) for h in history)

    def test_scoped_to_player(self, session):
        add_scan(session, _TEST_PLAYER_ID, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=_NOW)
        add_scan(session, "player-002", AnimalFamily.FELINE, _LAT, _LNG, scanned_at=_NOW)

        history = get_scan_history(session, _TEST_PLAYER_ID)
        assert len(history) == 1  # only player-001's scans

    def test_filter_by_family(self, session):
        add_scan(session, _TEST_PLAYER_ID, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=_NOW)
        add_scan(session, _TEST_PLAYER_ID, AnimalFamily.AVIAN, _LAT, _LNG, scanned_at=_NOW)

        feline_history = get_scan_history(session, _TEST_PLAYER_ID, family=AnimalFamily.FELINE)
        assert len(feline_history) == 1
        assert feline_history[0].family == AnimalFamily.FELINE

    def test_max_age_filter(self, session):
        old = _NOW - timedelta(days=100)
        recent = _NOW
        add_scan(session, _TEST_PLAYER_ID, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=old)
        add_scan(session, _TEST_PLAYER_ID, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=recent)

        # Only scans from last 30 days
        history = get_scan_history(
            session, _TEST_PLAYER_ID, max_age=timedelta(days=30)
        )
        assert len(history) == 1
        assert history[0].timestamp == recent

    def test_ordered_most_recent_first(self, session):
        t1 = _NOW - timedelta(hours=10)
        t2 = _NOW - timedelta(hours=5)
        t3 = _NOW
        add_scan(session, _TEST_PLAYER_ID, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=t1)
        add_scan(session, _TEST_PLAYER_ID, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=t2)
        add_scan(session, _TEST_PLAYER_ID, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=t3)

        history = get_scan_history(session, _TEST_PLAYER_ID)
        assert len(history) == 3
        assert history[0].timestamp == t3  # most recent first
        assert history[1].timestamp == t2
        assert history[2].timestamp == t1

    def test_limit(self, session):
        for i in range(10):
            add_scan(
                session, _TEST_PLAYER_ID, AnimalFamily.FELINE, _LAT, _LNG,
                scanned_at=_NOW - timedelta(hours=i),
            )

        history = get_scan_history(session, _TEST_PLAYER_ID, limit=3)
        assert len(history) == 3


# ═══════════════════════════════════════════════════════════════════════════
# Integration: count_recent_scans
# ═══════════════════════════════════════════════════════════════════════════

class TestCountRecentScans:
    def test_zero(self, session):
        assert count_recent_scans(session, _TEST_PLAYER_ID) == 0

    def test_counts_own_scans(self, session):
        add_scan(session, _TEST_PLAYER_ID, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=_NOW)
        add_scan(session, "player-002", AnimalFamily.FELINE, _LAT, _LNG, scanned_at=_NOW)

        assert count_recent_scans(session, _TEST_PLAYER_ID) == 1

    def test_respects_max_age(self, session):
        old = _NOW - timedelta(days=200)
        add_scan(session, _TEST_PLAYER_ID, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=old)
        assert count_recent_scans(session, _TEST_PLAYER_ID, max_age=timedelta(days=30)) == 0


# ═══════════════════════════════════════════════════════════════════════════
# Integration: prune_expired
# ═══════════════════════════════════════════════════════════════════════════

class TestPruneExpired:
    def test_prunes_old_entries(self, session):
        old = _NOW - timedelta(days=SCAN_HISTORY_RETENTION_DAYS + 10)
        recent = _NOW
        add_scan(session, _TEST_PLAYER_ID, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=old)
        add_scan(session, _TEST_PLAYER_ID, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=recent)

        deleted = prune_expired(session)
        assert deleted == 1

        remaining = get_scan_history(session, _TEST_PLAYER_ID)
        assert len(remaining) == 1

    def test_no_expired(self, session):
        add_scan(session, _TEST_PLAYER_ID, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=_NOW)
        deleted = prune_expired(session)
        assert deleted == 0


# ═══════════════════════════════════════════════════════════════════════════
# End-to-end: store + familiarity engine integration
# ═══════════════════════════════════════════════════════════════════════════

class TestStoreAndFamiliarity:
    def test_scan_then_revisit_returns_familiar(self, session):
        """Full flow: add scan → query history → check_familiarity sees match."""
        from app.core.familiarity import check_familiarity

        # First scan
        add_scan(
            session, _TEST_PLAYER_ID, AnimalFamily.FELINE, _LAT, _LNG,
            scanned_at=_NOW - timedelta(hours=1),
        )

        history = list(get_scan_history(session, _TEST_PLAYER_ID))

        # New scan at same spot
        current = ScanTuple(
            family=AnimalFamily.FELINE,
            latitude=_LAT,
            longitude=_LNG,
            timestamp=_NOW,
        )
        result = check_familiarity(current, history, now=_NOW)
        assert result.tier.value in ("probably_familiar", "definitely_returning")
        assert result.score > 0.4

    def test_new_family_no_match(self, session):
        """Different family at same spot → no familiarity match."""
        from app.core.familiarity import check_familiarity

        add_scan(
            session, _TEST_PLAYER_ID, AnimalFamily.CANINE, _LAT, _LNG,
            scanned_at=_NOW - timedelta(hours=1),
        )

        history = list(get_scan_history(session, _TEST_PLAYER_ID))

        current = ScanTuple(
            family=AnimalFamily.FELINE,  # different family
            latitude=_LAT,
            longitude=_LNG,
            timestamp=_NOW,
        )
        result = check_familiarity(current, history, now=_NOW)
        assert result.tier.value == "new_encounter"