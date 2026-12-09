"""Scan endpoint — the core gameplay loop.

POST /api/v1/scan
    Accepts a cropped image + metadata, classifies the animal family
    (deterministic stub for now), runs the familiarity heuristic, and
    returns an Animon result.
"""

from __future__ import annotations

from datetime import datetime, timezone
from random import Random

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.familiarity import (
    ScanTuple,
    check_familiarity,
    familiarity_message,
)
from app.core.scan_history_store import add_scan, get_scan_history
from app.core.types import AnimalFamily, Element, FamiliarityTier
from app.models.database import get_db
from app.models.animon import Player, RosterEntry
from app.schemas.animon import ScanRequest, ScanResponse, AnimonStats

router = APIRouter(tags=["scan"])

# ── Deterministic stub classifier ─────────────────────────────────────────
# In production this calls the DINOv2 inference service. For now it returns
# a fixed result so the frontend flow is testable end-to-end.

_FAMILIES = list(AnimalFamily)
_ELEMENTS = list(Element)


def _classify_stub(image_base64: str, time_of_day: str | None) -> tuple[AnimalFamily, Element]:
    """Dummy classifier — rotates through families and assigns an element.

    Uses the first byte of the base64 string as a seed so the same image
    always gets the same classification (deterministic).
    """
    seed = ord(image_base64[0]) if image_base64 else 0
    rng = Random(seed)
    family = rng.choice(_FAMILIES)

    # Element affinity: influenced by time of day (PRD §3 Feature 2)
    if time_of_day == "night":
        element = rng.choice([Element.DARK, Element.LIGHT, Element.WATER])
    else:
        element = rng.choice(_ELEMENTS)

    return family, element


# ── Base stats generator ──────────────────────────────────────────────────

def _generate_stats(family: AnimalFamily, element: Element, rng: Random) -> AnimonStats:
    """Generate stats for a newly created Animon.

    Base stats come from the family template, then get a small random
    variance (±10%) and an elemental bonus.
    """
    from app.core.types import FAMILY_BASE_STATS

    base = FAMILY_BASE_STATS[family]

    # Elemental bonus: +5 to a stat depending on element
    element_bonus = {
        Element.FIRE: "attack",
        Element.WATER: "defense",
        Element.EARTH: "hp",
        Element.AIR: "speed",
        Element.LIGHT: "agility",
        Element.DARK: "attack",
    }
    bonus_stat = element_bonus.get(element, "attack")

    stats = {
        "hp": base.hp,
        "attack": base.attack,
        "defense": base.defense,
        "speed": base.speed,
        "agility": base.agility,
    }

    # Small random variance
    for key in stats:
        stats[key] = max(1, int(stats[key] * rng.uniform(0.9, 1.1)))

    # Elemental bonus
    stats[bonus_stat] = stats[bonus_stat] + 5

    return AnimonStats(**stats)


# ── Scan endpoint ──────────────────────────────────────────────────────────

_STUB_SPECIES_ID = "stub-species-001"


@router.post("/scan", response_model=ScanResponse)
def scan(body: ScanRequest, db: Session = Depends(get_db)):
    """Process a scan: classify, check familiarity, create Animon.

    The scan flow:
      1. Receive cropped image + metadata
      2. Classify animal family (stub: deterministic from image hash)
      3. Determine elemental affinity (based on time of day)
      4. Check familiarity against player's scan history
      5. Record the scan in history
      6. Create a RosterEntry for the new Animon
      7. Return the result with stats and flavor text
    """
    # ── Validate player exists (or create anonymous) ─────────────────────
    player_id = body.player_id
    if not player_id:
        raise HTTPException(status_code=400, detail="player_id is required")

    player = db.query(Player).filter(Player.id == player_id).first()
    if not player:
        # Auto-create player on first scan (anonymous access)
        player = Player(id=player_id, username=f"trainer-{player_id[:8]}")
        db.add(player)
        db.flush()

    # ── Classify ──────────────────────────────────────────────────────────
    family, element = _classify_stub(body.image_base64, body.time_of_day)

    # ── Check familiarity ────────────────────────────────────────────────
    history = list(get_scan_history(db, player_id))

    current = ScanTuple(
        family=family,
        latitude=body.latitude or 0.0,
        longitude=body.longitude or 0.0,
        timestamp=datetime.now(timezone.utc),
    )

    familiarity = check_familiarity(current, history)

    # ── Record scan in history ────────────────────────────────────────────
    add_scan(
        db,
        player_id=player_id,
        family=family,
        latitude=body.latitude or 0.0,
        longitude=body.longitude or 0.0,
        scanned_at=current.timestamp,
    )

    # ── Create roster entry ──────────────────────────────────────────────
    rng = Random(body.image_base64[:8] if body.image_base64 else "default")
    stats = _generate_stats(family, element, rng)

    roster_entry = RosterEntry(
        player_id=player_id,
        species_id=_STUB_SPECIES_ID,
        nickname=None,
        level=1,
        element=element.value,
        hp=stats.hp,
        attack=stats.attack,
        defense=stats.defense,
        speed=stats.speed,
        agility=stats.agility,
        scan_latitude=body.latitude,
        scan_longitude=body.longitude,
        scan_time_of_day=body.time_of_day,
    )
    db.add(roster_entry)
    db.commit()

    # ── Build response ───────────────────────────────────────────────────
    msg = (
        f"A wild {element.value.title()}-{family.value.title()} emerges!"
        if familiarity.tier == FamiliarityTier.NEW
        else familiarity_message(familiarity.tier)
    )

    return ScanResponse(
        status="success",
        message=msg,
        animal_family=family,
        animon_species_id=_STUB_SPECIES_ID,
        element=element,
        familiarity_tier=familiarity.tier,
        stats=stats,
    )