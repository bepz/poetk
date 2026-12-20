from dataclasses import replace

import pytest
from poetk_craft_assist.desecration import CHOICE
from poetk_craft_assist.item_text import CopiedItem, CopiedMod
from poetk_craft_assist.outcomes import outcomes_of
from poetk_craft_assist.results import NOTHING_FITS, Family, Group, Outcomes

from poetk import game_data

ALWAYS = "Always offers one of"
SPECIAL = "Can offer, only from bones"
ORDINARY = "Can offer, like other currency"

PREFIXES = (
    "IncreasedLife1",
    "IncreasedMana1",
    "IncreasedPhysicalDamageReductionRating1",
)
SUFFIXES = ("FireResist1", "ColdResist1", "LightningResist1")


def amulet(*mods: str, fractured: str = "") -> CopiedItem:
    """A rare amulet with the mods that have the ids ``mods``."""
    base = next(b for b in game_data.base_items().values() if b.name == "Gold Amulet")
    own = tuple(
        CopiedMod(
            game_data.ItemMod(game_data.mods()[mod], fractured=mod == fractured), 1, ""
        )
        for mod in mods
    )
    item = game_data.Item(
        base=base,
        level=80,
        rarity=game_data.Rarity.RARE,
        mods=tuple(mod.mod for mod in own),
    )
    return CopiedItem("Gold Amulet", item, own)


def desecrate(
    copied: CopiedItem, *omens: str, bone: str = "Preserved Collarbone"
) -> Outcomes:
    used = next(used for used in game_data.currency().values() if used.name == bone)
    ids = {omen.name: omen.id for omen in game_data.omens().values()}
    outcomes = outcomes_of(used, copied, [ids[omen] for omen in omens])
    assert outcomes is not None
    return outcomes


def groups(outcomes: Outcomes) -> dict[str, Group]:
    return {group.title: group for group in outcomes.groups}


def mods(outcomes: Outcomes, title: str) -> list[game_data.Mod]:
    """The mods that the group called ``title`` offers."""
    return [
        tier.mod
        for family in groups(outcomes)[title].results
        if isinstance(family, Family)
        for tier in family.tiers
    ]


def test_bone_offers_its_own_mods_and_ordinary_ones() -> None:
    outcomes = desecrate(amulet("IncreasedLife1"))

    assert list(groups(outcomes)) == [SPECIAL, ORDINARY]
    assert {mod.domain for mod in mods(outcomes, SPECIAL)} == {"desecrated"}
    assert {mod.domain for mod in mods(outcomes, ORDINARY)} == {"item"}
    assert "IncreasedLife" not in {mod.type for mod in mods(outcomes, ORDINARY)}
    assert outcomes.notes == (CHOICE,)


def test_ancient_bone_offers_no_low_mods() -> None:
    outcomes = desecrate(amulet(), bone="Ancient Collarbone")

    assert min(mod.level for mod in mods(outcomes, ORDINARY)) >= 40


def test_altered_bone_offers_more() -> None:
    usual = {mod.id for mod in mods(desecrate(amulet()), SPECIAL)}
    altered = desecrate(amulet(), bone="Altered Collarbone")

    assert usual < {mod.id for mod in mods(altered, SPECIAL)}


def test_full_item_loses_a_mod_first() -> None:
    outcomes = desecrate(amulet(*PREFIXES, *SUFFIXES))

    removed = groups(outcomes)["Removes one of"].results
    assert [result.chance for result in removed] == pytest.approx([1 / 6] * 6)
    # Each can come back if it was removed.
    assert "IncreasedLife" in {mod.type for mod in mods(outcomes, ORDINARY)}


@pytest.mark.parametrize(
    ("omen", "kind"),
    [
        ("Omen of Sinistral Necromancy", "prefix"),
        ("Omen of Dextral Necromancy", "suffix"),
    ],
)
def test_omen_decides_the_kind(omen: str, kind: str) -> None:
    outcomes = desecrate(amulet(), omen)

    offered = [*mods(outcomes, SPECIAL), *mods(outcomes, ORDINARY)]
    assert {mod.kind for mod in offered} == {kind}


def test_omen_for_a_full_side_removes_a_mod_of_it() -> None:
    outcomes = desecrate(amulet(*PREFIXES), "Omen of Sinistral Necromancy")

    assert len(groups(outcomes)["Removes one of"].results) == 3


def test_lords_omen_guarantees_one_of_their_mods() -> None:
    outcomes = desecrate(amulet(), "Omen of the Sovereign")

    assert list(groups(outcomes)) == [ALWAYS, SPECIAL, ORDINARY]
    assert all("ulaman_mod" in mod.tags for mod in mods(outcomes, ALWAYS))
    assert not any("ulaman_mod" in mod.tags for mod in mods(outcomes, SPECIAL))


def test_putrefaction_replaces_all_but_fractured_mods() -> None:
    copied = amulet(*PREFIXES, *SUFFIXES, fractured="IncreasedLife1")

    outcomes = desecrate(copied, "Omen of Putrefaction")

    assert [result.chance for result in groups(outcomes)["Removes"].results] == [1] * 5
    types = {mod.type for mod in mods(outcomes, ORDINARY)}
    assert "IncreasedLife" not in types
    assert "FireResistance" in types


def test_says_so_if_nothing_can_make_room() -> None:
    magic = amulet("IncreasedLife1", fractured="IncreasedLife1")
    full = replace(magic, item=replace(magic.item, rarity=game_data.Rarity.MAGIC))

    outcomes = desecrate(full, "Omen of Sinistral Necromancy")

    assert outcomes == Outcomes((), (NOTHING_FITS,))
