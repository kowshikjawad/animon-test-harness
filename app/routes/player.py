"""Player and roster API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.scan_history_store import get_scan_history
from app.models.database import get_db
from app.models.animon import Player, RosterEntry
from app.core.types import Element
from app.schemas.animon import AnimonStats, PlayerCreate, PlayerResponse, RosterEntryResponse

router = APIRouter(tags=["players"])


@router.post("/players", response_model=PlayerResponse, status_code=201)
def create_player(body: PlayerCreate, db: Session = Depends(get_db)):
    """Create a new player account."""
    existing = db.query(Player).filter(Player.username == body.username).first()
    if existing:
        raise HTTPException(status_code=409, detail="Username already taken")

    player = Player(username=body.username)
    db.add(player)
    db.commit()
    db.refresh(player)
    return PlayerResponse(id=player.id, username=player.username, created_at=player.created_at)


@router.get("/players/{player_id}/roster", response_model=list[RosterEntryResponse])
def get_roster(player_id: str, db: Session = Depends(get_db)):
    """Return the player's current roster of Animons."""
    player = db.query(Player).filter(Player.id == player_id).first()
    if not player:
        raise HTTPException(status_code=404, detail="Player not found")

    entries: list[RosterEntryResponse] = []
    for entry in db.query(RosterEntry).filter(RosterEntry.player_id == player_id).all():
        species = entry.species_id  # simplified; full species lookup in later slice
        entries.append(RosterEntryResponse(
            id=entry.id,
            species_name=species,
            nickname=entry.nickname,
            level=entry.level,
            element=Element(entry.element) if entry.element else Element.LIGHT,
            stats=AnimonStats(
                hp=entry.hp, attack=entry.attack, defense=entry.defense,
                speed=entry.speed, agility=entry.agility,
            ),
            squad_position=entry.squad_position,
        ))
    return entries