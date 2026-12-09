"""Tests for core type definitions."""

from app.core.types import AnimalFamily, FamiliarityTier


class TestAnimalFamily:
    def test_five_families(self):
        assert len(AnimalFamily) == 5

    def test_values(self):
        assert AnimalFamily.CANINE.value == "canine"
        assert AnimalFamily.FELINE.value == "feline"
        assert AnimalFamily.AVIAN.value == "avian"
        assert AnimalFamily.RODENT.value == "rodent"
        assert AnimalFamily.INSECT.value == "insect"


class TestFamiliarityTier:
    def test_three_tiers(self):
        assert len(FamiliarityTier) == 3

    def test_values(self):
        assert FamiliarityTier.NEW.value == "new_encounter"
        assert FamiliarityTier.PROBABLY_FAMILIAR.value == "probably_familiar"
        assert FamiliarityTier.DEFINITELY_RETURNING.value == "definitely_returning"