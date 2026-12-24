"""Which runeshape combination a row of runes in the book is."""

import re
from collections.abc import Mapping
from pathlib import Path

from poetk import Price, Prices, game_data

_MARKUP = re.compile(r"\[(?:[^|\]]*\|)?([^\]]*)\]")
"""The game's markup in descriptions, like ``[Rarity|Unique]``, which shows
as its last part."""


class Combinations:
    """The runeshape combinations, found by the pictures of their runes."""

    def __init__(
        self,
        runeshapes: Mapping[str, game_data.Runeshape],
        pictures: Mapping[str, Path],
    ) -> None:
        """Know ``runeshapes`` by the ``pictures`` of their runes, by rune id."""
        self._by_pictures: dict[tuple[Path, ...], game_data.Runeshape] = {}
        for runeshape in runeshapes.values():
            key = tuple(pictures[rune] for rune in runeshape.runes)
            self._by_pictures.setdefault(key, runeshape)

    def find(self, pictures: tuple[Path, ...]) -> game_data.Runeshape | None:
        """The combination of runes with ``pictures``, left to right, if any."""
        return self._by_pictures.get(pictures)


def reward_price(runeshape: game_data.Runeshape, prices: Prices) -> Price | None:
    """What the reward of ``runeshape`` is worth, if poe.ninja prices it.

    Gems of a level that the combination sets aren't on the exchange, unlike
    uncut gems, which have their level in their name.
    """
    reward = runeshape.reward
    if reward is None or runeshape.gem_level is not None:
        return None
    price = prices.find(reward.name)
    return None if price is None else price.times(runeshape.count)


def combination_name(runeshape: game_data.Runeshape) -> str:
    """What ``runeshape`` makes, as the book says, like *3x Orb of Alchemy*."""
    reward = runeshape.reward
    if reward is None:
        return _MARKUP.sub(r"\1", runeshape.description or runeshape.id)
    if runeshape.gem_level is not None:
        return f"{reward.name} (level {runeshape.gem_level})"
    return f"{runeshape.count}x {reward.name}"
