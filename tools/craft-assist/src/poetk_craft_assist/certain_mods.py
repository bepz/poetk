"""What essences and alloys do, which add a certain mod."""

from collections.abc import Collection, Sequence
from dataclasses import replace

from poetk import game_data
from poetk_craft_assist.item_text import CopiedItem
from poetk_craft_assist.omens import OmenEffect
from poetk_craft_assist.results import (
    NOTHING_FITS,
    UNMEASURED,
    Group,
    Outcomes,
    families,
    happens_to,
    outcomes,
    removable,
    tier_numbers,
)
from poetk_craft_assist.rolling import Chances

MAKES_ROOM = (
    "This assumes that the game only removes a mod if the new one fits afterwards."
)


def use_essence(
    used: game_data.Essence, copied: CopiedItem, effect: OmenEffect
) -> Outcomes:
    """What ``used`` can do to an item."""
    mods = _mods_of(used, copied.item)
    if used.needs_rare:
        return _swap(copied, mods, effect)
    return _add(copied.item, mods)


def _mods_of(used: game_data.Essence, item: game_data.Item) -> Sequence[game_data.Mod]:
    """The mods that ``used`` can add to ``item``, of which it gets one.

    Some are for armour of every kind. Those for the item's base count then.
    """
    ids = [
        mod_id
        for target in used.targets
        if item.base.item_class in target.classes
        for mod_id in target.mods
    ]
    on_base = [mod_id for mod_id in ids if mod_id in tier_numbers(item.base.id)]
    return [game_data.mods()[mod_id] for mod_id in on_base or ids]


def _add(item: game_data.Item, mods: Sequence[game_data.Mod]) -> Outcomes:
    """Add one of ``mods``."""
    taken = {group for mod in item.mods for group in mod.mod.groups}
    fitting = [mod.id for mod in mods if taken.isdisjoint(mod.groups)]
    return _adds(item.base, [], _one_of(fitting))


def _swap(
    copied: CopiedItem, mods: Sequence[game_data.Mod], effect: OmenEffect
) -> Outcomes:
    """Remove a random mod, and add one of ``mods`` to what is left."""
    before = removable(copied, effect)
    fitting = {mod: _fitting(copied.item.without(mod.mod), mods) for mod in before}
    makes_room = [mod for mod in before if fitting[mod]]
    if not makes_room:
        return Outcomes((), (NOTHING_FITS,))
    chances: Chances = {}
    for mod in makes_room:
        for mod_id, chance in _one_of(fitting[mod]).items():
            if chance is None:
                chances[mod_id] = None
            else:
                chances[mod_id] = (chances.get(mod_id) or 0) + chance / len(makes_room)
    result = _adds(copied.item.base, [happens_to("Removes", makes_room)], chances)
    if len(makes_room) == len(before):
        return result
    return replace(result, notes=(*result.notes, MAKES_ROOM))


def _fitting(item: game_data.Item, mods: Sequence[game_data.Mod]) -> Sequence[str]:
    """Those of ``mods`` that the item has room for, and that nothing keeps away."""
    free = item.free_affixes()
    taken = {group for mod in item.mods for group in mod.mod.groups}
    return [mod.id for mod in mods if mod.kind in free and taken.isdisjoint(mod.groups)]


def _one_of(mods: Collection[str]) -> Chances:
    """One of ``mods`` is added, but only a single one is certain."""
    return dict.fromkeys(mods, 1.0 if len(mods) == 1 else None)


def _adds(
    base: game_data.BaseItem, before: Sequence[Group], chances: Chances
) -> Outcomes:
    """What happens ``before``, and the mods of which the item gets one then."""
    title = "Adds" if len(chances) == 1 else "Adds one of"
    notes = [UNMEASURED] if None in chances.values() else []
    return outcomes([*before, Group(title, families(base, chances))], notes)
