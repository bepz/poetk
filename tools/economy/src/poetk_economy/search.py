"""Searching prices by the names of their items, as in the game."""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from poetk import Price

_TERM = re.compile(r'(!?)(?:"([^"]*)"?|(\S+))')
"""A word of a search, or a phrase in quotes, either after a ``!`` to leave
out the names that match it."""


@dataclass(frozen=True)
class _Term:
    pattern: re.Pattern[str]
    excludes: bool

    def matches(self, name: str) -> bool:
        return bool(self.pattern.search(name)) != self.excludes


def search(prices: Iterable[Price], query: str) -> list[Price]:
    """The prices of the items whose names match every word of ``query``.

    As in the game's search, each word is a regular expression, like
    ``aug|trans``, and ignores case. A ``!`` before a word leaves out the
    names that match it, and quotes keep a phrase with spaces together. A
    word that isn't a valid expression, like ``orb(``, is plain text.

    The best matches come first: the item named ``query``, then names that
    start with it, then the others. Among equal matches, what is traded more
    comes first, then what is listed more. An empty ``query`` matches nothing.
    """
    terms = _terms(query)
    if not terms:
        return []
    found = [price for price in prices if all(t.matches(price.name) for t in terms)]
    query = " ".join(query.casefold().split())

    def rank(price: Price) -> tuple[bool, bool, float, int]:
        name = price.name.casefold()
        return (
            name != query,
            not name.startswith(query),
            -price.volume,
            -(price.listings or 0),
        )

    return sorted(found, key=rank)


def _terms(query: str) -> list[_Term]:
    return [
        _Term(_pattern(phrase or word), excludes=bool(exclude))
        for exclude, phrase, word in _TERM.findall(query)
        if phrase or word
    ]


def _pattern(text: str) -> re.Pattern[str]:
    try:
        return re.compile(text, re.IGNORECASE)
    except re.error:
        return re.compile(re.escape(text), re.IGNORECASE)
