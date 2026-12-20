"""Which mods an item can get at random, and how likely each is.

The game's files don't say how likely a mod is, so these chances are estimates, see
`poetk.game_data.weights`.
"""

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence, Set
from itertools import chain

from poetk import game_data
from poetk_craft_assist.omens import OmenEffect

NO_OMENS = OmenEffect()

BOTH: Set[game_data.AffixKind] = frozenset({"prefix", "suffix"})
"""The kinds of mods that an item can get, if nothing rules one out."""

type Chances = dict[str, float | None]
"""How likely each mod is, by its id, or `None` if nobody knows."""

type _Family = tuple[game_data.AffixKind, str]
"""The kind and the type of a mod, which its tiers share. An item can't have two mods of
the same family."""


def added(
    item: game_data.Item,
    min_mod_level: int = 0,
    effect: OmenEffect = NO_OMENS,
    count: int = 1,
) -> Chances:
    """The mods that ``item`` can get next, if it has room for them.

    Args:
        item: The item, already of the rarity that the craft gives it.
        min_mod_level: The lowest level of the mods, see `Currency.min_mod_level`.
        effect: What omens change about it.
        count: How many mods it gets, one after the other. The chances are those
            that a mod is among them, so they add up to this number.
    """
    draws = draws_of(item, effect, count)
    kinds = item.free_affixes() & set(chain.from_iterable(draws))
    present = [mod.mod for mod in item.mods]
    mods = game_data.rollable_mods(
        item.base, item.level, present, min_mod_level=min_mod_level
    )
    if effect.same_type:
        tags = {tag for mod in present for tag in mod.tags}
        mods = [mod for mod in mods if not tags.isdisjoint(mod.tags)]
    mods = [mod for mod in mods if mod.kind in kinds]
    weights = weights_of(item.base)
    families: dict[_Family, int] = defaultdict(int)
    for mod in mods:
        families[_family(mod)] += weights.get(mod.id, 0)
    drawn = _drawn(families, _compatible(item, mods), item, draws)
    return {
        mod.id: drawn[_family(mod)] * weights[mod.id] / families[_family(mod)]
        if mod.id in weights
        else None
        for mod in mods
    }


def shares(item: game_data.Item, kind: game_data.AffixKind) -> Chances:
    """The mods of ``kind`` that ``item`` can still get, whether it has room or not.

    The chances are those among the mods of this kind.
    """
    mods = [
        mod.id
        for mod in game_data.rollable_mods(
            item.base, item.level, [mod.mod for mod in item.mods]
        )
        if mod.kind == kind
    ]
    weights = weights_of(item.base)
    total = sum(weights.get(mod, 0) for mod in mods)
    return {mod: weights[mod] / total if mod in weights else None for mod in mods}


def draws_of(
    item: game_data.Item, effect: OmenEffect, count: int
) -> Sequence[Set[game_data.AffixKind]]:
    """The kinds that each new mod can be of, for as many of ``count`` as fit."""
    if effect.maximum is not None:
        (other,) = BOTH - {effect.maximum}
        most = [{effect.maximum}] * item.room_for(effect.maximum)
        return [*most, *[{other}] * item.room_for(other)][:count]
    kinds = BOTH if effect.adds is None else {effect.adds}
    return [kinds] * min(count, sum(item.room_for(kind) for kind in kinds))


def _drawn(
    weights: Mapping[_Family, int],
    compatible: Mapping[_Family, Set[_Family]],
    item: game_data.Item,
    draws: Sequence[Set[game_data.AffixKind]],
) -> Mapping[_Family, float]:
    """How likely each family is among the mods that are drawn.

    Every mod changes which ones can come after it. So this goes through all the
    combinations that the item can have after each draw.
    """
    chances: dict[_Family, float] = defaultdict(float)
    combinations: dict[Set[_Family], float] = {frozenset(): 1}
    for kinds in draws:
        longer: dict[Set[_Family], float] = defaultdict(float)
        for before, likelihood in combinations.items():
            taken = Counter(kind for kind, _ in before)
            free = {kind for kind in kinds if taken[kind] < item.room_for(kind)}
            fitting = {
                family: weight
                for family, weight in weights.items()
                if weight
                and family[0] in free
                and all(family in compatible[other] for other in before)
            }
            total = sum(fitting.values())
            for family, weight in fitting.items():
                chance = likelihood * weight / total
                chances[family] += chance
                longer[before | {family}] += chance
        combinations = longer
    return chances


def _compatible(
    item: game_data.Item, mods: Sequence[game_data.Mod]
) -> Mapping[_Family, frozenset[_Family]]:
    """Which families can still come after one of each family."""
    present = [mod.mod for mod in item.mods]
    return {
        _family(mod): frozenset(
            _family(other)
            for other in game_data.rollable_mods(item.base, item.level, [*present, mod])
        )
        for mod in {_family(mod): mod for mod in mods}.values()
    }


def _family(mod: game_data.Mod) -> _Family:
    assert mod.kind != "corrupted"  # These never roll.
    return mod.kind, mod.type


def weights_of(base: game_data.BaseItem) -> Mapping[str, int]:
    """The known weights of mods on ``base``, also those of similar items."""
    weights = game_data.weights(base)
    return {} if weights is None else {**weights.borrowed, **weights.measured}
