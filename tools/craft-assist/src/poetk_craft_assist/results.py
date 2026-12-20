"""What can happen to an item, and what all crafts need to tell it."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import cache

from poetk import game_data
from poetk_craft_assist.item_text import HIGHEST_LEVEL, CopiedItem, CopiedMod
from poetk_craft_assist.omens import OmenEffect
from poetk_craft_assist.rolling import Chances

UNMEASURED = "Nobody knows how likely each of these is."
NOTHING_FITS = "No mod that it could add fits on the item."
NOTHING_TO_REMOVE = "The item has no mod that it could remove."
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
ABOUT_ESTIMATES = frozenset({CREDITS, BORROWED, INCOMPLETE})
"""The notes on where chances come from, and how far to trust them."""

LOWEST_CHANCE = 0.001
"""Lower chances all look the same."""

_LOSING = frozenset({"Removes", "Replaces", "Changes"})
"""What can happen to a mod that the item doesn't have afterwards."""

_NUMBERS = ("none", "one", "two", "three", "four")


@dataclass(frozen=True)
class OwnMod:
    """A mod that the item has, and that something can happen to."""

    mod: CopiedMod
    chance: float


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
    loses: bool = False
    """Whether the item doesn't have these mods afterwards."""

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

    @property
    def losses(self) -> Mapping[CopiedMod, float]:
        """The mods that the item can lose, with how likely each is."""
        return {
            result.mod: result.chance
            for group in self.groups
            if group.loses
            for result in group.results
            if isinstance(result, OwnMod)
        }


def outcomes(groups: Iterable[Group], notes: Iterable[str] = ()) -> Outcomes:
    """The outcomes with those of ``groups`` that have any results."""
    return Outcomes(tuple(group for group in groups if group.results), tuple(notes))


def happens_to(verb: str, mods: Sequence[CopiedMod], count: int = 1) -> Group:
    """Something happens to ``count`` of ``mods``, each as likely as the others."""
    title = f"{verb} {_NUMBERS[count]} of"
    chances = [OwnMod(mod, count / len(mods)) for mod in mods]
    return Group(title, chances, loses=verb in _LOSING)


def happens_to_all(verb: str, mods: Sequence[CopiedMod]) -> Group:
    """Something happens to every one of ``mods``."""
    return Group(verb, [OwnMod(mod, 1) for mod in mods], loses=verb in _LOSING)


def adds(base: game_data.BaseItem, chances: Chances, count: int = 1) -> Group:
    """An item of the type ``base`` gets ``count`` of the mods in ``chances``."""
    return Group(f"Adds {_NUMBERS[count]} of", families(base, chances))


def removable(copied: CopiedItem, effect: OmenEffect) -> Sequence[CopiedMod]:
    """The mods that can be removed, if omens have the ``effect``."""
    mods = [
        mod
        for mod in copied.mods
        if mod.mod.mod.kind != "corrupted"
        and not mod.mod.fractured
        and effect.removes in (None, mod.mod.mod.kind)
        and (mod.mod.desecrated or not effect.removes_desecrated)
    ]
    if not effect.removes_lowest:
        return mods
    lowest = min((mod.mod.mod.level for mod in mods), default=0)
    return [mod for mod in mods if mod.mod.mod.level == lowest]


def notes_on_estimates(base: game_data.BaseItem, chances: Chances) -> Sequence[str]:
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


def families(base: game_data.BaseItem, chances: Chances) -> Sequence[Family]:
    """The mods in ``chances`` with their tiers together, the likeliest first."""
    numbers = tier_numbers(base.id)
    tiers: dict[tuple[str, str], list[Tier]] = {}
    for mod_id, chance in chances.items():
        mod = game_data.mods()[mod_id]
        tier = Tier(mod, numbers.get(mod_id), chance)
        tiers.setdefault((mod.kind, mod.type), []).append(tier)
    found = [
        Family(tuple(sorted(family, key=lambda tier: tier.number or 0)))
        for family in tiers.values()
    ]
    return sorted(found, key=lambda family: family.chance or 0, reverse=True)


@cache
def tier_numbers(base_id: str) -> Mapping[str, int]:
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


def format_chance(chance: float) -> str:
    """``chance``, from 0 to 1, in percent."""
    if chance < LOWEST_CHANCE:
        return f"<{LOWEST_CHANCE:.1%}"
    return f"{chance:.1%}"
