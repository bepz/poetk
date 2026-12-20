"""What the marks of the Reforging Bench do.

The player chooses the mod that a mark goes on, and gets a fractured one for it.
"""

from collections.abc import Sequence
from typing import TypeGuard

from poetk import game_data
from poetk_craft_assist.item_text import CopiedItem, CopiedMod
from poetk_craft_assist.omens import OmenEffect
from poetk_craft_assist.results import (
    NOTHING_FITS,
    UNMEASURED,
    Outcomes,
    adds,
    happens_to_all,
    notes_on_estimates,
    outcomes,
    removable,
    tier_numbers,
)
from poetk_craft_assist.rolling import added

FRACTURED = "The new mod is fractured, so no other currency can change it."
SAME_KIND = (
    "This assumes that a prefix is replaced by a prefix, and a suffix by a suffix."
)
NO_BETTER_TIER = "None of the item's mods has a better tier."
LEVEL_TOO_LOW = (
    "The better tier needs a higher item level. Nobody knows whether the mark works "
    "then."
)


def is_mark(
    used: game_data.Currency | game_data.Essence,
) -> TypeGuard[game_data.Currency]:
    """Whether the player chooses a mod for ``used``."""
    return isinstance(used, game_data.Currency) and used.action.startswith(
        "conquerors_reforge_"
    )


def targets_of(used: game_data.Currency, copied: CopiedItem) -> Sequence[CopiedMod]:
    """The mods of the item that the mark ``used`` can go on."""
    mods = removable(copied, OmenEffect())
    if _upgrades(used):
        return [mod for mod in mods if _better_tier(mod, copied.item.base) is not None]
    if used.mod_tag is not None:
        return [mod for mod in mods if mod.mod.mod.kind == "suffix"]
    return mods


def reforge(
    used: game_data.Currency, copied: CopiedItem, target: CopiedMod | None
) -> Outcomes:
    """Put the mark ``used`` on ``target``, one of `targets_of`, if there is one."""
    if _upgrades(used):
        return _upgrade(copied.item, target)
    if target is None:
        return Outcomes((), (NOTHING_FITS,))
    left = copied.item.without(target.mod)
    replaced = happens_to_all("Replaces", [target])
    if used.mod_tag is not None:
        new = dict.fromkeys(_bloodforged(left, used.mod_tag))
        return outcomes([replaced, adds(left.base, new)], [UNMEASURED, FRACTURED])
    kind = target.mod.mod.kind
    assert kind != "corrupted"  # These can't be replaced.
    new = added(left, used.min_mod_level or 0, OmenEffect(adds=kind))
    notes = [*notes_on_estimates(left.base, new), SAME_KIND, FRACTURED]
    return outcomes([replaced, adds(left.base, new)], notes)


def _upgrade(item: game_data.Item, target: CopiedMod | None) -> Outcomes:
    """Raise the tier of a mod by one."""
    better = None if target is None else _better_tier(target, item.base)
    if target is None or better is None:
        return Outcomes((), (NO_BETTER_TIER,))
    replaced = happens_to_all("Replaces", [target])
    new = adds(item.base, {better.id: 1})
    notes = [LEVEL_TOO_LOW] if better.level > item.level else []
    return outcomes([replaced, new], [*notes, FRACTURED])


def _upgrades(used: game_data.Currency) -> bool:
    return used.action.endswith("_mod_tier")


def _better_tier(copied: CopiedMod, base: game_data.BaseItem) -> game_data.Mod | None:
    """The tier above that of a mod."""
    numbers = tier_numbers(base.id)
    own = copied.mod.mod
    tiers = {
        numbers[mod.id]: mod
        for mod in game_data.mods().values()
        if mod.id in numbers and (mod.kind, mod.type) == (own.kind, own.type)
    }
    return tiers.get(numbers.get(own.id, 0) - 1)


def _bloodforged(item: game_data.Item, tag: str) -> Sequence[str]:
    """The mods with ``tag`` that a bloodmark can become on ``item``."""
    mods = game_data.rollable_mods(
        item.base, item.level, [mod.mod for mod in item.mods], domain="conquerors"
    )
    return [mod.id for mod in mods if tag in mod.tags]
