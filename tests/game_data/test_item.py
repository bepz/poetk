from poetk import game_data
from poetk.game_data import BaseItem, Item, ItemMod, Rarity, rollable_mods


def base(name: str) -> BaseItem:
    return next(base for base in game_data.base_items().values() if base.name == name)


def prefixes(of: BaseItem) -> list[ItemMod]:
    return [ItemMod(mod) for mod in rollable_mods(of, 80) if mod.kind == "prefix"]


def test_rarity_decides_the_room_for_mods() -> None:
    ring = base("Sapphire Ring")
    prefix = prefixes(ring)[0]

    magic = Item(base=ring, level=80, rarity=Rarity.MAGIC, mods=(prefix,))

    assert magic.free_affixes() == {"suffix"}
    assert magic.free_affixes(Rarity.RARE) == {"prefix", "suffix"}
    assert magic.without(prefix).free_affixes() == {"prefix", "suffix"}


def test_jewels_have_room_for_two_mods_of_each_kind() -> None:
    ruby = base("Ruby")

    jewel = Item(
        base=ruby, level=80, rarity=Rarity.RARE, mods=tuple(prefixes(ruby)[:2])
    )

    assert jewel.free_affixes() == {"suffix"}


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
