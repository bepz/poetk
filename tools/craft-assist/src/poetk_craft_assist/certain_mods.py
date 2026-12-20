"""What essences, alloys, liquid emotions and fluxes do, which add a certain mod."""

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace

from poetk import game_data
from poetk_craft_assist.item_text import CopiedItem, CopiedMod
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
        return _swap(copied, dict.fromkeys(removable(copied, effect), mods))
    return _add(copied.item, mods)


def use_emotion(
    used: game_data.Currency, copied: CopiedItem, effect: OmenEffect
) -> Outcomes:
    """Replace a random mod of a jewel by a certain one of the same kind."""
    ids = (used.adds or {})[copied.item.base.id]
    mods = [game_data.mods()[mod_id] for mod_id in ids]
    same_kind = {
        mod: [new for new in mods if new.kind == mod.mod.mod.kind]
        for mod in removable(copied, effect)
    }
    return _swap(copied, {mod: new for mod, new in same_kind.items() if new})


def convert(
    used: game_data.Currency, copied: CopiedItem, effect: OmenEffect
) -> Outcomes:
    """Turn a random resistance into another."""
    converts = used.converts or {}
    mods = [mod for mod in removable(copied, effect) if mod.mod.mod.id in converts]
    chances: dict[str, float] = defaultdict(float)
    for mod in mods:
        chances[converts[mod.mod.mod.id]] += 1 / len(mods)
    into = Group("Into", families(copied.item.base, {**chances}))
    return outcomes([happens_to("Changes", mods), into])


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
    copied: CopiedItem, swaps: Mapping[CopiedMod, Sequence[game_data.Mod]]
) -> Outcomes:
    """Remove a random mod, and add one of those that ``swaps`` has for it."""
    fitting = {
        mod: _fitting(copied.item.without(mod.mod), new) for mod, new in swaps.items()
    }
    makes_room = [mod for mod in swaps if fitting[mod]]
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
    if len(makes_room) == len(swaps):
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
