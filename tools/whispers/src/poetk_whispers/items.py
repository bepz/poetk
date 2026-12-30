"""Finds the names of items in what players write.

The log has the name of a linked item as plain text, without anything that says
it was a link. So this looks for what the names of items are made of, in English.
"""

import re
from collections.abc import Iterable, Sequence
from functools import cache

from poetk import game_data

_WORD = r"[^\W\d_a-z][\w'-]*"
"""A word that starts with a capital letter."""

_TITLE = (
    r"(?!(?:WTS|WTB|PC|Selling|Buying)\b)"
    rf"{_WORD}(?: (?:(?:of|the|at|and|in|to|for|from|on|a) )*{_WORD}){{0,5}}, "
)
"""The name of a rare or unique item: *Rise of the Phoenix,* Omen Crest Shield."""

_QUALITY = "(?:Superior|Exceptional) "

_TRADED = "(?<=buy your ).+?(?= listed for | for my )"
"""What the trade site's messages ask for."""


def split_at_items(text: str) -> Sequence[tuple[str, bool]]:
    """The parts of ``text``, each with whether it is the name of an item.

    A single word, like *Ruby*, only counts in the trade site's messages, as
    players write it about other things too.
    """
    parts: list[tuple[str, bool]] = []
    end = 0
    for match in _pattern().finditer(text):
        if match["traded"] is None and " " not in match[0]:
            continue
        parts += [(text[end : match.start()], False), (match[0], True)]
        end = match.end()
    return [*parts, (text[end:], False)]


@cache
def _pattern() -> re.Pattern[str]:
    mods = game_data.mods().values()
    bases = [base.name for base in game_data.base_items().values()]
    # Currency, omens, essences and the like.
    others = [item.name for item in game_data.traded_items().values()]
    names = _any_of([*bases, *others])
    prefixes = _any_of(mod.name for mod in mods if mod.kind == "prefix")
    suffixes = _any_of(mod.name for mod in mods if mod.kind == "suffix")
    return re.compile(
        rf"(?P<traded>{_TRADED})"
        rf"|(?<!\w)(?:{_TITLE}|{prefixes} )?(?:{_QUALITY})?"
        rf"{names}(?: {suffixes})?(?!\w)"
    )


def _any_of(names: Iterable[str]) -> str:
    """A pattern for any of ``names``, the longest that fits."""
    longest_first = sorted({name for name in names if name}, key=len, reverse=True)
    return f"(?:{'|'.join(map(re.escape, longest_first))})"
