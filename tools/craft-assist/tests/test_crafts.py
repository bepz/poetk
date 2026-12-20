import pytest
from poetk_craft_assist.crafts import Category, category_of, crafts_for

from poetk import League, game_data

REGAL_ORB = "Metadata/Items/Currency/CurrencyUpgradeMagicToRare"
RING = game_data.base_items()["Metadata/Items/Rings/FourRing1"]
MAGIC_RING = game_data.Item(base=RING, level=80, rarity=game_data.Rarity.MAGIC)


def regal_omens(league: str) -> set[str]:
    """The omens for a Regal Orb in ``league``, by name."""
    crafts = crafts_for(MAGIC_RING, League(id=league, name=league))
    (regal,) = (
        craft for craft in crafts[Category.STANDARD] if craft.used.id == REGAL_ORB
    )
    return {omen.name for omen in regal.omens}


def test_omens_of_earlier_leagues_are_only_for_permanent_leagues() -> None:
    assert "Omen of Dextral Coronation" in regal_omens("Standard")
    assert "Omen of Dextral Coronation" not in regal_omens("New League")


@pytest.mark.parametrize(
    ("name", "category"),
    [
        ("Chaos Orb", Category.STANDARD),
        ("Mirror of Kalandra", Category.STANDARD),
        ("Preserved Rib", Category.ABYSS),
        ("Sovereign Iron", Category.MARKS),
        ("Bloodvial of Komaki", Category.MARKS),
        ("Flesh Catalyst", Category.OTHER),
        ("Liquid Paranoia", Category.OTHER),
        ("Void Flux", Category.OTHER),
        ("Vaal Siphoner", Category.OTHER),
        ("Essence of the Body", Category.ESSENCES),
        ("Runic Alloy", Category.ALLOYS),
    ],
)
def test_everything_has_its_category(name: str, category: Category) -> None:
    everything = (*game_data.currency().values(), *game_data.essences().values())
    (used,) = (used for used in everything if used.name == name)

    assert category_of(used) is category


def test_most_used_currency_comes_first() -> None:
    crafts = crafts_for(MAGIC_RING, League(id="New League", name="New League"))

    names = [craft.used.name for craft in crafts[Category.STANDARD]]
    assert names[0] == "Orb of Augmentation"
    assert names.index("Regal Orb") < names.index("Mirror of Kalandra")


def test_categories_without_anything_for_the_item_are_missing() -> None:
    crafts = crafts_for(MAGIC_RING, League(id="New League", name="New League"))

    assert Category.ESSENCES in crafts
    assert Category.ALLOYS not in crafts
