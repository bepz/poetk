"""Understanding the text of an item, as the game copies it with Ctrl+Alt+C.

Sections are separated by dashes. The first names the item. A header before each
mod says what it is::

    { Crafted Suffix Modifier "of Enchanting" (Tier: 1) — Caster, Speed }
    3(2-4)% increased Cast Speed

Only English is understood.
"""

import re
from collections.abc import Iterator, Mapping, Sequence, Set
from dataclasses import dataclass
from functools import cache

from poetk import game_data

_SEPARATOR = "--------"
_CORRUPTION = "Corruption Enhancement"
_CORRUPTED = frozenset({"Corrupted", "Twice Corrupted"})

_MOD_HEADER = re.compile(r"\{ (?P<title>.+?)(?: \(Tier: (?P<tier>\d+)\))?(?: — .*)? \}")
_AFFIX_TITLE = re.compile(
    r'(?P<marks>.*)(?P<kind>Prefix|Suffix) Modifier "(?P<name>.*)"'
)

_ROLLED_NUMBER = re.compile(r"-?[\d.]+(\(-?[\d.]+--?[\d.]+\))")
"""A number and the range it can have: ``23(16-24)``."""

_CHANGED_NUMBER = re.compile(r"-?[\d.]+\((-?[\d.]+)\)")
"""A number that something changed, and what it was before: ``6(5)``."""

_UNSCALABLE = " — Unscalable Value"

_QUALITY_WORD = re.compile(r"^(Exceptional|Superior) ")
"""What the game puts before the name of a base that is better than usual."""

_HIGHEST_LEVEL = 100
"""Items don't get a higher level, so every mod can roll at this one."""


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
    """The item that the game describes with ``text``.

    Raises:
        UnknownItemError: If it isn't an item to craft on, or if poetk doesn't
            know its base or one of its mods.
    """
    lines = text.strip().splitlines()
    if _SEPARATOR not in lines:
        raise UnknownItemError("The game copied something that isn't an item.")
    head = lines[: lines.index(_SEPARATOR)]
    rarity = _rarity(_value(head, "Rarity"))
    base = _base(lines, rarity)
    mods = tuple(_mods(lines, base))
    return CopiedItem(
        # Rare and unique items have a name of their own above the base's.
        name=head[2],
        item=game_data.Item(
            base=base,
            level=int(_value(lines, "Item Level")),
            rarity=rarity,
            mods=tuple(mod.mod for mod in mods),
            identified="Unidentified" not in lines,
            corrupted=not _CORRUPTED.isdisjoint(lines),
            sanctified="Sanctified" in lines,
            mirrored="Mirrored" in lines,
        ),
        mods=mods,
    )


def _value(lines: Sequence[str], label: str) -> str:
    """What follows ``label`` in the first line that starts with it."""
    start = f"{label}: "
    for line in lines:
        if line.startswith(start):
            return line.removeprefix(start).strip()
    raise UnknownItemError(f"The copied text has no “{label}”, is the game in English?")


def _rarity(name: str) -> game_data.Rarity:
    try:
        return game_data.Rarity(name)
    except ValueError:
        raise UnknownItemError("This isn't an item to craft on.") from None


def _base(lines: Sequence[str], rarity: game_data.Rarity) -> game_data.BaseItem:
    """The base that the item is made of.

    Its name has to match exactly. Many are part of another, so a base that is
    newer than poetk's data could be taken for a different one.
    """
    head = lines[: lines.index(_SEPARATOR)]
    class_name, name = _value(head, "Item Class"), head[-1]
    if rarity == game_data.Rarity.MAGIC:
        name = _without_affixes(name, lines)
    base = _bases_by_name().get((class_name, _QUALITY_WORD.sub("", name)))
    if base is None:
        raise UnknownItemError(f"poetk doesn't know how to craft on “{head[-1]}”.")
    return base


def _without_affixes(name: str, lines: Sequence[str]) -> str:
    """The ``name`` of a magic item without the names of its mods around it."""
    for header, _ in _described_mods(lines):
        if affix := _AFFIX_TITLE.fullmatch(header["title"]):
            name = name.removeprefix(f"{affix['name']} ")
            name = name.removesuffix(f" {affix['name']}")
    return name


@cache
def _bases_by_name() -> Mapping[tuple[str, str], game_data.BaseItem]:
    """The bases by the name of their item class, and their own.

    Where bases share both, the first will do: they can have the same mods.
    """
    classes = game_data.translation().item_classes
    bases: dict[tuple[str, str], game_data.BaseItem] = {}
    for base in game_data.base_items().values():
        bases.setdefault((classes[base.item_class], base.name), base)
    return bases


def _mods(lines: Sequence[str], base: game_data.BaseItem) -> Iterator[CopiedMod]:
    """The prefixes, the suffixes and what corrupting the item added."""
    for header, text in _described_mods(lines):
        title = header["title"]
        if title == _CORRUPTION:
            yield CopiedMod(
                game_data.ItemMod(_find_mod("corrupted", "", text, base)), None, text
            )
        elif affix := _AFFIX_TITLE.fullmatch(title):
            mod = _find_mod(affix["kind"].lower(), affix["name"], text, base)
            marks = affix["marks"]
            yield CopiedMod(
                game_data.ItemMod(
                    mod,
                    fractured="Fractured" in marks,
                    desecrated="Desecrated" in marks,
                    crafted="Crafted" in marks,
                ),
                int(header["tier"]) if header["tier"] else None,
                text,
            )


def _described_mods(lines: Sequence[str]) -> Iterator[tuple[re.Match[str], str]]:
    """The header of each mod, and its text, which can have several lines."""
    header: re.Match[str] | None = None
    text: list[str] = []
    for line in (*lines, _SEPARATOR):
        next_header = _MOD_HEADER.fullmatch(line)
        if next_header is None and line != _SEPARATOR:
            text.append(line.removesuffix(_UNSCALABLE))
            continue
        if header is not None:
            yield header, "\n".join(text)
        header = next_header
        text = []


def _find_mod(
    kind: str, name: str, text: str, base: game_data.BaseItem
) -> game_data.Mod:
    """The mod that an item of the type ``base`` shows like this.

    Several mods can share a name, and even their text: then it is the one that
    can roll on the base.
    """
    named = _mods_by_name().get((kind, name), ())
    written = _normal_text(text)
    matches = [mod for mod in named if _text_of(mod) == written]
    if not matches:
        # Something can have changed the text. The name is enough if it leaves
        # no doubt.
        matches = [mod for mod in named if mod.id in _rollable_ids(base.id)]
        if len(matches) != 1:
            raise UnknownItemError(f"poetk doesn't know the mod “{text}”.")
    return next(
        (mod for mod in matches if mod.id in _rollable_ids(base.id)), matches[0]
    )


@cache
def _mods_by_name() -> Mapping[tuple[str, str], Sequence[game_data.Mod]]:
    """The mods by their kind and name. Those of corrupted items have no name."""
    mods: dict[tuple[str, str], list[game_data.Mod]] = {}
    for mod in game_data.mods().values():
        mods.setdefault((mod.kind, mod.name), []).append(mod)
    return mods


@cache
def _rollable_ids(base_id: str) -> Set[str]:
    """The ids of all mods that can roll on a base, whatever adds them."""
    base = game_data.base_items()[base_id]
    return {
        mod.id
        for domain in (None, "desecrated", "conquerors")
        for mod in game_data.rollable_mods(base, _HIGHEST_LEVEL, domain=domain)
    }


def _text_of(mod: game_data.Mod) -> Sequence[str]:
    """The lines of ``mod`` in the form of `_normal_text`."""
    return _normal_text("\n".join(line.text for line in mod.lines))


def _normal_text(text: str) -> Sequence[str]:
    """The lines of ``text`` as the game's data has them, in a fixed order.

    ``+23(16-24) to Armour`` becomes ``+(16-24) to Armour``.
    """
    text = _ROLLED_NUMBER.sub(r"\1", text)
    return sorted(_CHANGED_NUMBER.sub(r"\1", text).splitlines())
