"""An item that a player has, with its mods."""

from collections.abc import Set
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Self

from poetk.game_data._files import affix_limits
from poetk.game_data._models import AffixKind, BaseItem, Mod

JEWEL = "Jewel"
JEWEL_LIMIT = 2
"""How many prefixes and how many suffixes jewels can have. The game's files
don't say."""

AFFIX_KINDS: tuple[AffixKind, ...] = ("prefix", "suffix")

_EXTRA_AFFIX_STATS: dict[AffixKind, str] = {
    "prefix": "local_maximum_prefixes_allowed_+",
    "suffix": "local_maximum_suffixes_allowed_+",
}
"""The stats of the mods that allow a jewel one more prefix or suffix."""


class Rarity(StrEnum):
    """How rare an item is, which decides how many mods it can have."""

    NORMAL = "Normal"
    MAGIC = "Magic"
    RARE = "Rare"
    UNIQUE = "Unique"


@dataclass(frozen=True)
class ItemMod:
    """A mod on an item."""

    mod: Mod
    fractured: bool = False
    """Whether it is locked, so that nothing removes it."""
    desecrated: bool = False
    """Whether an abyssal bone added it."""
    crafted: bool = False
    """Whether an essence, an alloy or a liquid emotion added it."""


@dataclass(frozen=True, kw_only=True)
class Item:
    """An item as a player has it, to ask what can be used on it."""

    base: BaseItem
    level: int
    """The item level."""
    rarity: Rarity = Rarity.NORMAL
    mods: tuple[ItemMod, ...] = ()
    """Its prefixes, suffixes and what corrupting it added, but not its implicit
    mods and what its runes do."""
    extra_crafted_mods: int = 0
    """How many crafted mods its runes allow besides the usual one."""
    identified: bool = True
    corrupted: bool = False
    sanctified: bool = False
    mirrored: bool = False

    def without(self, mod: ItemMod) -> Self:
        """The item after ``mod`` was removed."""
        return replace(self, mods=tuple(other for other in self.mods if other != mod))

    def free_affixes(self, rarity: Rarity | None = None) -> Set[AffixKind]:
        """The kinds of mods it has room for, at ``rarity`` if it got that."""
        return frozenset(kind for kind in AFFIX_KINDS if self.room_for(kind, rarity))

    def room_for(self, kind: AffixKind, rarity: Rarity | None = None) -> int:
        """How many more mods of ``kind`` fit, at ``rarity`` if it got that."""
        count = sum(mod.mod.kind == kind for mod in self.mods)
        return max(0, self._limit(kind, rarity or self.rarity) - count)

    def _limit(self, kind: AffixKind, rarity: Rarity) -> int:
        limits = affix_limits()[rarity]
        limit = limits.prefixes if kind == "prefix" else limits.suffixes
        if limit == 0:
            return 0  # Normal and unique items have none, whatever their base says.
        if self.base.item_class == JEWEL:
            limit = min(limit, JEWEL_LIMIT)
        of_base = self.base.extra_affixes.get(kind, 0)
        return limit + of_base + self._extra(_EXTRA_AFFIX_STATS[kind])

    def _extra(self, stat: str) -> int:
        return sum(stat in line.stats for mod in self.mods for line in mod.mod.lines)
