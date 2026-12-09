"""Tests for core type definitions and elemental matrix."""

import pytest

from app.core.types import (
    AnimalFamily,
    Element,
    FAMILY_BASE_STATS,
    ELEMENTAL_MATRIX,
    effectiveness_multiplier,
)


class TestAnimalFamily:
    def test_five_families(self):
        assert len(AnimalFamily) == 5
        assert AnimalFamily.CANINE.value == "canine"
        assert AnimalFamily.FELINE.value == "feline"
        assert AnimalFamily.AVIAN.value == "avian"
        assert AnimalFamily.RODENT.value == "rodent"
        assert AnimalFamily.INSECT.value == "insect"


class TestElement:
    def test_six_elements(self):
        assert len(Element) == 6


class TestElementalMatrix:
    def test_fire_vs_water_is_half(self):
        assert effectiveness_multiplier(Element.FIRE, Element.WATER) == 0.5

    def test_water_vs_fire_is_double(self):
        assert effectiveness_multiplier(Element.WATER, Element.FIRE) == 2.0

    def test_light_vs_dark_is_double(self):
        assert effectiveness_multiplier(Element.LIGHT, Element.DARK) == 2.0

    def test_neutral_is_one(self):
        assert effectiveness_multiplier(Element.FIRE, Element.LIGHT) == 1.0
        assert effectiveness_multiplier(Element.EARTH, Element.DARK) == 1.0

    def test_matrix_symmetric_entries(self):
        """Every offensive entry should have a corresponding defensive entry.

        Light/Dark is a special case: both sides are strong against each other
        (2.0 each), so the reciprocal is not 1/mult.
        """
        for (att, defe), mult in ELEMENTAL_MATRIX.items():
            reciprocal = ELEMENTAL_MATRIX.get((defe, att))
            if reciprocal is None:
                continue
            # Light/Dark: both hit each other for 2x — skip reciprocal check
            if {att, defe} == {Element.LIGHT, Element.DARK}:
                assert mult == 2.0 and reciprocal == 2.0
            else:
                assert reciprocal == pytest.approx(1.0 / mult), (
                    f"{att}→{defe}={mult}, but {defe}→{att}={reciprocal}"
                )


class TestFamilyBaseStats:
    def test_each_family_has_stats(self):
        assert len(FAMILY_BASE_STATS) == 5
        for family, stats in FAMILY_BASE_STATS.items():
            assert isinstance(family, AnimalFamily)
            assert stats.hp > 0
            assert stats.attack > 0
            assert stats.defense > 0
            assert stats.speed > 0
            assert stats.agility > 0

    def test_feline_is_fastest(self):
        feline = FAMILY_BASE_STATS[AnimalFamily.FELINE]
        canine = FAMILY_BASE_STATS[AnimalFamily.CANINE]
        assert feline.agility > canine.agility
        assert feline.speed > canine.speed