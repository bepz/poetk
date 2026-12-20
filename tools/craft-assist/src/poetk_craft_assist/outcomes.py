"""What a currency can do to an item, and how likely each result is.

The game's files don't say how likely a mod is, so the chances of new mods are
estimates, see `poetk.game_data.weights`.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from itertools import chain

from poetk import game_data
from poetk_craft_assist.item_text import HIGHEST_LEVEL, CopiedItem, CopiedMod

type _Chances = dict[str, float | None]
"""How likely each mod is, by its id, or `None` if nobody knows."""

_ADDS_ONE: Mapping[str, game_data.Rarity] = {
    "transmute_to_magic": game_data.Rarity.MAGIC,
    "add_mod_to_magic": game_data.Rarity.MAGIC,
    "upgrade_magic_to_rare": game_data.Rarity.RARE,
    "add_mod_to_rare": game_data.Rarity.RARE,
}
"""The rarity of the item after a currency added a mod, by `Currency.action`."""

_REPLACES_ONE = "reroll"
_REMOVES_ONE = "remove_random_mod"


@dataclass(frozen=True)
class Tier:
    """A tier of a mod that an item can get."""

    mod: game_data.Mod
    number: int
    """As the game counts them, 1 for the best."""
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
class Removal:
    """A mod that an item can lose."""

    mod: CopiedMod
    chance: float


@dataclass(frozen=True)
class Outcomes:
    """What can happen to an item. It loses one mod, gets one, or both."""

    removed: Sequence[Removal]
    added: Sequence[Family]
    """The likeliest first."""
    borrowed: bool
    """Whether the chances are those of similar items."""

    @property
    def incomplete(self) -> bool:
        """Whether some chances aren't known, which makes the others too high."""
        tiers = chain.from_iterable(family.tiers for family in self.added)
        return any(tier.chance is None for tier in tiers)


def outcomes_of(
    used: game_data.Currency | game_data.Essence, copied: CopiedItem
) -> Outcomes | None:
    """What ``used`` can do to an item it works on, or `None` if poetk can't tell."""
    if isinstance(used, game_data.Essence):
        return None
    item = copied.item
    min_level = used.min_mod_level or 0
    if used.action in _ADDS_ONE:
        added = _added(item, _ADDS_ONE[used.action], min_level)
        return _outcomes(item, [], added)
    if used.action == _REPLACES_ONE:
        removed = _removed(copied)
        return _outcomes(item, removed, _replaced(item, removed, min_level))
    if used.action == _REMOVES_ONE:
        return _outcomes(item, _removed(copied), {})
    return None


def _outcomes(
    item: game_data.Item, removed: Sequence[Removal], added: _Chances
) -> Outcomes:
    weights = game_data.weights(item.base)
    return Outcomes(
        removed=removed,
        added=_families(item.base, added),
        borrowed=weights is not None and not weights.borrowed.keys().isdisjoint(added),
    )


def _removed(copied: CopiedItem) -> Sequence[Removal]:
    """The mods that can be removed, each as likely as the others."""
    removable = [mod for mod in copied.mods if not mod.mod.fractured]
    return [Removal(mod, 1 / len(removable)) for mod in removable]


def _added(
    item: game_data.Item, rarity: game_data.Rarity, min_mod_level: int
) -> _Chances:
    """The mods that ``item`` can get once it is of ``rarity``."""
    free = item.free_affixes(rarity)
    present = [mod.mod for mod in item.mods]
    mods = [
        mod.id
        for mod in game_data.rollable_mods(
            item.base, item.level, present, min_mod_level=min_mod_level
        )
        if mod.kind in free
    ]
    weights = _weights(item.base)
    total = sum(weights.get(mod, 0) for mod in mods)
    return {mod: weights[mod] / total if mod in weights else None for mod in mods}


def _replaced(
    item: game_data.Item, removed: Sequence[Removal], min_mod_level: int
) -> _Chances:
    """The mods that ``item`` can get after it lost one of ``removed``.

    What it lost decides on which side there is room, and which mods are no
    longer kept away.
    """
    chances: _Chances = {}
    for removal in removed:
        left = item.without(removal.mod.mod)
        for mod, chance in _added(left, item.rarity, min_mod_level).items():
            if chance is None:
                chances[mod] = None
            else:
                chances[mod] = (chances.get(mod) or 0) + removal.chance * chance
    return chances


def _weights(base: game_data.BaseItem) -> Mapping[str, int]:
    weights = game_data.weights(base)
    return {} if weights is None else {**weights.borrowed, **weights.measured}


def _families(base: game_data.BaseItem, chances: _Chances) -> Sequence[Family]:
    """The mods in ``chances`` with their tiers together, the likeliest first."""
    numbers = _tier_numbers(base.id)
    tiers: dict[tuple[str, str], list[Tier]] = {}
    for mod_id, chance in chances.items():
        mod = game_data.mods()[mod_id]
        tier = Tier(mod, numbers[mod_id], chance)
        tiers.setdefault((mod.kind, mod.type), []).append(tier)
    families = [
        Family(tuple(sorted(family, key=lambda tier: tier.number)))
        for family in tiers.values()
    ]
    return sorted(families, key=lambda family: family.chance or 0, reverse=True)


@cache
def _tier_numbers(base_id: str) -> Mapping[str, int]:
    """The number of each mod's tier on a base, as the game shows it."""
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
