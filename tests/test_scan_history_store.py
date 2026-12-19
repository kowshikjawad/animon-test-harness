"""Tests for the scan history store (DINOv2 embedding records)."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.scan_history_store import (
    SCAN_HISTORY_RETENTION_DAYS,
    ScanRecord,
    add_scan,
    count_recent_scans,
    get_scan_history,
    prune_expired,
    _to_record,
)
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


class TestToRecord:
    def test_converts_orm_to_record(self):
        entry = ScanHistoryEntry(
            id="abc-123", family="unknown", latitude=51.5, longitude=-0.12,
            scanned_at=_NOW, embedding_json="[1.0, 2.0, 3.0]",
        )
        rec = _to_record(entry)
        assert isinstance(rec, ScanRecord)
        assert rec.embedding == [1.0, 2.0, 3.0]
        assert rec.latitude == 51.5


class TestAddScan:
    def test_adds_entry(self, session):
        entry = add_scan(session, None, _LAT, _LNG, scanned_at=_NOW)
        assert entry.family == "unknown"
        assert entry.latitude == _LAT

    def test_with_embedding(self, session):
        entry = add_scan(session, None, _LAT, _LNG, embedding=[1.0, 2.0], scanned_at=_NOW)
        assert entry.embedding_json == "[1.0, 2.0]"


class TestGetScanHistory:
    def test_empty(self, session):
        assert get_scan_history(session) == []

    def test_returns_records(self, session):
        add_scan(session, None, _LAT, _LNG, scanned_at=_NOW)
        add_scan(session, None, _LAT + 0.1, _LNG, scanned_at=_NOW)
        history = get_scan_history(session)
        assert len(history) == 2
        assert all(isinstance(h, ScanRecord) for h in history)

    def test_max_age(self, session):
        old = _NOW - timedelta(days=100)
        add_scan(session, None, _LAT, _LNG, scanned_at=old)
        add_scan(session, None, _LAT, _LNG, scanned_at=_NOW)
        assert len(get_scan_history(session, max_age=timedelta(days=30))) == 1

    def test_limit(self, session):
        for i in range(10):
            add_scan(session, None, _LAT, _LNG, scanned_at=_NOW - timedelta(hours=i))
        assert len(get_scan_history(session, limit=3)) == 3

    def test_ordered_most_recent_first(self, session):
        t3 = _NOW; t2 = _NOW - timedelta(hours=5); t1 = _NOW - timedelta(hours=10)
        add_scan(session, None, _LAT, _LNG, scanned_at=t1)
        add_scan(session, None, _LAT, _LNG, scanned_at=t2)
        add_scan(session, None, _LAT, _LNG, scanned_at=t3)
        history = get_scan_history(session)
        assert history[0].timestamp == t3
        assert history[1].timestamp == t2
        assert history[2].timestamp == t1


class TestCountRecentScans:
    def test_zero(self, session):
        assert count_recent_scans(session) == 0

    def test_counts(self, session):
        add_scan(session, None, _LAT, _LNG, scanned_at=_NOW)
        assert count_recent_scans(session) == 1


class TestPruneExpired:
    def test_prunes_old(self, session):
        old = _NOW - timedelta(days=SCAN_HISTORY_RETENTION_DAYS + 10)
        add_scan(session, None, _LAT, _LNG, scanned_at=old)
        add_scan(session, None, _LAT, _LNG, scanned_at=_NOW)
        assert prune_expired(session) == 1
        assert len(get_scan_history(session)) == 1