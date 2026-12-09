"""
Core type definitions for the Animon GO game system.

Maps to PRD §3 Feature 3 (Elemental Matrix) and MVP scope (5 families).
"""

from enum import StrEnum


# ── Animal families (MVP: 5 families) ──────────────────────────────────────

class AnimalFamily(StrEnum):
    CANINE = "canine"       # Domestic dogs, foxes
    FELINE = "feline"       # Domestic cats, strays
    AVIAN = "avian"         # Pigeons, crows, waterfowl, songbirds
    RODENT = "rodent"       # Squirrels, mice, rats
    INSECT = "insect"       # Bees, butterflies, spiders, beetles


# ── Elements (4 core + Light/Dark) ─────────────────────────────────────────

class Element(StrEnum):
    FIRE = "fire"
    WATER = "water"
    EARTH = "earth"
    AIR = "air"
    LIGHT = "light"
    DARK = "dark"


# ── Familiarity tiers (Feature 2b) ────────────────────────────────────────

class FamiliarityTier(StrEnum):
    NEW = "new_encounter"
    PROBABLY_FAMILIAR = "probably_familiar"
    DEFINITELY_RETURNING = "definitely_returning"


# ── Elemental effectiveness matrix ─────────────────────────────────────────
# Key: (attacker_element, defender_element) → multiplier
# Default 1.0 for neutral interactions.

ELEMENTAL_MATRIX: dict[tuple[Element, Element], float] = {
    (Element.FIRE, Element.WATER): 0.5,
    (Element.FIRE, Element.EARTH): 0.5,
    (Element.FIRE, Element.AIR): 2.0,
    (Element.WATER, Element.FIRE): 2.0,
    (Element.WATER, Element.EARTH): 2.0,
    (Element.WATER, Element.AIR): 0.5,
    (Element.EARTH, Element.FIRE): 2.0,
    (Element.EARTH, Element.WATER): 0.5,
    (Element.EARTH, Element.AIR): 0.5,
    (Element.AIR, Element.FIRE): 0.5,
    (Element.AIR, Element.WATER): 2.0,
    (Element.AIR, Element.EARTH): 2.0,
    (Element.LIGHT, Element.DARK): 2.0,
    (Element.DARK, Element.LIGHT): 2.0,
}


def effectiveness_multiplier(attacker: Element, defender: Element) -> float:
    """Return the damage multiplier for an attack against a defender."""
    return ELEMENTAL_MATRIX.get((attacker, defender), 1.0)


# ── Base stat templates per family ────────────────────────────────────────
# Each Animon has: hp, attack, defense, speed, agility
# Values are the base before environmental modifiers and leveling.

from dataclasses import dataclass


@dataclass(frozen=True)
class BaseStats:
    hp: int
    attack: int
    defense: int
    speed: int
    agility: int


FAMILY_BASE_STATS: dict[AnimalFamily, BaseStats] = {
    AnimalFamily.CANINE: BaseStats(hp=90, attack=75, defense=65, speed=70, agility=60),
    AnimalFamily.FELINE: BaseStats(hp=75, attack=85, defense=55, speed=80, agility=90),
    AnimalFamily.AVIAN: BaseStats(hp=65, attack=70, defense=50, speed=95, agility=85),
    AnimalFamily.RODENT: BaseStats(hp=55, attack=55, defense=45, speed=90, agility=80),
    AnimalFamily.INSECT: BaseStats(hp=60, attack=65, defense=70, speed=65, agility=70),
}