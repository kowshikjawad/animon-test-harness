"""
Spatiotemporal familiarity heuristic (Feature 2b).

Maps a new scan against a player's scan history and returns a familiarity
tier — "new encounter", "probably familiar", or "definitely returning" —
based on proximity, recency, and species match.

Per PRD §3 Feature 2b, this is a probabilistic heuristic, not a hard
biometric identity claim. It lives on-device in production; we simulate
it server-side for development (one player = one device).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import StrEnum

import torch
import torch.nn.functional as F

from app.core.types import AnimalFamily, FamiliarityTier


# ── Tunable parameters ───────────────────────────────────────────────────
# These are initial values. The PRD calls for evaluation-driven tuning
# (per §4.1) — adjust after collecting real scan data.

# Per-family proximity radius in metres (tight for small home ranges,
# loose for mobile species). None = not yet calibrated.
FAMILY_PROXIMITY_RADIUS_M: dict[AnimalFamily, float] = {
    AnimalFamily.CANINE: 500.0,    # dogs range widely with owners
    AnimalFamily.FELINE: 200.0,    # cats have smaller territories
    AnimalFamily.AVIAN: 300.0,     # birds move around but return to areas
    AnimalFamily.RODENT: 50.0,     # squirrels/rats stick to small areas
    AnimalFamily.INSECT: 30.0,     # bees/butterflies are localised
}

# Recency half-life in hours — after this long, the memory weight
# drops by 50%.
RECENCY_HALF_LIFE_HOURS: float = 48.0

# Score thresholds for familiarity tiers.
# A match score is a weighted combination of proximity, recency, and
# a small constant for species match.
SCORE_THRESHOLD_PROBABLY: float = 0.4
SCORE_THRESHOLD_DEFINITELY: float = 0.75

# Embedding similarity bonus (cosine similarity between ResNet features).
# 0.0 = no bonus, 1.0 = identical embedding.
EMBEDDING_SIMILARITY_WEIGHT: float = 0.20
EMBEDDING_SIMILARITY_THRESHOLD: float = 0.85  # only apply bonus above this


# ── Data structures ──────────────────────────────────────────────────────

@dataclass(frozen=True)
class ScanTuple:
    """A single scan record in the player's history.

    In production this lives on-device. For development it's stored
    server-side.
    """
    family: AnimalFamily
    latitude: float
    longitude: float
    timestamp: datetime
    coarse_feature_hash: int | None = None
    embedding: list[float] | None = None  # 2048-d ResNet feature vector


@dataclass(frozen=True)
class FamiliarityResult:
    """The result of a familiarity check against scan history."""
    tier: FamiliarityTier
    score: float
    matched_tuple: ScanTuple | None  # the closest historical match, if any


# ── Scoring functions ────────────────────────────────────────────────────

def _haversine_distance_m(
    lat1: float, lon1: float, lat2: float, lon2: float
) -> float:
    """Great-circle distance in metres between two WGS84 coordinates."""
    R = 6_371_000  # Earth radius in metres
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def proximity_score(
    distance_m: float, radius_m: float | None
) -> float:
    """Proximity score: 1.0 at zero distance, decays to 0.0 at radius.

    Uses a linear ramp: score = max(0, 1 - distance / radius).
    If radius is None (uncalibrated family), the score is 0 (no match).
    """
    if radius_m is None or radius_m <= 0:
        return 0.0
    return max(0.0, 1.0 - distance_m / radius_m)


def recency_score(
    elapsed: timedelta, half_life: timedelta | None = None
) -> float:
    """Recency score: 1.0 for just now, exponential decay by half-life.

    score = 0.5 ** (elapsed_hours / half_life_hours)
    """
    if half_life is None:
        half_life = timedelta(hours=RECENCY_HALF_LIFE_HOURS)
    if half_life.total_seconds() <= 0:
        return 0.0
    ratio = elapsed.total_seconds() / half_life.total_seconds()
    return 0.5 ** ratio


def embedding_similarity(a: list[float], b: list[float]) -> float:
    """Cosine similarity between two embedding vectors."""
    if not a or not b or len(a) != len(b):
        return 0.0
    t_a = torch.tensor(a, dtype=torch.float32)
    t_b = torch.tensor(b, dtype=torch.float32)
    return float(F.cosine_similarity(t_a.unsqueeze(0), t_b.unsqueeze(0)).item())


def _local_now() -> datetime:
    """Hook for test injection — override during tests."""
    return datetime.now(timezone.utc)


# ── Main entry point ─────────────────────────────────────────────────────

def check_familiarity(
    current: ScanTuple,
    history: list[ScanTuple],
    now: datetime | None = None,
) -> FamiliarityResult:
    """Compare a new scan against the player's scan history.

    Args:
        current: The current scan to evaluate.
        history: Previous scan history (may be empty).
        now: Current timestamp (injected for deterministic tests).

    Returns:
        FamiliarityResult with a tier and the best-matching historical scan.
    """
    if not history:
        return FamiliarityResult(
            tier=FamiliarityTier.NEW,
            score=0.0,
            matched_tuple=None,
        )

    now = now or _local_now()
    best_score = 0.0
    best_match: ScanTuple | None = None

    radius = FAMILY_PROXIMITY_RADIUS_M.get(current.family)

    current_embedding = current.embedding

    for historic in history:
        # Hard gate: species/family must match (PRD §2b)
        if historic.family != current.family:
            continue

        dist = _haversine_distance_m(
            current.latitude, current.longitude,
            historic.latitude, historic.longitude,
        )
        p_score = proximity_score(dist, radius)

        elapsed = now - historic.timestamp
        r_score = recency_score(elapsed)

        # Weighted combination
        combined = 0.5 * p_score + 0.5 * r_score

        # Embedding similarity bonus (if both scans have embeddings)
        if current_embedding and historic.embedding:
            sim = embedding_similarity(current_embedding, historic.embedding)
            if sim >= EMBEDDING_SIMILARITY_THRESHOLD:
                combined += EMBEDDING_SIMILARITY_WEIGHT * sim

        if combined > best_score:
            best_score = combined
            best_match = historic

    if best_score >= SCORE_THRESHOLD_DEFINITELY:
        tier = FamiliarityTier.DEFINITELY_RETURNING
    elif best_score >= SCORE_THRESHOLD_PROBABLY:
        tier = FamiliarityTier.PROBABLY_FAMILIAR
    else:
        tier = FamiliarityTier.NEW

    return FamiliarityResult(
        tier=tier,
        score=round(best_score, 4),
        matched_tuple=best_match,
    )


# ── Flavor text generator ────────────────────────────────────────────────

FAMILIARITY_MESSAGES: dict[FamiliarityTier, str] = {
    FamiliarityTier.NEW: (
        "A wild presence stirs — this Animon is new to these parts."
    ),
    FamiliarityTier.PROBABLY_FAMILIAR: (
        "Your Animon senses a familiar presence nearby..."
    ),
    FamiliarityTier.DEFINITELY_RETURNING: (
        "An old spirit returns! A familiar presence watches you closely."
    ),
}


def familiarity_message(tier: FamiliarityTier) -> str:
    """Return diegetic flavor text for the familiarity tier."""
    return FAMILIARITY_MESSAGES[tier]