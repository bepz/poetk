from dataclasses import replace

import pytest
from poetk_craft_assist.certain_mods import MAKES_ROOM
from poetk_craft_assist.item_text import CopiedItem, CopiedMod, parse_item
from poetk_craft_assist.outcomes import ATLAS, outcomes_of, still_rolls
from poetk_craft_assist.own_mods import CORRUPTS, IMPLICITS, NOTHING_TO_ENHANCE
from poetk_craft_assist.results import (
    BORROWED,
    CREDITS,
    INCOMPLETE,
    NOTHING_FITS,
    NOTHING_TO_REMOVE,
    UNMEASURED,
    Family,
    Outcomes,
    OwnMod,
    format_chance,
)

from poetk import game_data

ARMOUR = '{ Prefix Modifier "Layered" (Tier: 6) }\n16(15-20)% increased Armour'
LIFE = '{ Prefix Modifier "Hale" (Tier: 9) }\n+15(10-19) to maximum Life'
FIRE = '{ Suffix Modifier "of the Whelpling" (Tier: 8) }\n+8(6-10)% to Fire Resistance'

COLD = '{ Suffix Modifier "of the Seal" }\n+8(6-10)% to Cold Resistance'
LIGHTNING = '{ Suffix Modifier "of the Cloud" }\n+8(6-10)% to Lightning Resistance'
SUFFIXES = (FIRE, COLD, LIGHTNING)


def amulet(rarity: str, *mods: str, level: int = 80) -> CopiedItem:
    head = f"Item Class: Amulets\nRarity: {rarity}\nGold Amulet"
    return parse_item("\n--------\n".join([head, f"Item Level: {level}", *mods]))


def use(name: str, copied: CopiedItem, *omens: str) -> Outcomes:
    """What the currency or essence called ``name`` can do, with ``omens``."""
    everything = (*game_data.currency().values(), *game_data.essences().values())
    used = next(used for used in everything if used.name == name)
    ids = {omen.name: omen.id for omen in game_data.omens().values()}
    outcomes = outcomes_of(used, copied, [ids[omen] for omen in omens])
    assert outcomes is not None
    return outcomes


def titles(outcomes: Outcomes) -> list[str]:
    return [group.title for group in outcomes.groups]


def added(outcomes: Outcomes) -> list[Family]:
    """The mods that the item can get."""
    return [
        result
        for group in outcomes.groups
        for result in group.results
        if isinstance(result, Family)
    ]


def own(outcomes: Outcomes) -> list[OwnMod]:
    """The mods of the item that something happens to."""
    return [
        result
        for group in outcomes.groups
        for result in group.results
        if isinstance(result, OwnMod)
    ]


def removed(outcomes: Outcomes) -> dict[str, float | None]:
    """The chance of each mod of the item to be removed, by the mod's name."""
    return {result.mod.mod.mod.name: result.chance for result in own(outcomes)}


def chances(outcomes: Outcomes) -> dict[str, float]:
    """The known chances of the mods that are added, by the type of the mod."""
    return {
        family.tiers[0].mod.type: family.chance
        for family in added(outcomes)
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
        ("Exalted Orb", amulet("Rare", FIRE), {"prefix", "suffix"}),
    ],
)
def test_adds_a_mod_where_there_is_room(
    name: str, copied: CopiedItem, kinds: set[str]
) -> None:
    outcomes = use(name, copied)

    assert titles(outcomes) == ["Adds one of"]
    assert {family.kind for family in added(outcomes)} == kinds


def test_mods_on_the_item_cant_be_added_again() -> None:
    assert "IncreasedLife" not in chances(use("Regal Orb", amulet("Magic", LIFE)))


def test_the_likeliest_is_first_and_unknown_ones_last() -> None:
    families = added(use("Exalted Orb", amulet("Rare")))

    found = [family.chance or 0 for family in families]
    assert found == sorted(found, reverse=True)
    assert families[-1].chance is None


def test_tiers_are_numbered_like_in_the_game() -> None:
    def life_tiers(name: str, level: int) -> list[int | None]:
        families = added(use(name, amulet("Rare", level=level)))
        return next(
            [tier.number for tier in family.tiers]
            for family in families
            if family.tiers[0].mod.type == "IncreasedLife"
        )

    assert life_tiers("Exalted Orb", 20) == [7, 8, 9]
    assert 9 not in life_tiers("Perfect Exalted Orb", 80)


def test_annulment_removes_each_mod_with_the_same_chance() -> None:
    fractured = FIRE.replace("{ ", "{ Fractured ")

    outcomes = use("Orb of Annulment", amulet("Rare", LIFE, ARMOUR, fractured))

    assert removed(outcomes) == {"Hale": 0.5, "Layered": 0.5}
    assert titles(outcomes) == ["Removes one of"]
    assert outcomes.notes == ()


def test_chaos_adds_a_mod_to_what_is_left() -> None:
    outcomes = use("Chaos Orb", amulet("Rare", LIFE, FIRE))

    assert titles(outcomes) == ["Removes one of", "Adds one of"]
    without_life = chances(use("Exalted Orb", amulet("Rare", FIRE)))
    found = chances(outcomes)
    # Life can only come back if it was what the orb removed.
    assert found["IncreasedLife"] == pytest.approx(without_life["IncreasedLife"] / 2)
    assert sum(found.values()) == pytest.approx(1)


@pytest.mark.parametrize(
    ("item_class", "base", "notes"),
    [
        ("Two Hand Swords", "Arming Longsword", (CREDITS, BORROWED, INCOMPLETE)),
        ("Amulets", "Gold Amulet", (CREDITS, INCOMPLETE)),
        ("Jewels", "Ruby", (UNMEASURED,)),
    ],
)
def test_notes_say_how_far_to_trust_the_chances(
    item_class: str, base: str, notes: tuple[str, ...]
) -> None:
    head = f"Item Class: {item_class}\nRarity: Rare\n{base}"

    outcomes = use("Exalted Orb", parse_item(f"{head}\n--------\nItem Level: 80"))

    assert outcomes.notes == notes


def test_essence_adds_its_mod_to_a_magic_item() -> None:
    outcomes = use("Lesser Essence of the Body", amulet("Magic", ARMOUR))

    assert titles(outcomes) == ["Adds"]
    assert chances(outcomes) == {"IncreasedLife": 1}
    assert outcomes.notes == ()


def test_essence_with_several_mods_adds_one_that_fits() -> None:
    strength = '{ Suffix Modifier "of the Brute" (Tier: 9) }\n+6(5-8) to Strength'

    outcomes = use("Essence of the Infinite", amulet("Magic", strength))

    types = {family.tiers[0].mod.type for family in added(outcomes)}
    assert types == {"Dexterity", "Intelligence"}
    assert chances(outcomes) == {}
    assert outcomes.notes == (UNMEASURED,)


def test_essence_for_all_armour_adds_the_mod_for_the_base() -> None:
    head = "Item Class: Body Armours\nRarity: Magic\nSleek Jacket"

    outcomes = use(
        "Essence of Enhancement", parse_item(f"{head}\n--------\nItem Level: 80")
    )

    (family,) = added(outcomes)
    assert "Evasion and Energy Shield" in family.tiers[0].mod.lines[0].text


def test_perfect_essence_replaces_a_mod() -> None:
    outcomes = use("Perfect Essence of the Infinite", amulet("Rare", LIFE, FIRE))

    assert removed(outcomes) == {"Hale": 0.5, "of the Whelpling": 0.5}
    assert {family.kind for family in added(outcomes)} == {"suffix"}
    assert outcomes.notes == (UNMEASURED,)


def test_perfect_essence_removes_what_is_in_the_way() -> None:
    full = amulet("Rare", LIFE, *SUFFIXES)

    outcomes = use("Perfect Essence of the Infinite", full)

    assert set(removed(outcomes)) == {"of the Whelpling", "of the Seal", "of the Cloud"}
    assert outcomes.notes == (UNMEASURED, MAKES_ROOM)


def test_certain_mod_of_a_perfect_essence_has_no_note() -> None:
    head = "Item Class: Body Armours\nRarity: Rare\nSleek Jacket\n--------"
    jacket = parse_item(f"{head}\nItem Level: 80\n--------\n{FIRE}")

    outcomes = use("Perfect Essence of the Body", jacket)

    assert titles(outcomes) == ["Removes one of", "Adds"]
    assert list(chances(outcomes).values()) == [1]
    assert outcomes.notes == ()


def test_essence_of_the_breach_works_on_a_fractured_item() -> None:
    before = """\
Item Class: Rings
Rarity: Rare
Pandemonium Twirl
Amethyst Ring
--------
Requires: Level 20
--------
Item Level: 25
--------
{ Implicit Modifier — Chaos, Resistance }
+8(7-13)% to Chaos Resistance
--------
{ Fractured Prefix Modifier "Precise" (Tier: 8) — Attack }
+26(11-32) to Accuracy Rating
{ Prefix Modifier "Hale" (Tier: 8) — Life }
+15(10-19) to maximum Life
{ Prefix Modifier "Magpie's" (Tier: 3) }
9(8-11)% increased Rarity of Items found
{ Suffix Modifier "of the Mongoose" (Tier: 8) — Attribute }
+7(5-8) to Dexterity
{ Suffix Modifier "of the Wrestler" (Tier: 7) — Attribute }
+12(9-12) to Strength
--------
Fractured Item"""
    after = """\
Item Class: Rings
Rarity: Rare
Pandemonium Twirl
Amethyst Ring
--------
Requires: Level 28
--------
Item Level: 25
--------
{ Implicit Modifier — Chaos, Resistance }
+8(7-13)% to Chaos Resistance
--------
{ Fractured Prefix Modifier "Precise" (Tier: 8) — Attack }
+26(11-32) to Accuracy Rating
{ Fractured Crafted Prefix Modifier "Breachlord's" (Tier: 1) }
+20% to Maximum Quality — Unscalable Value
{ Prefix Modifier "Hale" (Tier: 8) — Life }
+15(10-19) to maximum Life
{ Suffix Modifier "of the Mongoose" (Tier: 8) — Attribute }
+7(5-8) to Dexterity
{ Suffix Modifier "of the Wrestler" (Tier: 7) — Attribute }
+12(9-12) to Strength
--------
Fractured Item"""
    copied, crafted = parse_item(before), parse_item(after)
    name = "Essence of the Breach"
    essence = next(used for used in game_data.essences().values() if used.name == name)

    outcomes = use(name, copied)

    assert game_data.obstacle(essence.id, copied.item) is None
    assert removed(outcomes) == {"Hale": 0.5, "Magpie's": 0.5}
    (family,) = added(outcomes)
    breachlords = game_data.ItemMod(family.tiers[0].mod, fractured=True, crafted=True)
    (magpies,) = set(copied.item.mods) - set(crafted.item.mods)
    assert magpies.mod.name == "Magpie's"
    assert set(crafted.item.mods) - set(copied.item.mods) == {breachlords}


def test_cant_tell_everything() -> None:
    mirror = next(
        used
        for used in game_data.currency().values()
        if used.name == "Mirror of Kalandra"
    )

    assert outcomes_of(mirror, amulet("Rare", LIFE)) is None


def test_omens_decide_which_side_gets_a_mod() -> None:
    rare = amulet("Rare", LIFE, FIRE)

    prefixes = use("Exalted Orb", rare, "Omen of Sinistral Exaltation")
    suffixes = use("Regal Orb", amulet("Magic", LIFE), "Omen of Dextral Coronation")

    assert {family.kind for family in added(prefixes)} == {"prefix"}
    assert sum(chances(prefixes).values()) == pytest.approx(1)
    assert {family.kind for family in added(suffixes)} == {"suffix"}


def test_homogenising_omen_adds_a_mod_with_the_same_tag() -> None:
    outcomes = use(
        "Exalted Orb", amulet("Rare", FIRE), "Omen of Homogenising Exaltation"
    )

    (fire,) = amulet("Rare", FIRE).item.mods
    for family in added(outcomes):
        assert set(family.tiers[0].mod.tags) & set(fire.mod.tags)
    assert "ColdResistance" in chances(outcomes)
    assert "IncreasedLife" not in chances(outcomes)


@pytest.mark.parametrize(
    ("name", "omen", "expected"),
    [
        ("Orb of Annulment", "Omen of Sinistral Annulment", {"Hale", "Layered"}),
        ("Orb of Annulment", "Omen of Dextral Annulment", {"of the Whelpling"}),
        ("Orb of Annulment", "Omen of Light", {"Layered"}),
        ("Chaos Orb", "Omen of Sinistral Erasure", {"Hale", "Layered"}),
        ("Chaos Orb", "Omen of Dextral Erasure", {"of the Whelpling"}),
        ("Chaos Orb", "Omen of Whittling", {"Hale", "of the Whelpling"}),
        (
            "Perfect Essence of the Infinite",
            "Omen of Sinistral Crystallisation",
            {"Hale", "Layered"},
        ),
    ],
)
def test_omens_decide_what_is_removed(name: str, omen: str, expected: set[str]) -> None:
    layered = ARMOUR.replace("{ ", "{ Desecrated ")

    outcomes = use(name, amulet("Rare", LIFE, layered, FIRE), omen)

    assert removed(outcomes) == dict.fromkeys(expected, 1 / len(expected))


def test_omens_work_together() -> None:
    outcomes = use(
        "Chaos Orb",
        amulet("Rare", LIFE, ARMOUR, FIRE),
        "Omen of Whittling",
        "Omen of Sinistral Erasure",
    )

    assert removed(outcomes) == {"Hale": 1}


def test_says_so_if_omens_leave_nothing() -> None:
    rare = amulet("Rare", LIFE)

    removal = use(
        "Orb of Annulment", rare, "Omen of Light", "Omen of Sinistral Annulment"
    )
    charm = '{ Suffix Modifier "of the Brute" (Tier: 9) }\n+6(5-8) to Strength'
    addition = use(
        "Exalted Orb",
        amulet("Rare", charm),
        "Omen of Homogenising Exaltation",
        "Omen of Sinistral Exaltation",
    )
    full = amulet("Rare", LIFE, *SUFFIXES)
    swap = use(
        "Perfect Essence of the Infinite", full, "Omen of Sinistral Crystallisation"
    )

    assert removal == Outcomes((), (NOTHING_TO_REMOVE,))
    assert addition == Outcomes((), (NOTHING_FITS,))
    assert swap == Outcomes((), (NOTHING_FITS,))


def expected_kinds(outcomes: Outcomes) -> dict[str, float]:
    """How many prefixes and suffixes the item gets on average."""
    counts = {"prefix": 0.0, "suffix": 0.0}
    for family in added(outcomes):
        counts[family.kind] += family.chance or 0
    return counts


def test_alchemy_replaces_everything_with_four_mods() -> None:
    outcomes = use("Orb of Alchemy", amulet("Magic", LIFE))

    assert titles(outcomes) == ["Removes", "Adds four of"]
    assert removed(outcomes) == {"Hale": 1}
    assert sum(chances(outcomes).values()) == pytest.approx(4)
    assert "IncreasedLife" in chances(outcomes)


@pytest.mark.parametrize(
    ("omen", "prefixes"),
    [("Omen of Sinistral Alchemy", 3), ("Omen of Dextral Alchemy", 1)],
)
def test_alchemy_omens_fill_a_side(omen: str, prefixes: int) -> None:
    outcomes = use("Orb of Alchemy", amulet("Normal"), omen)

    assert titles(outcomes) == ["Adds four of"]
    assert expected_kinds(outcomes) == pytest.approx(
        {"prefix": prefixes, "suffix": 4 - prefixes}
    )


def test_greater_omens_add_and_remove_two_mods() -> None:
    copied = amulet("Rare", LIFE, *SUFFIXES)

    addition = use("Exalted Orb", copied, "Omen of Greater Exaltation")
    removal = use("Orb of Annulment", copied, "Omen of Greater Annulment")

    assert titles(addition) == ["Adds two of"]
    assert expected_kinds(addition) == pytest.approx({"prefix": 2, "suffix": 0})
    assert titles(removal) == ["Removes two of"]
    assert set(removed(removal).values()) == {0.5}


def test_greater_omens_change_no_more_than_possible() -> None:
    addition = use(
        "Exalted Orb",
        amulet("Rare", FIRE, COLD),
        "Omen of Greater Exaltation",
        "Omen of Dextral Exaltation",
    )
    removal = use("Orb of Annulment", amulet("Rare", LIFE), "Omen of Greater Annulment")

    assert titles(addition) == ["Adds one of"]
    assert removed(removal) == {"Hale": 1}


ENCHANTMENT = "{ Corruption Enhancement }\n+13(10-15) to Strength"


def test_fracturing_orb_locks_one_of_the_mods() -> None:
    desecrated = ARMOUR.replace("{ ", "{ Desecrated ")

    outcomes = use("Fracturing Orb", amulet("Rare", LIFE, desecrated, *SUFFIXES))

    assert titles(outcomes) == ["Fractures one of"]
    assert removed(outcomes) == dict.fromkeys(
        ["Hale", "of the Whelpling", "of the Seal", "of the Cloud"], 0.25
    )


def test_divine_orb_rerolls_all_numbers_but_those_of_fractured_mods() -> None:
    fractured = FIRE.replace("{ ", "{ Fractured ")

    outcomes = use("Divine Orb", amulet("Rare", LIFE, ARMOUR, fractured))

    assert titles(outcomes) == ["Rerolls the numbers of"]
    assert removed(outcomes) == {"Hale": 1, "Layered": 1}
    assert outcomes.notes == (IMPLICITS,)


def test_mods_of_unique_items_arent_known() -> None:
    divine = game_data.currency()["Metadata/Items/Currency/CurrencyModValues"]

    assert outcomes_of(divine, amulet("Unique")) is None


def test_catalyst_strengthens_the_mods_of_its_type() -> None:
    copied = amulet("Rare", LIFE, FIRE)

    life = use("Flesh Catalyst", copied)
    mana = use("Neural Catalyst", copied)

    assert titles(life) == ["Strengthens"]
    assert removed(life) == {"Hale": 1}
    assert mana == Outcomes((), (NOTHING_TO_ENHANCE,))


def test_vaal_orb_can_add_an_enchantment() -> None:
    outcomes = use("Vaal Orb", amulet("Rare", LIFE))

    assert titles(outcomes) == ["Can add one of"]
    assert {family.kind for family in added(outcomes)} == {"corrupted"}
    assert chances(outcomes) == {}
    assert outcomes.notes == (CORRUPTS,)


def test_vaal_orb_is_unpredictable_without_enchantments() -> None:
    head = "Item Class: Waystones\nRarity: Normal\nWaystone (Tier 1)"
    vaal = game_data.currency()["Metadata/Items/Currency/CurrencyCorrupt"]

    assert outcomes_of(vaal, parse_item(f"{head}\n--------\nItem Level: 65")) is None


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Kamasa's Orb of Sacrifice", ["Upgrades one of", "Removes one of"]),
        ("Vaal Siphoner", ["Removes one of"]),
    ],
)
def test_some_currency_costs_a_corrupted_item_a_mod(
    name: str, expected: list[str]
) -> None:
    outcomes = use(name, amulet("Rare", ENCHANTMENT, LIFE, FIRE, "Corrupted"))

    assert titles(outcomes) == expected
    assert len(outcomes.groups[-1].results) == 2
    assert removed(outcomes)["Hale"] == 0.5


def ruby(*mods: str) -> CopiedItem:
    """A rare jewel with the mods that have the ids ``mods``."""
    base = game_data.base_items()["Metadata/Items/Jewels/JewelStr"]
    own = [CopiedMod(game_data.ItemMod(game_data.mods()[mod]), 1, "") for mod in mods]
    item = game_data.Item(
        base=base,
        level=80,
        rarity=game_data.Rarity.RARE,
        mods=tuple(mod.mod for mod in own),
    )
    return CopiedItem("Ruby", item, tuple(own))


def jewel_mods(kind: str, count: int) -> list[str]:
    """The ids of some mods that a jewel can have together."""
    by_type = {
        mod.groups: mod.id
        for mod in game_data.rollable_mods(ruby().item.base, 80)
        if mod.kind == kind
    }
    return list(by_type.values())[:count]


def test_emotion_replaces_a_mod_of_the_same_kind() -> None:
    copied = ruby(*jewel_mods("prefix", 2), *jewel_mods("suffix", 2))

    outcomes = use("Liquid Paranoia", copied)

    assert titles(outcomes) == ["Removes one of", "Adds"]
    assert [result.mod.mod.mod.kind for result in own(outcomes)] == ["prefix"] * 2
    (family,) = added(outcomes)
    assert (family.kind, family.chance) == ("prefix", 1)


def test_emotion_that_adds_either_kind_follows_the_removed_mod() -> None:
    copied = ruby(*jewel_mods("prefix", 2), *jewel_mods("suffix", 1))

    outcomes = use("Potent Liquid Contempt", copied)

    assert titles(outcomes) == ["Removes one of", "Adds one of"]
    assert expected_kinds(outcomes) == pytest.approx({"prefix": 2 / 3, "suffix": 1 / 3})


def test_flux_changes_one_of_the_resistances() -> None:
    copied = amulet("Rare", LIFE, *SUFFIXES)

    outcomes = use("Void Flux", copied)

    assert titles(outcomes) == ["Changes one of", "Into"]
    assert set(removed(outcomes)) == {"of the Whelpling", "of the Seal", "of the Cloud"}
    assert chances(outcomes) == pytest.approx({"ChaosResistance": 1})


def test_lists_what_can_still_roll_with_the_share_of_each_kind() -> None:
    outcomes = still_rolls(amulet("Rare", LIFE))

    assert outcomes is not None
    assert titles(outcomes) == ["Prefixes", "Suffixes"]
    assert "IncreasedLife" not in chances(outcomes)
    assert expected_kinds(outcomes) == pytest.approx({"prefix": 1, "suffix": 1})


@pytest.mark.parametrize(
    "copied", [amulet("Unique"), amulet("Rare", LIFE, "Corrupted")]
)
def test_nothing_rolls_on_items_that_cant_change(copied: CopiedItem) -> None:
    assert still_rolls(copied) is None


def test_nothing_rolls_on_bases_without_mods() -> None:
    copied = amulet("Normal")
    no_mods = copied.item.base.model_copy(update={"domain": "none"})

    item = replace(copied.item, base=no_mods)

    assert still_rolls(replace(copied, item=item)) is None


def test_says_that_tablets_need_a_passive_skill_for_some_currency() -> None:
    tablet = next(
        base for base in game_data.base_items().values() if base.domain == "tablet"
    )
    item = game_data.Item(base=tablet, level=80, rarity=game_data.Rarity.MAGIC)
    copied = CopiedItem(tablet.name, item, ())

    assert ATLAS in use("Regal Orb", copied).notes
    assert ATLAS not in use("Orb of Augmentation", copied).notes


@pytest.mark.parametrize(
    ("chance", "text"),
    [(0.0004, "<0.1%"), (0.1234, "12.3%"), (1, "100.0%")],
)
def test_formats_chances(chance: float, text: str) -> None:
    assert format_chance(chance) == text


@pytest.mark.parametrize(
    ("craft", "lost"),
    [
        ("Chaos Orb", {"Layered": 0.5, "of the Whelpling": 0.5}),
        ("Chilling Flux", {"of the Whelpling": 1}),
        ("Divine Orb", {}),
        ("Exalted Orb", {}),
    ],
)
def test_tells_which_mods_get_lost(craft: str, lost: dict[str, float]) -> None:
    losses = use(craft, amulet("Rare", ARMOUR, FIRE)).losses

    assert {mod.mod.mod.name: chance for mod, chance in losses.items()} == lost


def test_mod_below_a_mark_gets_lost() -> None:
    copied = amulet("Rare", ARMOUR, FIRE)
    gold = next(c for c in game_data.currency().values() if c.name == "Auric Gold")

    outcomes = outcomes_of(gold, copied, target=copied.mods[0])

    assert outcomes is not None
    assert outcomes.losses == {copied.mods[0]: 1}
