import pytest
from poetk_craft_assist.item_text import CopiedItem, parse_item
from poetk_craft_assist.outcomes import outcomes_of
from poetk_craft_assist.reforging import (
    FRACTURED,
    LEVEL_TOO_LOW,
    NO_BETTER_TIER,
    SAME_KIND,
    targets_of,
)
from poetk_craft_assist.results import NOTHING_FITS, UNMEASURED, Family, Outcomes

from poetk import game_data

LIFE = '{ Prefix Modifier "Hale" (Tier: 9) }\n+15(10-19) to maximum Life'
BEST_LIFE = """{ Prefix Modifier "Athlete's" (Tier: 1) }
+143(140-159) to maximum Life"""
FIRE = '{ Suffix Modifier "of the Whelpling" (Tier: 8) }\n+8(6-10)% to Fire Resistance'
FRACTURED_COLD = (
    '{ Fractured Suffix Modifier "of the Seal" }\n+8(6-10)% to Cold Resistance'
)


def amulet(*mods: str, level: int = 80) -> CopiedItem:
    head = "Item Class: Amulets\nRarity: Rare\nGold Amulet"
    return parse_item("\n--------\n".join([head, f"Item Level: {level}", *mods]))


def mark(name: str) -> game_data.Currency:
    return next(used for used in game_data.currency().values() if used.name == name)


def targets(name: str, copied: CopiedItem) -> list[str]:
    """The names of the mods that the mark called ``name`` can go on."""
    return [mod.mod.mod.name for mod in targets_of(mark(name), copied)]


def reforge(name: str, copied: CopiedItem, target: int = 0) -> Outcomes:
    used = mark(name)
    outcomes = outcomes_of(used, copied, target=targets_of(used, copied)[target])
    assert outcomes is not None
    return outcomes


def new_mods(outcomes: Outcomes) -> list[game_data.Mod]:
    return [
        tier.mod
        for family in outcomes.groups[1].results
        if isinstance(family, Family)
        for tier in family.tiers
    ]


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Auric Gold", ["Hale", "of the Whelpling"]),
        ("Bloodvial of Rithva", ["of the Whelpling"]),
        ("Sanguar Oil", ["Hale", "of the Whelpling"]),
    ],
)
def test_marks_go_on_mods_that_arent_fractured(name: str, expected: list[str]) -> None:
    assert targets(name, amulet(LIFE, FIRE, FRACTURED_COLD)) == expected


def test_best_tier_cant_be_upgraded() -> None:
    copied = amulet(BEST_LIFE)

    assert targets("Sanguar Oil", copied) == []
    assert outcomes_of(mark("Sanguar Oil"), copied) == Outcomes((), (NO_BETTER_TIER,))


def test_forgemark_adds_a_mod_of_the_same_kind() -> None:
    outcomes = reforge("Auric Gold", amulet(LIFE, FIRE), target=1)

    assert [group.title for group in outcomes.groups] == ["Replaces", "Adds one of"]
    mods = new_mods(outcomes)
    assert {mod.kind for mod in mods} == {"suffix"}
    assert min(mod.level for mod in mods) >= 35
    assert "FireResistance" in {mod.type for mod in mods}
    assert outcomes.notes[-2:] == (SAME_KIND, FRACTURED)


def test_upgrading_mark_raises_the_tier_by_one() -> None:
    outcomes = reforge("Sanguar Oil", amulet(LIFE, level=20))

    (better,) = new_mods(outcomes)
    assert better.id == "IncreasedLife2"
    assert outcomes.notes == (FRACTURED,)


def test_says_so_if_the_item_level_is_too_low_for_the_better_tier() -> None:
    outcomes = reforge("Sanguar Oil", amulet(LIFE, level=2))

    assert outcomes.notes == (LEVEL_TOO_LOW, FRACTURED)


def test_bloodmark_adds_a_bloodforged_suffix() -> None:
    outcomes = reforge("Bloodvial of Rithva", amulet(LIFE, FIRE))

    mods = new_mods(outcomes)
    assert mods
    assert {(mod.domain, mod.kind) for mod in mods} == {("conquerors", "suffix")}
    assert all("conquerors_maraketh_mod" in mod.tags for mod in mods)
    assert outcomes.notes == (UNMEASURED, FRACTURED)


def test_a_mark_needs_a_mod() -> None:
    outcomes = outcomes_of(mark("Auric Gold"), amulet())

    assert outcomes == Outcomes((), (NOTHING_FITS,))
