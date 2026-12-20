"""Which mods an item can get at random, and how likely each is.

The game's files don't say how likely a mod is, so these chances are estimates, see
`poetk.game_data.weights`.
"""

from collections.abc import Mapping, Sequence

from poetk import game_data
from poetk_craft_assist.omens import OmenEffect

NO_OMENS = OmenEffect()

type Chances = dict[str, float | None]
"""How likely each mod is, by its id, or `None` if nobody knows."""


def added(
    item: game_data.Item, min_mod_level: int = 0, effect: OmenEffect = NO_OMENS
) -> Chances:
    """The mods that ``item`` can get next, if it has room for them.

    Args:
        item: The item, already of the rarity that the craft gives it.
        min_mod_level: The lowest level of the mods, see `Currency.min_mod_level`.
        effect: What omens change about it.
    """
    free = item.free_affixes()
    if effect.adds is not None:
        free &= {effect.adds}
    present = [mod.mod for mod in item.mods]
    mods = game_data.rollable_mods(
        item.base, item.level, present, min_mod_level=min_mod_level
    )
    if effect.same_type:
        tags = {tag for mod in present for tag in mod.tags}
        mods = [mod for mod in mods if not tags.isdisjoint(mod.tags)]
    return _shares(item.base, [mod.id for mod in mods if mod.kind in free])


def _shares(base: game_data.BaseItem, mods: Sequence[str]) -> Chances:
    """How likely each of ``mods`` is if the game picks one of them."""
    weights = weights_of(base)
    total = sum(weights.get(mod, 0) for mod in mods)
    return {mod: weights[mod] / total if mod in weights else None for mod in mods}


def weights_of(base: game_data.BaseItem) -> Mapping[str, int]:
    """The known weights of mods on ``base``, also those of similar items."""
    weights = game_data.weights(base)
    return {} if weights is None else {**weights.borrowed, **weights.measured}
