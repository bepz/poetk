"""Which mods can appear on an item."""

from collections.abc import Iterable, Sequence, Set
from functools import cache

from poetk.game_data._files import mods
from poetk.game_data._models import BaseItem, Mod

CORRUPTED = "corrupted"
DESECRATED = "desecrated"


def rollable_mods(
    base: BaseItem,
    item_level: int,
    present: Iterable[Mod] = (),
    *,
    min_mod_level: int = 0,
    domain: str | None = None,
    item_tag: str | None = None,
) -> Sequence[Mod]:
    """The prefixes and suffixes that can roll on an item.

    It doesn't matter whether the item has room for them, see
    `Item.free_affixes`.

    Args:
        base: The type of the item.
        item_level: The item's level, which its mods can't exceed.
        present: The mods on the item. They keep others of their groups away,
            and those that their tags rule out.
        min_mod_level: The lowest level of the mods, see
            `Currency.min_mod_level`.
        domain: ``desecrated`` for what abyssal bones add, ``conquerors`` for
            what bloodmarks become. The item's own mods without it.
        item_tag: A tag that the item has for now, see `Currency.item_tag`.
    """
    present = tuple(present)
    taken = {group for mod in present for group in mod.groups}
    tags = {*base.tags, *(tag for mod in present for tag in mod.adds_tags)}
    if item_tag is not None:
        tags.add(item_tag)
    domain = domain or base.domain
    # Abyssal bones don't care about the item level.
    max_mod_level = None if domain == DESECRATED else item_level
    return [
        mod
        for mod in _allowed_mods(domain, frozenset(tags))
        if mod.level >= min_mod_level
        and (max_mod_level is None or mod.level <= max_mod_level)
        and taken.isdisjoint(mod.groups)
    ]


def corruption_mods(base: BaseItem) -> Sequence[Mod]:
    """The enchantments that an item of the type ``base`` can get when corrupted."""
    return [
        mod
        for mod in mods().values()
        if mod.kind == CORRUPTED
        and mod.domain == base.domain
        and _is_allowed(mod, frozenset(base.tags))
    ]


@cache
def _allowed_mods(domain: str, tags: Set[str]) -> Sequence[Mod]:
    """The prefixes and suffixes of ``domain`` for items with ``tags``."""
    return tuple(
        mod
        for mod in mods().values()
        if mod.domain == domain and mod.kind != CORRUPTED and _is_allowed(mod, tags)
    )


def _is_allowed(mod: Mod, tags: Set[str]) -> bool:
    """Whether the first of the mod's spawn tags among ``tags`` allows it."""
    return next((spawn.allowed for spawn in mod.spawn_tags if spawn.tag in tags), False)
