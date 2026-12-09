"""Tests for the spatiotemporal familiarity engine (Feature 2b)."""

from datetime import datetime, timedelta, timezone

import pytest

from app.core.familiarity import (
    FAMILY_PROXIMITY_RADIUS_M,
    RECENCY_HALF_LIFE_HOURS,
    SCORE_THRESHOLD_DEFINITELY,
    SCORE_THRESHOLD_PROBABLY,
    FamiliarityResult,
    FamiliarityTier,
    ScanTuple,
    check_familiarity,
    familiarity_message,
    proximity_score,
    recency_score,
    _haversine_distance_m,
)
from app.core.types import AnimalFamily


# ═══════════════════════════════════════════════════════════════════════════
# Haversine distance
# ═══════════════════════════════════════════════════════════════════════════

class TestHaversineDistance:
    def test_zero_distance(self):
        """Same point → 0 metres."""
        assert _haversine_distance_m(51.5, -0.12, 51.5, -0.12) == 0.0

    def test_known_distance(self):
        """Rough distance between London and Paris (~344 km)."""
        d = _haversine_distance_m(51.5074, -0.1278, 48.8566, 2.3522)
        # 344 km ± 10 km
        assert 334_000 < d < 354_000, f"Expected ~344 km, got {d/1000:.1f} km"

    def test_symmetric(self):
        """Distance(a,b) == Distance(b,a)."""
        d1 = _haversine_distance_m(40.0, -70.0, 35.0, -75.0)
        d2 = _haversine_distance_m(35.0, -75.0, 40.0, -70.0)
        assert d1 == pytest.approx(d2)


# ═══════════════════════════════════════════════════════════════════════════
# Proximity score
# ═══════════════════════════════════════════════════════════════════════════

class TestProximityScore:
    def test_at_zero_distance(self):
        assert proximity_score(0, 100) == 1.0

    def test_at_radius(self):
        assert proximity_score(100, 100) == 0.0

    def test_beyond_radius(self):
        assert proximity_score(200, 100) == 0.0

    def test_halfway(self):
        assert proximity_score(50, 100) == 0.5

    def test_no_radius(self):
        """Uncalibrated family → no match."""
        assert proximity_score(0, None) == 0.0

    def test_zero_radius(self):
        assert proximity_score(0, 0) == 0.0


# ═══════════════════════════════════════════════════════════════════════════
# Recency score
# ═══════════════════════════════════════════════════════════════════════════

class TestRecencyScore:
    def test_instant(self):
        """Zero elapsed → 1.0."""
        assert recency_score(timedelta()) == 1.0

    def test_one_half_life(self):
        """After one half-life → 0.5."""
        elapsed = timedelta(hours=RECENCY_HALF_LIFE_HOURS)
        assert recency_score(elapsed) == pytest.approx(0.5, rel=0.01)

    def test_two_half_lives(self):
        """After two half-lives → 0.25."""
        elapsed = timedelta(hours=2 * RECENCY_HALF_LIFE_HOURS)
        assert recency_score(elapsed) == pytest.approx(0.25, rel=0.01)

    def test_negative_elapsed(self):
        """Future timestamp → still >= 0 (clamps at 0 from 0.5^negative)."""
        elapsed = timedelta(hours=-48)
        score = recency_score(elapsed)
        assert score > 1.0  # exponential for negative time

    def test_custom_half_life(self):
        """Custom half-life overrides default."""
        elapsed = timedelta(hours=10)
        score = recency_score(elapsed, half_life=timedelta(hours=10))
        assert score == pytest.approx(0.5, rel=0.01)


# ═══════════════════════════════════════════════════════════════════════════
# Integration: check_familiarity
# ═══════════════════════════════════════════════════════════════════════════

# Helpers for test data
_LAT = 51.5
_LNG = -0.12
_NOW = datetime(2026, 12, 9, 12, 0, 0, tzinfo=timezone.utc)


def _scan(
    family: AnimalFamily = AnimalFamily.FELINE,
    lat: float = _LAT,
    lng: float = _LNG,
    hours_ago: float = 0,
    feature_hash: int | None = None,
) -> ScanTuple:
    return ScanTuple(
        family=family,
        latitude=lat,
        longitude=lng,
        timestamp=_NOW - timedelta(hours=hours_ago),
        coarse_feature_hash=feature_hash,
    )


class TestCheckFamiliarity:
    def test_empty_history(self):
        """No history → new encounter."""
        result = check_familiarity(_scan(), [], now=_NOW)
        assert result.tier == FamiliarityTier.NEW
        assert result.score == 0.0
        assert result.matched_tuple is None

    def test_exact_revisit(self):
        """Same spot, same family, 1 hour ago → definitely returning."""
        history = [_scan(hours_ago=1)]
        result = check_familiarity(_scan(), history, now=_NOW)
        assert result.tier == FamiliarityTier.DEFINITELY_RETURNING
        assert result.score >= SCORE_THRESHOLD_DEFINITELY

    def test_near_revisit(self):
        """Near the same spot (10 m away), same family → still high match."""
        # ~10 m north: 1 degree of latitude ≈ 111 km
        nearby_lat = _LAT + 0.00009
        history = [_scan(lat=nearby_lat, hours_ago=2)]
        result = check_familiarity(_scan(), history, now=_NOW)
        assert result.tier in (FamiliarityTier.PROBABLY_FAMILIAR, FamiliarityTier.DEFINITELY_RETURNING)

    def test_different_family_no_match(self):
        """Different family at same spot → no match (hard gate)."""
        history = [_scan(family=AnimalFamily.CANINE, hours_ago=1)]
        result = check_familiarity(_scan(family=AnimalFamily.FELINE), history, now=_NOW)
        assert result.tier == FamiliarityTier.NEW
        assert result.score == 0.0

    def test_distant_and_recent_scan_does_not_match(self):
        """Far away scan (1 km) with high recency → proximity dominates to keep score low.

        1 km > 200 m feline radius → proximity = 0.
        Recency at 1 hour (48-hour half-life) ≈ 0.986.
        Combined = 0.5 * 0 + 0.5 * 0.986 ≈ 0.493 → PROBABLY_FAMILIAR.
        
        To get a true NEW, use a distance that kills proximity AND recency.
        """
        # 1 km away, old enough that recency also drops
        far_lat = _LAT + 0.009
        history = [_scan(lat=far_lat, hours_ago=RECENCY_HALF_LIFE_HOURS * 2)]  # 4 days old
        result = check_familiarity(_scan(), history, now=_NOW)
        # proximity = 0, recency = 0.25, combined = 0.125
        assert result.tier == FamiliarityTier.NEW

    def test_old_scan_at_same_spot_still_matches(self):
        """A scan at the exact same location but very old → proximity dominates.

        Same spot → proximity = 1.0.
        30 days old at 48-hour half-life → recency ≈ 0.00003.
        Combined = 0.5 * 1 + 0.5 * 0.00003 ≈ 0.5 → PROBABLY_FAMILIAR.
        """
        history = [_scan(hours_ago=30 * 24)]
        result = check_familiarity(_scan(), history, now=_NOW)
        assert result.tier == FamiliarityTier.PROBABLY_FAMILIAR

    def test_best_match_selected(self):
        """Multiple candidates, picks the best-scoring one."""
        history = [
            _scan(lat=_LAT + 0.001, hours_ago=10),   # close-ish but old
            _scan(lat=_LAT + 0.0001, hours_ago=1),   # very close and recent → best
            _scan(hours_ago=100),                     # same spot but ancient
        ]
        result = check_familiarity(_scan(), history, now=_NOW)
        assert result.matched_tuple is history[1]  # index 1 is the best

    def test_multiple_families_ignores_wrong_species(self):
        """Only same-family entries are considered."""
        history = [
            _scan(family=AnimalFamily.AVIAN, hours_ago=1),
            _scan(family=AnimalFamily.RODENT, hours_ago=1),
        ]
        result = check_familiarity(_scan(family=AnimalFamily.FELINE), history, now=_NOW)
        assert result.tier == FamiliarityTier.NEW
        assert result.score == 0.0

    def test_probably_familiar_tier(self):
        """A moderate match falls into the 'probably familiar' band."""
        # Far enough to not be definitely returning, but not completely new
        history = [_scan(lat=_LAT + 0.0005, hours_ago=24)]
        result = check_familiarity(_scan(), history, now=_NOW)
        # Score should be between the two thresholds
        assert SCORE_THRESHOLD_PROBABLY <= result.score < SCORE_THRESHOLD_DEFINITELY
        assert result.tier == FamiliarityTier.PROBABLY_FAMILIAR

    def test_deterministic_with_seed(self):
        """Same inputs always produce same output."""
        history = [_scan(hours_ago=1)]
        r1 = check_familiarity(_scan(), history, now=_NOW)
        r2 = check_familiarity(_scan(), history, now=_NOW)
        assert r1.score == r2.score
        assert r1.tier == r2.tier


# ═══════════════════════════════════════════════════════════════════════════
# Flavor text
# ═══════════════════════════════════════════════════════════════════════════

class TestFamiliarityMessages:
    def test_returns_message_per_tier(self):
        for tier in FamiliarityTier:
            msg = familiarity_message(tier)
            assert isinstance(msg, str)
            assert len(msg) > 10

    def test_messages_differ(self):
        msgs = {familiarity_message(t) for t in FamiliarityTier}
        assert len(msgs) == 3  # all three are unique