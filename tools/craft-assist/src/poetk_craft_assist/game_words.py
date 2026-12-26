"""How the game writes items in each of its languages."""

import re
from collections.abc import Iterator, Mapping, Sequence, Set
from dataclasses import dataclass
from functools import cache, cached_property

from poetk import game_data

_CRAFTED, _DESECRATED, _FRACTURED = "Crafted", "Desecrated", "Fractured"
_AFFIXES = {"prefix": "Prefix", "suffix": "Suffix"}

_EXTRA_CRAFTED_MODS = "stat_1963398329"
"""The `game_data.StatLine.id` of *Can have # additional Crafted Modifiers*."""

_NUMBER = r"\d+(?:\.\d+)?"
_RANGE = rf"\(-?{_NUMBER}--?{_NUMBER}\)"
_ROLLED = re.compile(rf"-?{_NUMBER}({_RANGE})")
"""A number and the range it can have: ``23(16-24)``."""
_CHANGED = re.compile(rf"-?{_NUMBER}\((-?{_NUMBER})\)")
"""A number that something changed, and what it was before: ``6(5)``."""
_VALUE = re.compile(rf"[+-]?({_RANGE}|{_NUMBER}|#)")
"""A number or a range of them, or what stands for it in `game_data.StatText`."""


@dataclass(frozen=True)
class Header:
    """What the line above a mod says."""

    kind: str | None
    """`game_data.Mod.kind`, or `None` for other mods, like implicit ones."""
    name: str = ""
    tier: int | None = None
    fractured: bool = False
    desecrated: bool = False
    crafted: bool = False


class GameWords:
    """The words around names and mods in one language, and the names themselves."""

    def __init__(self, language: game_data.Language) -> None:
        """Read the words of ``language``."""
        self.is_english = language is game_data.Language.ENGLISH
        self._translation = game_data.translation(language)
        self._words = self._translation.words
        tier = _pattern(self._words["ModDescriptionLineTier"])
        self._header = re.compile(rf"\{{ (?P<title>.+?)(?: {tier})?(?: — .*)? \}}")
        self._marks = {
            mark: re.compile(_pattern(self._words[f"ModDescriptionLine{mark}"]))
            for mark in (_CRAFTED, _DESECRATED, _FRACTURED)
        }
        self._affixes = {
            kind: re.compile(_pattern(self._words[f"ModDescriptionLine{word}"]))
            for kind, word in _AFFIXES.items()
        }

        # The game notes where a line comes from: ``… Crafted Modifier (rune)``.
        self._extra_crafted_mods = [
            re.compile(
                re.escape(written.text).replace(r"\#", r"(\d+)") + r"(?: \(.+\))?"
            )
            for written in self._translation.stats[_EXTRA_CRAFTED_MODS]
        ]

    def item_class(self, lines: Sequence[str]) -> str | None:
        """The name of the item's class, which only items have."""
        return self._value(lines, "ItemDisplayStringClass")

    def level(self, lines: Sequence[str]) -> int | None:
        """The item level."""
        level = self._value(lines, "ItemDisplayStringItemLevel")
        return None if level is None else int(level)

    def rarity(self, lines: Sequence[str]) -> game_data.Rarity | None:
        """The rarity, or `None` for what can't have mods, like currency."""
        name = self._value(lines, "ItemDisplayStringRarity")
        return next(
            (
                rarity
                for rarity in game_data.Rarity
                if self._words[f"ItemDisplayString{rarity}"] == name
            ),
            None,
        )

    def says(self, lines: Sequence[str], *states: str) -> bool:
        """Whether a line is one of ``states``, like *Corrupted*."""
        return any(self._words[f"ItemPopup{state}"] in lines for state in states)

    def extra_crafted_mods(self, lines: Sequence[str]) -> int:
        """How many crafted mods the item can have besides the usual one."""
        matches = (
            pattern.fullmatch(line)
            for line in lines
            for pattern in self._extra_crafted_mods
        )
        return sum(int(match[1]) for match in matches if match)

    def header(self, line: str) -> Header | None:
        """What ``line`` says about the mod below it, if it is above one."""
        match = self._header.fullmatch(line)
        if match is None:
            return None
        title = match["title"]
        if title == self._words["ModDescriptionLineCorruptedImplicit"]:
            return Header("corrupted")
        marks, title = self._split_marks(title)
        for kind, pattern in self._affixes.items():
            if affix := pattern.fullmatch(title):
                return Header(
                    kind,
                    name=affix[1],
                    tier=int(match[2]) if match[2] else None,
                    fractured=_FRACTURED in marks,
                    desecrated=_DESECRATED in marks,
                    crafted=_CRAFTED in marks,
                )
        return Header(None)

    def without_notes(self, line: str) -> str:
        """``line`` of a mod without what the game adds about its numbers."""
        note = self._words["DescriptionLabelFixedValueStat"]
        return line.removesuffix(note).rstrip()

    def shows(self, mod: game_data.Mod, text: str) -> bool:
        """Whether an item shows ``mod`` as ``text``, which has the item's numbers."""
        text = _CHANGED.sub(r"\1", _ROLLED.sub(r"\1", text))
        english = "\n".join(line.text for line in mod.lines)
        return _numbers(text) == _numbers(english) and self._has_lines(mod, text)

    def _has_lines(self, mod: game_data.Mod, text: str) -> bool:
        """Whether the words of ``text`` are those of ``mod``, in any order."""
        left = _VALUE.sub("#", text).splitlines()
        for line in mod.lines:
            # The game has several texts where a number can be negative, for example.
            texts = self._translation.stats[line.trade_id]
            for written in texts:
                parts = _VALUE.sub("#", written.text).splitlines()
                if all(part in left for part in parts):
                    left = [part for part in left if part not in parts]
                    break
            else:
                return False
        return not left

    @cached_property
    def bases(self) -> Mapping[str, Mapping[str, game_data.BaseItem]]:
        """The bases by the name of their item class, and their own.

        Where bases share both, the first will do in English, as they can have the
        same mods. In other languages, a few different ones share a name.
        """
        bases: dict[str, dict[str, game_data.BaseItem]] = {}
        for base in game_data.base_items().values():
            of_class = bases.setdefault(
                self._translation.item_classes[base.item_class], {}
            )
            of_class.setdefault(self._translation.items[base.id], base)
        return bases

    @cached_property
    def mods(self) -> Mapping[tuple[str, str], Sequence[game_data.Mod]]:
        """The mods by their kind and name. Those of corrupted items have no name."""
        mods: dict[tuple[str, str], list[game_data.Mod]] = {}
        for mod in game_data.mods().values():
            # A name can depend on the gender of the item's name.
            for name in self._translation.mods.get(mod.id) or ("",):
                mods.setdefault((mod.kind, name), []).append(mod)
        return mods

    def _split_marks(self, title: str) -> tuple[Set[str], str]:
        """What is special about a mod, and the ``title`` without it."""
        for mark, pattern in self._marks.items():
            if match := pattern.fullmatch(title):
                # A mod can have several marks, in any order.
                marks, title = self._split_marks(match[1])
                return {mark, *marks}, title
        return set(), title

    def _value(self, lines: Sequence[str], word: str) -> str | None:
        """What follows the label ``word`` in the first line that starts with it."""
        # Chinese and Japanese have a wide colon of their own.
        label = re.compile(rf"{re.escape(self._words[word])}\s*[:\uff1a]\s*(.*)")
        matches = (label.fullmatch(line) for line in lines)
        return next((match[1].strip() for match in matches if match), None)


def all_words() -> Iterator[GameWords]:
    """The words of each language, English first."""
    return (_words_of(language) for language in game_data.Language)


@cache
def _words_of(language: game_data.Language) -> GameWords:
    return GameWords(language)


def _pattern(text: str) -> str:
    """A pattern for ``text``, with a group in place of ``{0}``."""
    return re.escape(text).replace(r"\{0\}", "(.+)")


def _numbers(text: str) -> Sequence[str]:
    return sorted(_VALUE.findall(text))
