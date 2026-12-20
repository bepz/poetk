"""What a currency or an essence can do to an item, and how likely it is."""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import cache

from poetk import game_data
from poetk_craft_assist import rolling
from poetk_craft_assist.item_text import HIGHEST_LEVEL, CopiedItem, CopiedMod
from poetk_craft_assist.omens import OmenEffect, combined
from poetk_craft_assist.rolling import Chances

UNMEASURED = "Nobody knows how likely each of these is."
CREDITS = (
    "The chances are estimates from poe2db, measured by Krakenbul and the Prohibited "
    "Library Discord."
)
BORROWED = (
    "Those that were only measured on similar items are from there, and less certain."
)
INCOMPLETE = (
    "Nobody knows how likely the mods with a “?” are, so the others are a bit too high."
)
MAKES_ROOM = (
    "This assumes that the game only removes a mod if the new one fits afterwards."
)
NOTHING_FITS = "No mod that it could add fits on the item."
NOTHING_TO_REMOVE = "The item has no mod that it could remove."

_ADDS_ONE: Mapping[str, game_data.Rarity] = {
    "transmute_to_magic": game_data.Rarity.MAGIC,
    "add_mod_to_magic": game_data.Rarity.MAGIC,
    "upgrade_magic_to_rare": game_data.Rarity.RARE,
    "add_mod_to_rare": game_data.Rarity.RARE,
}
"""The rarity of the item after a currency added a mod, by `Currency.action`."""

_MAKES_RARE = "transmute_to_rare"
_MODS_OF_ALCHEMY = 4
_REPLACES_ONE = "reroll"
_REMOVES_ONE = "remove_random_mod"

_NUMBERS = ("none", "one", "two", "three", "four")


@dataclass(frozen=True)
class OwnMod:
    """A mod that the item has, and that something can happen to."""

    mod: CopiedMod
    chance: float | None


@dataclass(frozen=True)
class Tier:
    """A tier of a mod that an item can get."""

    mod: game_data.Mod
    number: int | None
    """As the game counts them, 1 for the best. `None` for mods without tiers."""
    chance: float | None


@dataclass(frozen=True)
class Family:
    """A mod that an item can get, in one of several tiers."""

    tiers: tuple[Tier, ...]
    """Those that it can get, the best first."""

    @property
    def kind(self) -> str:
        """Whether it is a prefix or a suffix."""
        return self.tiers[0].mod.kind

    @property
    def chance(self) -> float | None:
        """How likely any of its tiers is, or `None` if nobody knows."""
        known = [tier.chance for tier in self.tiers if tier.chance is not None]
        return sum(known) if known else None


@dataclass(frozen=True)
class Group:
    """Mods that the same can happen to, like *Adds one of*.

    Where several are removed or added, the chances are those that a mod is among them.
    """

    title: str
    results: Sequence[OwnMod | Family]
    """The likeliest first."""

    @property
    def measured(self) -> bool:
        """Whether the chance of any of them is known."""
        return any(result.chance is not None for result in self.results)


@dataclass(frozen=True)
class Outcomes:
    """What can happen to an item."""

    groups: tuple[Group, ...]
    """What is removed, added or changed, in this order. None is empty."""
    notes: tuple[str, ...] = ()
    """What to know about it, like how far to trust the chances."""


def outcomes_of(
    used: game_data.Currency | game_data.Essence,
    copied: CopiedItem,
    omens: Collection[str] = (),
) -> Outcomes | None:
    """What ``used`` can do to an item, or `None` if poetk can't tell.

    Args:
        used: What is used. It has to work on the item.
        copied: The item.
        omens: The ids of the active omens, which have to be in `omens.EFFECTS`.
    """
    effect = combined(omens)
    if isinstance(used, game_data.Essence):
        added = _essence_mods(used, copied.item)
        if used.needs_rare:
            return _swap(copied, added, effect)
        return _add(copied.item, added)
    min_level = used.min_mod_level or 0
    if used.action in _ADDS_ONE:
        item = replace(copied.item, rarity=_ADDS_ONE[used.action])
        return _roll(item, [], min_level, effect, _count(effect))
    if used.action == _MAKES_RARE:
        item = replace(copied.item, rarity=game_data.Rarity.RARE, mods=())
        before = Group("Removes", [OwnMod(mod, 1) for mod in copied.mods])
        return _roll(item, [before], min_level, effect, _MODS_OF_ALCHEMY)
    if used.action == _REPLACES_ONE:
        return _replace(copied, min_level, effect)
    if used.action == _REMOVES_ONE:
        return _remove(copied, effect)
    return None


def _outcomes(groups: Iterable[Group], notes: Iterable[str] = ()) -> Outcomes:
    return Outcomes(tuple(group for group in groups if group.results), tuple(notes))


def _count(effect: OmenEffect) -> int:
    """How many mods are added or removed."""
    return 2 if effect.twice else 1


def _roll(
    item: game_data.Item,
    before: Sequence[Group],
    min_mod_level: int,
    effect: OmenEffect,
    count: int,
) -> Outcomes:
    """What happens ``before``, and ``count`` random mods that ``item`` gets then."""
    chances = rolling.added(item, min_mod_level, effect, count)
    fitting = len(rolling.draws_of(item, effect, count))
    return _rolled(item.base, before, chances, fitting)


def _rolled(
    base: game_data.BaseItem,
    before: Sequence[Group],
    chances: Chances,
    count: int = 1,
) -> Outcomes:
    """What happens ``before``, and the ``count`` random mods of ``chances``."""
    added = Group(f"Adds {_NUMBERS[count]} of", _families(base, chances))
    return _outcomes([*before, added], _notes_on_estimates(base, chances))


def _notes_on_estimates(base: game_data.BaseItem, chances: Chances) -> Sequence[str]:
    """How far to trust ``chances``, which come from the weights of mods."""
    if not chances:
        return [NOTHING_FITS]
    if all(chance is None for chance in chances.values()):
        return [UNMEASURED]
    notes = [CREDITS]
    weights = game_data.weights(base)
    if weights is not None and not weights.borrowed.keys().isdisjoint(chances):
        notes.append(BORROWED)
    if None in chances.values():
        notes.append(INCOMPLETE)
    return notes


def _removable(copied: CopiedItem, effect: OmenEffect) -> Sequence[CopiedMod]:
    """The mods of which one is removed."""
    mods = [
        mod
        for mod in copied.mods
        if not mod.mod.fractured
        and effect.removes in (None, mod.mod.mod.kind)
        and (mod.mod.desecrated or not effect.removes_desecrated)
    ]
    if not effect.removes_lowest:
        return mods
    lowest = min((mod.mod.mod.level for mod in mods), default=0)
    return [mod for mod in mods if mod.mod.mod.level == lowest]


def _removed(mods: Sequence[CopiedMod], count: int = 1) -> Group:
    """Of ``mods``, ``count`` are removed, each as likely as the others."""
    title = f"Removes {_NUMBERS[count]} of"
    return Group(title, [OwnMod(mod, count / len(mods)) for mod in mods])


def _remove(copied: CopiedItem, effect: OmenEffect) -> Outcomes:
    """Remove random mods."""
    removable = _removable(copied, effect)
    if not removable:
        return Outcomes((), (NOTHING_TO_REMOVE,))
    count = min(_count(effect), len(removable))
    return _outcomes([_removed(removable, count)])


def _replace(copied: CopiedItem, min_mod_level: int, effect: OmenEffect) -> Outcomes:
    """Remove a random mod, and add a random one to what is left.

    What was removed decides on which side there is room, and which mods are no
    longer kept away.
    """
    removable = _removable(copied, effect)
    chances: Chances = {}
    for mod in removable:
        left = copied.item.without(mod.mod)
        for mod_id, chance in rolling.added(left, min_mod_level).items():
            if chance is None:
                chances[mod_id] = None
            else:
                before = chances.get(mod_id) or 0
                chances[mod_id] = before + chance / len(removable)
    return _rolled(copied.item.base, [_removed(removable)], chances)


def _essence_mods(
    used: game_data.Essence, item: game_data.Item
) -> Sequence[game_data.Mod]:
    """The mods that ``used`` can add to ``item``, of which it gets one.

    Some are for armour of every kind. Those for the item's base count then.
    """
    ids = [
        mod_id
        for target in used.targets
        if item.base.item_class in target.classes
        for mod_id in target.mods
    ]
    on_base = [mod_id for mod_id in ids if mod_id in _tier_numbers(item.base.id)]
    return [game_data.mods()[mod_id] for mod_id in on_base or ids]


def _add(item: game_data.Item, mods: Sequence[game_data.Mod]) -> Outcomes:
    """Add one of ``mods``."""
    taken = {group for mod in item.mods for group in mod.mod.groups}
    fitting = [mod.id for mod in mods if taken.isdisjoint(mod.groups)]
    return _certain(item.base, [], _one_of(fitting))


def _swap(
    copied: CopiedItem, mods: Sequence[game_data.Mod], effect: OmenEffect
) -> Outcomes:
    """Remove a random mod, and add one of ``mods`` to what is left."""
    removable = _removable(copied, effect)
    fitting = {mod: _fitting(copied.item.without(mod.mod), mods) for mod in removable}
    makes_room = [mod for mod in removable if fitting[mod]]
    if not makes_room:
        return Outcomes((), (NOTHING_FITS,))
    chances: Chances = {}
    for mod in makes_room:
        for mod_id, chance in _one_of(fitting[mod]).items():
            if chance is None:
                chances[mod_id] = None
            else:
                chances[mod_id] = (chances.get(mod_id) or 0) + chance / len(makes_room)
    result = _certain(copied.item.base, [_removed(makes_room)], chances)
    if len(makes_room) == len(removable):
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


def _certain(
    base: game_data.BaseItem, before: Sequence[Group], chances: Chances
) -> Outcomes:
    """What happens ``before``, and the mods of which the item gets one then."""
    title = "Adds" if len(chances) == 1 else "Adds one of"
    notes = [UNMEASURED] if None in chances.values() else []
    return _outcomes([*before, Group(title, _families(base, chances))], notes)


def _families(base: game_data.BaseItem, chances: Chances) -> Sequence[Family]:
    """The mods in ``chances`` with their tiers together, the likeliest first."""
    numbers = _tier_numbers(base.id)
    tiers: dict[tuple[str, str], list[Tier]] = {}
    for mod_id, chance in chances.items():
        mod = game_data.mods()[mod_id]
        tier = Tier(mod, numbers.get(mod_id), chance)
        tiers.setdefault((mod.kind, mod.type), []).append(tier)
    families = [
        Family(tuple(sorted(family, key=lambda tier: tier.number or 0)))
        for family in tiers.values()
    ]
    return sorted(families, key=lambda family: family.chance or 0, reverse=True)


@cache
def _tier_numbers(base_id: str) -> Mapping[str, int]:
    """The number of each mod's tier on a base, as the game shows it.

    It has all the base's own mods, but not those that only some currency adds.
    """
    base = game_data.base_items()[base_id]
    by_level = sorted(
        game_data.rollable_mods(base, HIGHEST_LEVEL),
        key=lambda mod: mod.level,
        reverse=True,
    )
    counts: dict[tuple[str, str], int] = {}
    numbers: dict[str, int] = {}
    for mod in by_level:
        family = mod.kind, mod.type
        counts[family] = numbers[mod.id] = counts.get(family, 0) + 1
    return numbers
