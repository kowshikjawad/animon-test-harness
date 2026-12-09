"""
Core type definitions for the re-identification system.

Stripped down from the game version: only animal families and familiarity tiers.
"""

from __future__ import annotations

from enum import StrEnum


class AnimalFamily(StrEnum):
    CANINE = "canine"
    FELINE = "feline"
    AVIAN = "avian"
    RODENT = "rodent"
    INSECT = "insect"


class FamiliarityTier(StrEnum):
    NEW = "new_encounter"
    PROBABLY_FAMILIAR = "probably_familiar"
    DEFINITELY_RETURNING = "definitely_returning"