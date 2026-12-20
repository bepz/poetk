from poetk_craft_assist.crafts import crafts_for

from poetk import League, game_data

REGAL_ORB = "Metadata/Items/Currency/CurrencyUpgradeMagicToRare"
RING = game_data.base_items()["Metadata/Items/Rings/FourRing1"]
MAGIC_RING = game_data.Item(base=RING, level=80, rarity=game_data.Rarity.MAGIC)


def regal_omens(league: str) -> set[str]:
    """The omens for a Regal Orb in ``league``, by name."""
    crafts = crafts_for(MAGIC_RING, League(id=league, name=league))
    (regal,) = (craft for craft in crafts.currency if craft.used.id == REGAL_ORB)
    return {omen.name for omen in regal.omens}


def test_omens_of_earlier_leagues_are_only_for_permanent_leagues() -> None:
    assert "Omen of Dextral Coronation" in regal_omens("Standard")
    assert "Omen of Dextral Coronation" not in regal_omens("New League")
