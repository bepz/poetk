"""What crafts do that only change the mods that an item already has.

Also what corrupting it adds, which isn't a prefix or a suffix.
"""

from collections.abc import Sequence

from poetk import game_data
from poetk_craft_assist.item_text import CopiedItem, CopiedMod
from poetk_craft_assist.omens import OmenEffect
from poetk_craft_assist.results import (
    Group,
    Outcomes,
    OwnMod,
    families,
    happens_to,
    outcomes,
    removable,
)

IMPLICITS = "It also rerolls implicit mods, which Craft assist doesn't read."
NOTHING_TO_ENHANCE = "The item has no mod of this type."
CORRUPTS = (
    "The item can also change in other ways, or not at all. Nobody knows how likely "
    "each result is."
)


def fracture(
    used: game_data.Currency, copied: CopiedItem, effect: OmenEffect
) -> Outcomes:
    """Lock a random mod."""
    mods = [mod for mod in _affixes(copied) if not mod.mod.desecrated]
    return outcomes([happens_to("Fractures", mods)])


def reroll_values(
    used: game_data.Currency, copied: CopiedItem, effect: OmenEffect
) -> Outcomes | None:
    """Roll the numbers of all mods again."""
    if copied.item.rarity is game_data.Rarity.UNIQUE:
        return None  # Nothing is known about its mods.
    mods = [
        mod
        for mod in _affixes(copied)
        if not mod.mod.fractured and any("(" in line.text for line in mod.mod.mod.lines)
    ]
    return outcomes([_happens_to_all("Rerolls the numbers of", mods)], [IMPLICITS])


def add_quality(
    used: game_data.Currency, copied: CopiedItem, effect: OmenEffect
) -> Outcomes:
    """Strengthen the mods of a type."""
    enhanced = frozenset(used.enhances or ())
    mods = [mod for mod in _affixes(copied) if enhanced.intersection(mod.mod.mod.tags)]
    if not mods:
        return Outcomes((), (NOTHING_TO_ENHANCE,))
    return outcomes([_happens_to_all("Strengthens", mods)])


def corrupt(
    used: game_data.Currency, copied: CopiedItem, effect: OmenEffect
) -> Outcomes | None:
    """Corrupt the item, which can add an enchantment."""
    base = copied.item.base
    enchantments = [mod.id for mod in game_data.corruption_mods(base)]
    if not enchantments:
        return None
    added = families(base, dict.fromkeys(enchantments))
    return outcomes([Group("Can add one of", added)], [CORRUPTS])


def sacrifice(
    used: game_data.Currency, copied: CopiedItem, effect: OmenEffect
) -> Outcomes:
    """Improve an enchantment of a corrupted item for a random mod."""
    enchantments = [mod for mod in copied.mods if mod.mod.mod.kind == "corrupted"]
    return outcomes(
        [
            happens_to("Upgrades", enchantments),
            happens_to("Removes", removable(copied, effect)),
        ]
    )


def siphon(
    used: game_data.Currency, copied: CopiedItem, effect: OmenEffect
) -> Outcomes:
    """Remove a random mod of a corrupted item. The others get better."""
    return outcomes([happens_to("Removes", removable(copied, effect))])


def _affixes(copied: CopiedItem) -> Sequence[CopiedMod]:
    return [mod for mod in copied.mods if mod.mod.mod.kind != "corrupted"]


def _happens_to_all(verb: str, mods: Sequence[CopiedMod]) -> Group:
    return Group(verb, [OwnMod(mod, 1) for mod in mods])
