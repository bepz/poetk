from collections.abc import Set

import pytest

from poetk import game_data
from poetk.game_data import AffixKind, BaseItem, Item, ItemMod, Rarity, rollable_mods


def base(name: str) -> BaseItem:
    return next(base for base in game_data.base_items().values() if base.name == name)


def affixes(of: BaseItem, kind: AffixKind) -> list[ItemMod]:
    return [ItemMod(mod) for mod in rollable_mods(of, 80) if mod.kind == kind]


def prefixes(of: BaseItem) -> list[ItemMod]:
    return affixes(of, "prefix")


def test_rarity_decides_the_room_for_mods() -> None:
    ring = base("Sapphire Ring")
    prefix = prefixes(ring)[0]

    magic = Item(base=ring, level=80, rarity=Rarity.MAGIC, mods=(prefix,))

    assert magic.free_affixes() == {"suffix"}
    assert magic.free_affixes(Rarity.RARE) == {"prefix", "suffix"}
    assert magic.without(prefix).free_affixes() == {"prefix", "suffix"}


def test_counts_the_room_for_mods() -> None:
    ring = base("Sapphire Ring")

    magic = Item(base=ring, level=80, rarity=Rarity.MAGIC, mods=tuple(prefixes(ring)))

    assert magic.room_for("suffix") == 1
    assert magic.room_for("prefix") == 0
    assert magic.room_for("suffix", Rarity.RARE) == 3


def test_jewels_have_room_for_two_mods_of_each_kind() -> None:
    ruby = base("Ruby")

    jewel = Item(
        base=ruby, level=80, rarity=Rarity.RARE, mods=tuple(prefixes(ruby)[:2])
    )

    assert jewel.free_affixes() == {"suffix"}


@pytest.mark.parametrize(
    ("name", "most_prefixes", "most_suffixes"),
    [
        ("Distorted Amulet", 3, 2),
        ("Absent Amulet", 2, 2),
        ("Dusk Ring", 4, 2),
        ("Tenebrous Ring", 1, 5),
    ],
)
def test_some_bases_have_room_for_more_or_fewer(
    name: str, most_prefixes: int, most_suffixes: int
) -> None:
    of = base(name)
    all_prefixes, all_suffixes = affixes(of, "prefix"), affixes(of, "suffix")

    def free(prefix_count: int, suffix_count: int) -> Set[AffixKind]:
        mods = (*all_prefixes[:prefix_count], *all_suffixes[:suffix_count])
        return Item(base=of, level=80, rarity=Rarity.RARE, mods=mods).free_affixes()

    assert free(most_prefixes - 1, most_suffixes - 1) == {"prefix", "suffix"}
    assert free(most_prefixes, most_suffixes) == frozenset()


def test_the_limit_of_a_base_applies_to_magic_items() -> None:
    amulet = base("Distorted Amulet")  # One suffix fewer.
    prefix = prefixes(amulet)[0]

    magic = Item(base=amulet, level=75, rarity=Rarity.MAGIC, mods=(prefix,))

    assert magic.free_affixes() == frozenset()
    assert magic.without(prefix).free_affixes() == {"prefix"}


def test_normal_items_have_no_room_whatever_their_base_allows() -> None:
    ring = Item(base=base("Dusk Ring"), level=80)

    assert ring.free_affixes() == frozenset()


def test_some_mods_allow_a_jewel_one_more() -> None:
    ruby = base("Ruby")
    suffixes = [mod for mod in rollable_mods(ruby, 80) if mod.kind == "suffix"]
    one_more_suffix = game_data.mods()["CraftedJewelAdditionalSuffixAllowed"]

    full = Item(
        base=ruby,
        level=80,
        rarity=Rarity.RARE,
        mods=(ItemMod(suffixes[0]), ItemMod(suffixes[1])),
    )
    crafted = Item(
        base=ruby,
        level=80,
        rarity=Rarity.RARE,
        mods=(*full.mods, ItemMod(one_more_suffix)),
    )

    assert full.free_affixes() == {"prefix"}
    assert crafted.free_affixes() == {"prefix", "suffix"}
