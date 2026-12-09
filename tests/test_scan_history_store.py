"""Tests for the scan history store (global, no player isolation)."""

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


@pytest.fixture(scope="module")
def engine():
    e = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(bind=e)
    yield e
    e.dispose()


@pytest.fixture
def session(engine):
    conn = engine.connect()
    tx = conn.begin()
    sess = Session(bind=conn)
    yield sess
    sess.close()
    tx.rollback()
    conn.close()


_NOW = datetime(2026, 12, 9, 12, 0, 0, tzinfo=timezone.utc)
_LAT, _LNG = 51.5, -0.12


class TestToDomain:
    def test_converts_orm_to_scan_tuple(self, session):
        entry = ScanHistoryEntry(
            id="abc-123",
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


class TestAddScan:
    def test_adds_and_returns_entry(self, session):
        entry = add_scan(session, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=_NOW)
        assert entry.family == "feline"
        assert entry.latitude == _LAT
        assert entry.longitude == _LNG

    def test_with_hash(self, session):
        entry = add_scan(session, AnimalFamily.AVIAN, _LAT, _LNG, coarse_feature_hash=12345, scanned_at=_NOW)
        assert entry.coarse_feature_hash == 12345

    def test_default_timestamp(self, session):
        entry = add_scan(session, AnimalFamily.RODENT, _LAT, _LNG)
        assert entry.scanned_at is not None
        assert entry.id is not None


class TestGetScanHistory:
    def test_empty_history(self, session):
        assert get_scan_history(session) == []

    def test_returns_all_scans(self, session):
        add_scan(session, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=_NOW)
        add_scan(session, AnimalFamily.AVIAN, _LAT + 0.1, _LNG, scanned_at=_NOW)

        history = get_scan_history(session)
        assert len(history) == 2
        assert all(isinstance(h, ScanTuple) for h in history)

    def test_filter_by_family(self, session):
        add_scan(session, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=_NOW)
        add_scan(session, AnimalFamily.AVIAN, _LAT, _LNG, scanned_at=_NOW)

        feline = get_scan_history(session, family=AnimalFamily.FELINE)
        assert len(feline) == 1
        assert feline[0].family == AnimalFamily.FELINE

    def test_max_age_filter(self, session):
        old = _NOW - timedelta(days=100)
        recent = _NOW
        add_scan(session, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=old)
        add_scan(session, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=recent)

        history = get_scan_history(session, max_age=timedelta(days=30))
        assert len(history) == 1

    def test_ordered_most_recent_first(self, session):
        t1 = _NOW - timedelta(hours=10)
        t2 = _NOW - timedelta(hours=5)
        t3 = _NOW
        add_scan(session, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=t1)
        add_scan(session, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=t2)
        add_scan(session, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=t3)

        history = get_scan_history(session)
        assert len(history) == 3
        assert history[0].timestamp == t3
        assert history[1].timestamp == t2
        assert history[2].timestamp == t1

    def test_limit(self, session):
        for i in range(10):
            add_scan(session, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=_NOW - timedelta(hours=i))
        assert len(get_scan_history(session, limit=3)) == 3


class TestCountRecentScans:
    def test_zero(self, session):
        assert count_recent_scans(session) == 0

    def test_counts_global(self, session):
        add_scan(session, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=_NOW)
        add_scan(session, AnimalFamily.AVIAN, _LAT, _LNG, scanned_at=_NOW)
        assert count_recent_scans(session) == 2


class TestPruneExpired:
    def test_prunes_old_entries(self, session):
        old = _NOW - timedelta(days=SCAN_HISTORY_RETENTION_DAYS + 10)
        recent = _NOW
        add_scan(session, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=old)
        add_scan(session, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=recent)

        assert prune_expired(session) == 1
        assert len(get_scan_history(session)) == 1

    def test_no_expired(self, session):
        add_scan(session, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=_NOW)
        assert prune_expired(session) == 0


class TestIntegrationWithFamiliarity:
    def test_scan_then_revisit(self, session):
        from app.core.familiarity import check_familiarity

        add_scan(session, AnimalFamily.FELINE, _LAT, _LNG, scanned_at=_NOW - timedelta(hours=1))

        history = list(get_scan_history(session))
        current = ScanTuple(family=AnimalFamily.FELINE, latitude=_LAT, longitude=_LNG, timestamp=_NOW)
        result = check_familiarity(current, history, now=_NOW)
        assert result.tier.value in ("probably_familiar", "definitely_returning")

    def test_different_family_no_match(self, session):
        from app.core.familiarity import check_familiarity

        add_scan(session, AnimalFamily.CANINE, _LAT, _LNG, scanned_at=_NOW - timedelta(hours=1))

        history = list(get_scan_history(session))
        current = ScanTuple(family=AnimalFamily.FELINE, latitude=_LAT, longitude=_LNG, timestamp=_NOW)
        result = check_familiarity(current, history, now=_NOW)
        assert result.tier.value == "new_encounter"