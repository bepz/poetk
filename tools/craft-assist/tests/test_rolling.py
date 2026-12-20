from collections import defaultdict
from dataclasses import replace

import pytest
from poetk_craft_assist.rolling import added

from poetk import game_data


def rare(base: str, *mods: str) -> game_data.Item:
    """A rare item with the mods that have the ids ``mods``."""
    return game_data.Item(
        base=next(b for b in game_data.base_items().values() if b.name == base),
        level=80,
        rarity=game_data.Rarity.RARE,
        mods=tuple(game_data.ItemMod(game_data.mods()[mod]) for mod in mods),
    )


@pytest.mark.parametrize(
    "item",
    [
        rare("Gold Amulet", "IncreasedLife1"),
        rare("Attuned Wand"),  # Some of its mods keep others away.
        rare("Gold Amulet", "FireResist1", "ColdResist1", "LightningResist1"),
    ],
)
def test_two_mods_are_like_one_after_the_other(item: game_data.Item) -> None:
    expected: dict[str, float] = defaultdict(float)
    for first, chance in added(item).items():
        if chance is None:
            continue
        expected[first] += chance
        first_mod = game_data.ItemMod(game_data.mods()[first])
        for second, next_chance in added(
            replace(item, mods=(*item.mods, first_mod))
        ).items():
            expected[second] += chance * (next_chance or 0)

    found = added(item, count=2)

    known = {mod: chance for mod, chance in found.items() if chance is not None}
    assert known == pytest.approx({mod: expected[mod] for mod in known})
    assert sum(known.values()) == pytest.approx(2)


def test_adds_no_more_mods_than_fit() -> None:
    chances = added(rare("Gold Amulet"), count=8).values()

    assert sum(chance or 0 for chance in chances) == pytest.approx(6)


def test_a_full_item_gets_nothing() -> None:
    magic = replace(
        rare("Gold Amulet", "IncreasedLife1", "FireResist1"),
        rarity=game_data.Rarity.MAGIC,
    )

    assert added(magic) == {}
