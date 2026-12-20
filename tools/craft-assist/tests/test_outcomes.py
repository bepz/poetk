import pytest
from poetk_craft_assist.item_text import CopiedItem, parse_item
from poetk_craft_assist.outcomes import Outcomes, outcomes_of

from poetk import game_data

ARMOUR = '{ Prefix Modifier "Layered" (Tier: 6) }\n16(15-20)% increased Armour'
LIFE = '{ Prefix Modifier "Hale" (Tier: 9) }\n+15(10-19) to maximum Life'
FIRE = '{ Suffix Modifier "of the Whelpling" (Tier: 8) }\n+8(6-10)% to Fire Resistance'


def amulet(rarity: str, *mods: str, level: int = 80) -> CopiedItem:
    head = f"Item Class: Amulets\nRarity: {rarity}\nGold Amulet"
    return parse_item("\n--------\n".join([head, f"Item Level: {level}", *mods]))


def use(name: str, copied: CopiedItem) -> Outcomes:
    """What the currency called ``name`` can do."""
    used = next(used for used in game_data.currency().values() if used.name == name)
    outcomes = outcomes_of(used, copied)
    assert outcomes is not None
    return outcomes


def chances(outcomes: Outcomes) -> dict[str, float]:
    """The known chances of the mods that are added, by the type of the mod."""
    return {
        family.tiers[0].mod.type: family.chance
        for family in outcomes.added
        if family.chance is not None
    }


def test_chance_is_the_share_of_the_weights() -> None:
    copied = amulet("Normal")
    weights = game_data.weights(copied.item.base)
    assert weights is not None
    total = life = 0
    for mod in game_data.rollable_mods(copied.item.base, 80):
        weight = weights.measured.get(mod.id, 0)
        total += weight
        life += weight if mod.type == "IncreasedLife" else 0

    found = chances(use("Orb of Transmutation", copied))

    assert found["IncreasedLife"] == pytest.approx(life / total)
    assert sum(found.values()) == pytest.approx(1)


@pytest.mark.parametrize(
    ("name", "copied", "kinds"),
    [
        ("Orb of Transmutation", amulet("Normal"), {"prefix", "suffix"}),
        ("Orb of Augmentation", amulet("Magic", LIFE), {"suffix"}),
        ("Regal Orb", amulet("Magic", LIFE), {"prefix", "suffix"}),
        ("Exalted Orb", amulet("Rare", LIFE), {"prefix", "suffix"}),
        ("Exalted Orb", amulet("Rare", FIRE), {"prefix", "suffix"}),
    ],
)
def test_adds_a_mod_where_there_is_room(
    name: str, copied: CopiedItem, kinds: set[str]
) -> None:
    outcomes = use(name, copied)

    assert {family.kind for family in outcomes.added} == kinds
    assert outcomes.removed == []


def test_mods_on_the_item_cant_be_added_again() -> None:
    assert "IncreasedLife" not in chances(use("Regal Orb", amulet("Magic", LIFE)))


def test_the_likeliest_is_first_and_unknown_ones_last() -> None:
    outcomes = use("Exalted Orb", amulet("Rare"))

    found = [family.chance or 0 for family in outcomes.added]
    assert found == sorted(found, reverse=True)
    assert outcomes.added[-1].chance is None
    assert outcomes.incomplete


def test_tiers_are_numbered_like_in_the_game() -> None:
    def life_tiers(name: str, level: int) -> list[int]:
        outcomes = use(name, amulet("Rare", level=level))
        return next(
            [tier.number for tier in family.tiers]
            for family in outcomes.added
            if family.tiers[0].mod.type == "IncreasedLife"
        )

    assert life_tiers("Exalted Orb", 20) == [7, 8, 9]
    assert max(life_tiers("Perfect Exalted Orb", 80)) < 9


def test_annulment_removes_each_mod_with_the_same_chance() -> None:
    fractured = FIRE.replace("{ ", "{ Fractured ")

    outcomes = use("Orb of Annulment", amulet("Rare", LIFE, ARMOUR, fractured))

    found = {removal.mod.mod.mod.name: removal.chance for removal in outcomes.removed}
    assert found == {"Hale": 0.5, "Layered": 0.5}
    assert outcomes.added == []
    assert not outcomes.incomplete


def test_chaos_adds_a_mod_to_what_is_left() -> None:
    outcomes = use("Chaos Orb", amulet("Rare", LIFE, FIRE))

    assert len(outcomes.removed) == 2
    without_life = chances(use("Exalted Orb", amulet("Rare", FIRE)))
    found = chances(outcomes)
    # Life can only come back if it was what the orb removed.
    assert found["IncreasedLife"] == pytest.approx(without_life["IncreasedLife"] / 2)
    assert sum(found.values()) == pytest.approx(1)


def test_says_if_the_chances_are_those_of_similar_items() -> None:
    def borrowed(item_class: str, base: str) -> bool:
        head = f"Item Class: {item_class}\nRarity: Rare\n{base}"
        copied = parse_item(f"{head}\n--------\nItem Level: 80")
        return use("Exalted Orb", copied).borrowed

    assert borrowed("Two Hand Swords", "Arming Longsword")
    assert not borrowed("Bows", "Chieftain Bow")
    assert not borrowed("Jewels", "Ruby")


def test_cant_tell_everything_yet() -> None:
    copied = amulet("Rare", LIFE)
    divine = next(
        used for used in game_data.currency().values() if used.name == "Divine Orb"
    )
    essence = next(iter(game_data.essences().values()))

    assert outcomes_of(divine, copied) is None
    assert outcomes_of(essence, copied) is None
