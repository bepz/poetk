from collections.abc import Iterable
from dataclasses import replace

import pytest

from poetk import game_data
from poetk.game_data import (
    AffixKind,
    BaseItem,
    Item,
    ItemMod,
    Rarity,
    obstacle,
    omens_for,
    rollable_mods,
    usable_on,
)
from poetk.game_data._usage import (
    IDENTIFY,
    OMEN_RULES,
    OTHER_OMENS,
    OTHER_USES,
    RULES,
)

IDS = {
    used.name: key
    for group in (
        game_data.currency(),
        game_data.essences(),
        game_data.omens(),
        game_data.augments(),
    )
    for key, used in group.items()
}


def base(name: str) -> BaseItem:
    return next(base for base in game_data.base_items().values() if base.name == name)


def mods(of: BaseItem, *kinds: AffixKind) -> tuple[ItemMod, ...]:
    """Mods of these ``kinds`` that an item can have together."""
    chosen: list[ItemMod] = []
    for kind in kinds:
        rollable = rollable_mods(of, 80, [mod.mod for mod in chosen])
        chosen.append(ItemMod(next(mod for mod in rollable if mod.kind == kind)))
    return tuple(chosen)


def item(name: str, rarity: Rarity, *kinds: AffixKind) -> Item:
    return Item(base=base(name), level=80, rarity=rarity, mods=mods(base(name), *kinds))


def with_mods(changed: Item, mods: Iterable[ItemMod]) -> Item:
    return replace(changed, mods=tuple(mods))


def names(used: Iterable[str]) -> set[str]:
    return {name for name, key in IDS.items() if key in set(used)}


NORMAL_RING = item("Sapphire Ring", Rarity.NORMAL)
MAGIC_RING = item("Sapphire Ring", Rarity.MAGIC, "prefix")
FULL_MAGIC_RING = item("Sapphire Ring", Rarity.MAGIC, "prefix", "suffix")
RARE_RING = item("Sapphire Ring", Rarity.RARE, "prefix", "suffix", "prefix")
FULL_RING = item(
    "Sapphire Ring",
    Rarity.RARE,
    *("prefix", "prefix", "prefix"),
    *("suffix", "suffix", "suffix"),
)
UNIQUE_RING = replace(NORMAL_RING, rarity=Rarity.UNIQUE)
CORRUPTED_RING = replace(RARE_RING, corrupted=True)
FRACTURED_RING = with_mods(
    FULL_RING, (replace(mod, fractured=True) for mod in FULL_RING.mods)
)
CRAFTED_RING = with_mods(
    FULL_RING, (replace(FULL_RING.mods[0], crafted=True), *FULL_RING.mods[1:])
)
DESECRATED_RING = with_mods(
    FULL_RING, (replace(mod, desecrated=True) for mod in FULL_RING.mods)
)
MAGIC_JEWEL = item("Ruby", Rarity.MAGIC, "prefix")
RARE_JEWEL = item("Ruby", Rarity.RARE, "prefix")
CRAFTED_JEWEL = with_mods(
    RARE_JEWEL, (replace(mod, crafted=True) for mod in RARE_JEWEL.mods)
)
MAGIC_FLASK = item("Lesser Life Flask", Rarity.MAGIC, "prefix")
MAGIC_CHARM = item("Thawing Charm", Rarity.MAGIC, "prefix")
MAGIC_COIN = item("Prospero's Coin", Rarity.MAGIC, "prefix")
NORMAL_WAND = item("Attuned Wand", Rarity.NORMAL)
NORMAL_WAYSTONE = item("Waystone (Tier 1)", Rarity.NORMAL)
RARE_WAYSTONE = item("Waystone (Tier 1)", Rarity.RARE, "prefix", "suffix")
NORMAL_TABLET = item("Breach Tablet", Rarity.NORMAL)

ENCHANTMENT = ItemMod(
    next(mod for mod in game_data.mods().values() if mod.kind == "corrupted")
)
ENCHANTED_RING = with_mods(CORRUPTED_RING, (*RARE_RING.mods, ENCHANTMENT))
FIRE_RESISTANCE = ItemMod(game_data.mods()["FireResist1"])


@pytest.mark.parametrize(
    ("name", "used_on"),
    [
        ("Orb of Transmutation", NORMAL_RING),
        ("Orb of Transmutation", NORMAL_WAYSTONE),
        ("Orb of Augmentation", MAGIC_RING),
        ("Orb of Alchemy", MAGIC_RING),
        ("Regal Orb", FULL_MAGIC_RING),
        ("Exalted Orb", RARE_RING),
        ("Chaos Orb", FULL_RING),
        ("Orb of Annulment", MAGIC_RING),
        ("Divine Orb", UNIQUE_RING),
        ("Fracturing Orb", FULL_RING),
        ("Orb of Chance", NORMAL_RING),
        ("Vaal Orb", NORMAL_RING),
        ("Mirror of Kalandra", RARE_JEWEL),
        ("Arcanist's Etcher", NORMAL_WAND),
        ("Artificer's Orb", NORMAL_WAND),
        ("Glassblower's Bauble", MAGIC_FLASK),
        ("Perfect Flux", NORMAL_WAND),
        ("Perfect Flux", item("Portent Amulet", Rarity.NORMAL)),
        ("Perfect Flux", UNIQUE_RING),
        ("Architect's Orb", CORRUPTED_RING),
        ("Kamasa's Orb of Sacrifice", ENCHANTED_RING),
        ("Orb of Extraction", CORRUPTED_RING),
        ("Ancient Infuser", NORMAL_TABLET),
        ("Diluted Liquid Ire", RARE_JEWEL),
        ("Liquid Despair", item("Sapphire", Rarity.RARE, "prefix", "suffix")),
        ("Potent Liquid Contempt", RARE_JEWEL),
        (
            "Blazing Flux",
            with_mods(MAGIC_RING, [ItemMod(game_data.mods()["ColdResist1"])]),
        ),
        ("Preserved Collarbone", FULL_RING),
        ("Auric Gold", MAGIC_RING),
        ("Raw Bloodstone", RARE_JEWEL),
        ("Bloodvial of Rithva", RARE_RING),
        ("Scroll of Wisdom", replace(RARE_RING, identified=False)),
        ("Essence of Insulation", MAGIC_RING),
        ("Perfect Essence of the Mind", RARE_RING),
        ("Omen of Sinistral Exaltation", RARE_RING),
        ("Omen of Chaotic Rarity", RARE_WAYSTONE),
        ("Omen of Catalysing Exaltation", RARE_RING),
        ("Omen of Homogenising Coronation", MAGIC_RING),
        ("Omen of Light", DESECRATED_RING),
        ("Omen of Dextral Crystallisation", RARE_RING),
        ("Omen of Recombination", RARE_RING),
        ("Lesser Desert Rune", NORMAL_WAND),
    ],
)
def test_usable(name: str, used_on: Item) -> None:
    assert obstacle(IDS[name], used_on) is None


@pytest.mark.parametrize(
    ("name", "used_on", "reason"),
    [
        ("Exalted Orb", MAGIC_RING, "needs a rare item, and this one is magic"),
        ("Orb of Alchemy", RARE_RING, "needs a normal or magic item"),
        ("Exalted Orb", FULL_RING, "no room for another mod"),
        ("Exalted Orb", CORRUPTED_RING, "is corrupted"),
        ("Exalted Orb", replace(RARE_RING, mirrored=True), "is mirrored"),
        ("Exalted Orb", replace(RARE_RING, sanctified=True), "is sanctified"),
        ("Exalted Orb", replace(RARE_RING, identified=False), "isn't identified"),
        ("Perfect Exalted Orb", replace(RARE_RING, level=10), "No mod that it could"),
        ("Regal Orb", MAGIC_FLASK, "Life Flasks can't be rare"),
        ("Regal Orb", MAGIC_COIN, "can't be rare"),
        ("Chaos Orb", FRACTURED_RING, "no mod that can be removed"),
        ("Perfect Chaos Orb", replace(FULL_RING, level=10), "No mod that it could"),
        ("Fracturing Orb", RARE_RING, "needs 4 mods that can be fractured"),
        ("Fracturing Orb", DESECRATED_RING, "needs 4 mods that can be fractured"),
        ("Fracturing Orb", FRACTURED_RING, "already has a fractured mod"),
        ("Orb of Chance", item("Ruby", Rarity.NORMAL), "can't be used on Jewels"),
        ("Vaal Orb", NORMAL_TABLET, "can't be used on Tablet"),
        ("Mirror of Kalandra", UNIQUE_RING, "can't be used on unique items"),
        ("Mirror of Kalandra", RARE_WAYSTONE, "can't be used on Waystones"),
        ("Armourer's Scrap", NORMAL_RING, "can't be used on Rings"),
        ("Glassblower's Bauble", MAGIC_CHARM, "can't be used on Charms"),
        ("Perfect Flux", NORMAL_RING, "Sapphire Ring doesn't grant a skill"),
        ("Architect's Orb", RARE_RING, "isn't corrupted"),
        ("Kamasa's Orb of Sacrifice", CORRUPTED_RING, "no corruption enchantment"),
        (
            "Diluted Liquid Ire",
            item("Time-Lost Ruby", Rarity.RARE, "prefix"),
            "on Time",
        ),
        ("Diluted Liquid Ire", CRAFTED_JEWEL, "already has a crafted mod"),
        (
            "Liquid Despair",
            item("Sapphire", Rarity.RARE, "prefix", "prefix"),
            "no suffix that can be removed",
        ),
        ("Potent Liquid Contempt", CRAFTED_JEWEL, "already has a crafted mod"),
        ("Blazing Flux", with_mods(RARE_RING, [FIRE_RESISTANCE]), "no resistance"),
        (
            "Blazing Flux",
            with_mods(UNIQUE_RING, [ItemMod(game_data.mods()["ColdResist1"])]),
            "needs a magic or rare item",
        ),
        ("Gnawed Collarbone", RARE_RING, "only works up to item level 64"),
        ("Preserved Collarbone", DESECRATED_RING, "already has a desecrated mod"),
        ("Auric Gold", FRACTURED_RING, "items with a fractured mod"),
        ("Auric Gold", replace(RARE_RING, level=10), "needs an item level of 35"),
        ("Raw Bloodstone", MAGIC_JEWEL, "needs a rare item"),
        ("Bloodvial of Rithva", MAGIC_RING, "no suffix that can be removed"),
        ("Scroll of Wisdom", RARE_RING, "already identified"),
        ("Gemcutter's Prism", RARE_RING, "is for skill gems"),
        ("Essence of Insulation", RARE_RING, "needs a magic item"),
        ("Perfect Essence of the Mind", MAGIC_RING, "needs a rare item"),
        ("Perfect Essence of the Mind", CRAFTED_RING, "already has a crafted mod"),
        ("Essence of Insulation", RARE_JEWEL, "can't be used on Jewels"),
        (
            "Essence of Insulation",
            with_mods(MAGIC_RING, [FIRE_RESISTANCE]),
            "already has a mod like the one it adds",
        ),
        ("Omen of Amelioration", RARE_RING, "isn't for crafting"),
        ("Omen of Sinistral Exaltation", MAGIC_RING, "needs a rare item"),
        (
            "Omen of Sinistral Exaltation",
            item("Sapphire Ring", Rarity.RARE, "prefix", "prefix", "prefix"),
            "no room for another prefix",
        ),
        ("Omen of Dextral Annulment", MAGIC_RING, "no suffix that can be removed"),
        ("Omen of Chaotic Rarity", FULL_RING, "can't be used on Rings"),
        ("Omen of Light", FULL_RING, "no desecrated mod"),
        (
            "Omen of Catalysing Exaltation",
            item("Attuned Wand", Rarity.RARE, "prefix"),
            "can't be used on Wands",
        ),
        (
            "Omen of Homogenising Exaltation",
            item("Sapphire Ring", Rarity.RARE),
            "no mod whose type",
        ),
        ("Omen of Recombination", RARE_JEWEL, "Jewels can't be recombined"),
        ("Omen of Recombination", CORRUPTED_RING, "is corrupted"),
        ("Lesser Desert Rune", NORMAL_WAYSTONE, "can't be used on Waystones"),
        ("Lesser Desert Rune", NORMAL_RING, "can't be used on Rings"),
        ("Aldur's Legacy", NORMAL_RING, "can't be used on Rings"),
        (
            "Passion of Aldur",
            item("Attuned Wand", Rarity.UNIQUE),
            "can't be used on unique items",
        ),
        (
            "Passion of Aldur",
            replace(NORMAL_WAND, corrupted=True),
            "can't be used on corrupted or sanctified items",
        ),
    ],
)
def test_not_usable(name: str, used_on: Item, reason: str) -> None:
    said = obstacle(IDS[name], used_on)

    assert said is not None
    assert reason in said


def test_unknown_things_are_refused() -> None:
    with pytest.raises(KeyError):
        obstacle("Metadata/Items/Currency/Unknown", RARE_RING)


def test_usable_on_lists_everything_for_the_item() -> None:
    used = names(usable_on(MAGIC_RING))

    assert {
        "Regal Orb",
        "Essence of Insulation",
        "Omen of Sinistral Coronation",
    } <= used
    assert used.isdisjoint({"Exalted Orb", "Armourer's Scrap", "Gemcutter's Prism"})


def test_omens_are_found_by_what_they_change() -> None:
    of_exalted = {omen.name for omen in omens_for(IDS["Greater Exalted Orb"])}
    of_essence = {omen.name for omen in omens_for(IDS["Perfect Essence of the Mind"])}

    assert "Omen of Greater Exaltation" in of_exalted
    assert "Omen of Whittling" not in of_exalted
    assert of_essence == {
        "Omen of Sinistral Crystallisation",
        "Omen of Dextral Crystallisation",
    }
    assert omens_for(IDS["Essence of Insulation"]) == []


def test_every_action_has_a_rule() -> None:
    actions = {used.action for used in game_data.currency().values()}

    assert actions == {*RULES, *OTHER_USES, IDENTIFY}


def test_every_omen_has_a_rule() -> None:
    assert game_data.omens().keys() == {*OMEN_RULES, *OTHER_OMENS}


@pytest.mark.parametrize(
    ("crafted", "extra", "reason"),
    [
        (0, 0, None),
        (1, 0, "The item already has a crafted mod."),
        (1, 1, None),
        (2, 1, "The item already has 2 crafted mods."),
    ],
)
def test_a_rune_allows_another_crafted_mod(
    crafted: int, extra: int, reason: str | None
) -> None:
    mods = [
        replace(mod, crafted=index < crafted)
        for index, mod in enumerate(FULL_RING.mods)
    ]
    ring = replace(with_mods(FULL_RING, mods), extra_crafted_mods=extra)

    assert obstacle(IDS["Perfect Essence of the Mind"], ring) == reason
