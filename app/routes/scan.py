"""Scan endpoint — the core re-identification loop.

POST /api/v1/scan
    Accepts a cropped image, classifies the animal family (deterministic stub
    for now), runs the familiarity heuristic against global scan history,
    and returns the result.

GET /api/v1/scan/history/count
    Returns the total number of scans recorded.
"""

from __future__ import annotations

from datetime import datetime, timezone
from random import Random

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.familiarity import ScanTuple, check_familiarity, familiarity_message
from app.core.scan_history_store import add_scan, get_scan_history, count_recent_scans
from app.core.types import AnimalFamily, FamiliarityTier
from app.models.database import get_db
from app.schemas.animon import ScanRequest, ScanResponse

router = APIRouter(tags=["scan"])


class ScanCountResponse(BaseModel):
    count: int


@router.get("/scan/history/count", response_model=ScanCountResponse)
def scan_count(db: Session = Depends(get_db)):
    """Return the total number of scans currently in the database."""
    return ScanCountResponse(count=count_recent_scans(db))

_FAMILIES = list(AnimalFamily)


def _classify_stub(image_base64: str) -> AnimalFamily:
    """Dummy classifier — deterministic from the image bytes."""
    seed = ord(image_base64[0]) if image_base64 else 0
    return Random(seed).choice(_FAMILIES)


@router.post("/scan", response_model=ScanResponse)
def scan(body: ScanRequest, db: Session = Depends(get_db)):
    """Process a scan: classify family, check familiarity against history."""
    family = _classify_stub(body.image_base64)

    # Load global scan history
    history = list(get_scan_history(db))

    now = datetime.now(timezone.utc)
    current = ScanTuple(
        family=family,
        latitude=body.latitude or 0.0,
        longitude=body.longitude or 0.0,
        timestamp=now,
    )

    familiarity = check_familiarity(current, history, now=now)

    # Record this scan globally
    add_scan(
        db,
        family=family,
        latitude=body.latitude or 0.0,
        longitude=body.longitude or 0.0,
        scanned_at=now,
    )
    db.commit()

    # Pick message
    msg = (
        f"Identified: {family.value.title()}"
        if familiarity.tier == FamiliarityTier.NEW
        else familiarity_message(familiarity.tier)
    )

    return ScanResponse(
        status="success",
        message=msg,
        animal_family=family,
        familiarity_tier=familiarity.tier,
    )