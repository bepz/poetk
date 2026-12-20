"""What a currency or an essence can do to an item, and how likely it is."""

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import replace
from functools import partial

from poetk import game_data
from poetk_craft_assist import own_mods, rolling
from poetk_craft_assist.certain_mods import convert, use_emotion, use_essence
from poetk_craft_assist.desecration import desecrate, is_bone
from poetk_craft_assist.item_text import CopiedItem, CopiedMod
from poetk_craft_assist.omens import OmenEffect, combined
from poetk_craft_assist.reforging import is_mark, reforge
from poetk_craft_assist.results import (
    NOTHING_TO_REMOVE,
    Group,
    Outcomes,
    adds,
    families,
    happens_to,
    happens_to_all,
    notes_on_estimates,
    outcomes,
    removable,
)
from poetk_craft_assist.rolling import Chances, shares

ATLAS = "Tablets need a passive skill of the Atlas for this."

_MODS_OF_ALCHEMY = 4
_NEEDS_ATLAS = frozenset(
    {"transmute_to_rare", "upgrade_magic_to_rare", "add_mod_to_rare", "reroll"}
)
"""The actions of currency that only work on tablets with a passive skill."""


def outcomes_of(
    used: game_data.Currency | game_data.Essence,
    copied: CopiedItem,
    omens: Collection[str] = (),
    target: CopiedMod | None = None,
) -> Outcomes | None:
    """What ``used`` can do to an item, or `None` if poetk can't tell.

    Args:
        used: What is used. It has to work on the item.
        copied: The item.
        omens: The ids of the active omens, which have to be in `omens.EFFECTS`.
        target: The mod that a mark goes on, one of `reforging.targets_of`.
    """
    effect = combined(omens)
    if isinstance(used, game_data.Essence):
        return use_essence(used, copied, effect)
    if is_bone(used):
        return desecrate(used, copied, effect)
    if is_mark(used):
        return reforge(used, copied, target)
    use = _USES.get(used.action)
    found = None if use is None else use(used, copied, effect)
    if (
        found is not None
        and copied.item.base.domain == "tablet"
        and used.action in _NEEDS_ATLAS
    ):
        return replace(found, notes=(ATLAS, *found.notes))
    return found


def still_rolls(copied: CopiedItem) -> Outcomes | None:
    """The mods that the item can still get, or `None` if it can't change."""
    item = copied.item
    fixed = item.corrupted or item.sanctified or item.mirrored
    if fixed or not item.identified or item.rarity is game_data.Rarity.UNIQUE:
        return None
    base = item.base
    prefixes, suffixes = shares(item, "prefix"), shares(item, "suffix")
    if not prefixes and not suffixes:
        return None
    return outcomes(
        [
            Group("Prefixes", families(base, prefixes)),
            Group("Suffixes", families(base, suffixes)),
        ],
        notes_on_estimates(base, prefixes | suffixes),
    )


def _add(
    rarity: game_data.Rarity,
    used: game_data.Currency,
    copied: CopiedItem,
    effect: OmenEffect,
) -> Outcomes:
    """Add a random mod, with which the item is of ``rarity``."""
    item = replace(copied.item, rarity=rarity)
    return _roll(used, item, [], effect, _count(effect))


def _make_rare(
    used: game_data.Currency, copied: CopiedItem, effect: OmenEffect
) -> Outcomes:
    """Replace all mods."""
    item = replace(copied.item, rarity=game_data.Rarity.RARE, mods=())
    before = happens_to_all("Removes", copied.mods)
    return _roll(used, item, [before], effect, _MODS_OF_ALCHEMY)


def _remove(
    used: game_data.Currency, copied: CopiedItem, effect: OmenEffect
) -> Outcomes:
    """Remove random mods."""
    mods = removable(copied, effect)
    if not mods:
        return Outcomes((), (NOTHING_TO_REMOVE,))
    return outcomes([happens_to("Removes", mods, min(_count(effect), len(mods)))])


def _replace(
    used: game_data.Currency, copied: CopiedItem, effect: OmenEffect
) -> Outcomes:
    """Remove a random mod, and add a random one to what is left.

    What was removed decides on which side there is room, and which mods are no
    longer kept away.
    """
    mods = removable(copied, effect)
    chances: Chances = {}
    for mod in mods:
        left = copied.item.without(mod.mod)
        for mod_id, chance in rolling.added(left, used.min_mod_level or 0).items():
            if chance is None:
                chances[mod_id] = None
            else:
                chances[mod_id] = (chances.get(mod_id) or 0) + chance / len(mods)
    base = copied.item.base
    return outcomes(
        [happens_to("Removes", mods), adds(base, chances)],
        notes_on_estimates(base, chances),
    )


_USES: Mapping[
    str, Callable[[game_data.Currency, CopiedItem, OmenEffect], Outcomes | None]
] = {
    "transmute_to_magic": partial(_add, game_data.Rarity.MAGIC),
    "add_mod_to_magic": partial(_add, game_data.Rarity.MAGIC),
    "upgrade_magic_to_rare": partial(_add, game_data.Rarity.RARE),
    "add_mod_to_rare": partial(_add, game_data.Rarity.RARE),
    "transmute_to_rare": _make_rare,
    "reroll": _replace,
    "remove_random_mod": _remove,
    "fracture_random_mod": own_mods.fracture,
    "reroll_mod_values": own_mods.reroll_values,
    "add_alternate_quality": own_mods.add_quality,
    "corrupt_item": own_mods.corrupt,
    "incursion_mutate_corruption_enchant_weapon": own_mods.sacrifice,
    "incursion_mutate_corruption_enchant_armour": own_mods.sacrifice,
    "incursion_mutate_corruption_enchant_jewellery": own_mods.sacrifice,
    "incursion_mutate_corruption_enchant_jewel": own_mods.sacrifice,
    "apply_incubator": own_mods.siphon,
    "use_liquid_emotion": use_emotion,
    "use_liquid_emotion_then_fracture": use_emotion,
    "convert_elemental_resists_to_fire": convert,
    "convert_elemental_resists_to_cold": convert,
    "convert_elemental_resists_to_lightning": convert,
    "convert_elemental_resists_to_chaos": convert,
}
"""What using a currency does, by `Currency.action`."""


def _count(effect: OmenEffect) -> int:
    """How many mods are added or removed."""
    return 2 if effect.twice else 1


def _roll(
    used: game_data.Currency,
    item: game_data.Item,
    before: Sequence[Group],
    effect: OmenEffect,
    count: int,
) -> Outcomes:
    """What happens ``before``, and ``count`` random mods that ``item`` gets then."""
    chances = rolling.added(item, used.min_mod_level or 0, effect, count)
    fitting = len(rolling.draws_of(item, effect, count))
    return outcomes(
        [*before, adds(item.base, chances, fitting)],
        notes_on_estimates(item.base, chances),
    )
