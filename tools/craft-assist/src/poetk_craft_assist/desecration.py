"""What abyssal bones do.

A bone adds a mod that isn't revealed yet. The player then chooses one of three at the
Well of Souls, so this can only tell which mods these can be.
"""

from collections.abc import Sequence, Set
from dataclasses import replace

from poetk import game_data
from poetk_craft_assist.item_text import CopiedItem
from poetk_craft_assist.omens import OmenEffect
from poetk_craft_assist.results import (
    NOTHING_FITS,
    Group,
    Outcomes,
    families,
    happens_to,
    happens_to_all,
    outcomes,
    removable,
)
from poetk_craft_assist.rolling import BOTH

CHOICE = (
    "You choose one of three mods at the Well of Souls. Nobody knows how likely each "
    "is to be among them."
)


def is_bone(used: game_data.Currency) -> bool:
    """Whether ``used`` is an abyssal bone."""
    return used.action.startswith("abyssal_bench_ticket_")


def desecrate(
    used: game_data.Currency, copied: CopiedItem, effect: OmenEffect
) -> Outcomes:
    """Add a mod to choose, for which a full item loses one."""
    kinds = BOTH if effect.adds is None else {effect.adds}
    before, left = _make_room(copied, effect, kinds)
    special = _offered(used, left, kinds, "desecrated")
    ordinary = _offered(used, left, kinds)
    if not special and not ordinary:
        return Outcomes((), (NOTHING_FITS,))
    of_lord = [mod for mod in special if effect.lord in mod.tags]
    others = [mod for mod in special if effect.lord not in mod.tags]
    groups = [
        ("Always offers one of", of_lord),
        ("Can offer, only from bones", others),
        ("Can offer, like other currency", ordinary),
    ]
    base = copied.item.base
    return outcomes(
        [
            *before,
            *(
                Group(title, families(base, dict.fromkeys(mod.id for mod in mods)))
                for title, mods in groups
            ),
        ],
        [CHOICE],
    )


def _make_room(
    copied: CopiedItem, effect: OmenEffect, kinds: Set[game_data.AffixKind]
) -> tuple[Sequence[Group], Sequence[game_data.Item]]:
    """What is removed first, and everything that the item can be then."""
    item = copied.item
    mods = removable(copied, effect)
    if effect.replaces_all:
        locked = tuple(mod for mod in item.mods if mod.fractured)
        return [happens_to_all("Removes", mods)], [replace(item, mods=locked)]
    if item.free_affixes() & kinds:
        return [], [item]
    in_the_way = [mod for mod in mods if mod.mod.mod.kind in kinds]
    if not in_the_way:
        return [], []
    left = [item.without(mod.mod) for mod in in_the_way]
    return [happens_to("Removes", in_the_way)], left


def _offered(
    used: game_data.Currency,
    items: Sequence[game_data.Item],
    kinds: Set[game_data.AffixKind],
    domain: str | None = None,
) -> Sequence[game_data.Mod]:
    """The mods of ``kinds`` that fit on any of ``items``."""
    offered = {
        mod.id: mod
        for item in items
        for mod in game_data.rollable_mods(
            item.base,
            item.level,
            [mod.mod for mod in item.mods],
            min_mod_level=used.min_mod_level or 0,
            domain=domain,
            item_tag=used.item_tag,
        )
        if mod.kind in item.free_affixes() & kinds
    }
    return list(offered.values())
