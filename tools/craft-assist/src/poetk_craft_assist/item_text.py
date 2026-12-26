"""Understanding the text of an item, as the game copies it with Ctrl+Alt+C.

Sections are separated by dashes. The first names the item. A header before each
mod says what it is::

    { Crafted Suffix Modifier "of Enchanting" (Tier: 1) — Caster, Speed }
    3(2-4)% increased Cast Speed

The words depend on the game's language, see `GameWords`.
"""

import re
from collections.abc import Iterator, Sequence, Set
from dataclasses import dataclass
from functools import cache

from poetk import game_data
from poetk_craft_assist.game_words import GameWords, Header, all_words

_SEPARATOR = "--------"

_QUALITY_WORD = re.compile(r"^(Exceptional|Superior) ")
"""What the game puts before the name of a base that is better than usual."""

HIGHEST_LEVEL = 100
"""Items don't get a higher level, so every mod can roll at this one."""


OUTDATED = (
    "Its data is from version {version} of the game. If yours is newer, wait for an "
    "update of poetk."
)


class UnknownItemError(Exception):
    """The text isn't an item to craft on, or not one that poetk understands.

    The message says why, for the player.
    """


@dataclass(frozen=True)
class CopiedMod:
    """A mod, with how the item shows it."""

    mod: game_data.ItemMod
    tier: int | None
    """Its tier, 1 for the best, or `None` for what corrupting the item added."""
    text: str
    """Its lines, with the numbers of this item: ``23(16-24)% increased …``."""


@dataclass(frozen=True)
class CopiedItem:
    """An item, with how the game shows it."""

    name: str
    item: game_data.Item
    mods: tuple[CopiedMod, ...]
    """The same mods that `item` has."""


def parse_item(text: str) -> CopiedItem:
    """The item that the game describes with ``text``, in any of its languages.

    Raises:
        UnknownItemError: If it isn't an item to craft on, or if poetk doesn't
            know its base or one of its mods.
    """
    lines = text.strip().splitlines()
    words = next((words for words in all_words() if words.item_class(lines[:1])), None)
    if words is None or _SEPARATOR not in lines:
        raise UnknownItemError("The game copied something that isn't an item.")
    head = lines[: lines.index(_SEPARATOR)]
    rarity, level = words.rarity(head), words.level(lines)
    if rarity is None or level is None:
        raise UnknownItemError("This isn't an item to craft on.")
    described = list(_described_mods(lines, words))
    base = _base(head, rarity, [header.name for header, _ in described], words)
    mods = tuple(_copied_mod(header, text, base, words) for header, text in described)
    return CopiedItem(
        # Rare and unique items have a name of their own above the base's.
        name=head[2],
        item=game_data.Item(
            base=base,
            level=level,
            rarity=rarity,
            mods=tuple(mod.mod for mod in mods),
            extra_crafted_mods=words.extra_crafted_mods(lines),
            identified=not words.says(lines, "Unidentified"),
            corrupted=words.says(lines, "Corrupted", "DoubleCorrupted"),
            sanctified=words.says(lines, "Sanctified"),
            mirrored=words.says(lines, "Mirrored"),
        ),
        mods=mods,
    )


def _base(
    head: Sequence[str],
    rarity: game_data.Rarity,
    affixes: Sequence[str],
    words: GameWords,
) -> game_data.BaseItem:
    """The base that the item is made of.

    In English, its name has to match exactly. Many are part of another, so a base
    that is newer than poetk's data could be taken for a different one.
    """
    bases = words.bases.get(words.item_class(head) or "", {})
    name = head[-1]
    if words.is_english:
        if rarity is game_data.Rarity.MAGIC:
            for affix in affixes:
                name = name.removeprefix(f"{affix} ").removesuffix(f" {affix}")
        found = _QUALITY_WORD.sub("", name)
    else:
        # What else is in the name, and where, isn't known for other languages.
        found = max((known for known in bases if known in name), key=len, default="")
    if found not in bases:
        raise _not_in_data(f"how to craft on “{head[-1]}”")
    return bases[found]


def _described_mods(
    lines: Sequence[str], words: GameWords
) -> Iterator[tuple[Header, str]]:
    """The header of each prefix, suffix and what corrupting added, and its text."""
    header: Header | None = None
    text: list[str] = []
    for line in (*lines, _SEPARATOR):
        next_header = words.header(line)
        if next_header is None and line != _SEPARATOR:
            text.append(words.without_notes(line))
            continue
        if header is not None and header.kind is not None:
            yield header, "\n".join(text)
        header = next_header
        text = []


def _copied_mod(
    header: Header, text: str, base: game_data.BaseItem, words: GameWords
) -> CopiedMod:
    mod = game_data.ItemMod(
        _find_mod(header, text, base, words),
        fractured=header.fractured,
        desecrated=header.desecrated,
        crafted=header.crafted,
    )
    return CopiedMod(mod, header.tier, text)


def _find_mod(
    header: Header, text: str, base: game_data.BaseItem, words: GameWords
) -> game_data.Mod:
    """The mod that an item of the type ``base`` shows like this.

    Several mods can share a name, and even their text: then it is the one that
    can roll on the base.
    """
    named = words.mods.get((header.kind or "", header.name), ())
    matches = [mod for mod in named if words.shows(mod, text)]
    if not matches:
        # Something can have changed the text. The name is enough if it leaves
        # no doubt.
        matches = [mod for mod in named if mod.id in _rollable_ids(base.id)]
        if len(matches) != 1:
            raise _not_in_data(f"the mod “{text}”")
    return next(
        (mod for mod in matches if mod.id in _rollable_ids(base.id)), matches[0]
    )


def _not_in_data(what: str) -> UnknownItemError:
    outdated = OUTDATED.format(version=game_data.version())
    return UnknownItemError(f"poetk doesn't know {what}. {outdated}")


@cache
def _rollable_ids(base_id: str) -> Set[str]:
    """The ids of all mods that can roll on a base, whatever adds them."""
    base = game_data.base_items()[base_id]
    return {
        mod.id
        for domain in (None, "desecrated", "conquerors")
        for mod in game_data.rollable_mods(base, HIGHEST_LEVEL, domain=domain)
    }
