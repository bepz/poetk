import pytest

from poetk import game_data
from poetk.game_data import BaseItem, Language

EXALTED_ORB = "Metadata/Items/Currency/CurrencyAddModToRare"


def base(name: str) -> BaseItem:
    return next(base for base in game_data.base_items().values() if base.name == name)


def test_version_is_the_games() -> None:
    assert game_data.version()[0].isdigit()


def test_everything_is_found_by_its_id() -> None:
    for entries in (
        game_data.base_items(),
        game_data.mods(),
        game_data.essences(),
        game_data.currency(),
        game_data.omens(),
        game_data.augments(),
        game_data.traded_items(),
        game_data.stat_lines(),
        game_data.runeshapes(),
    ):
        assert entries
        assert all(entry.id == key for key, entry in entries.items())


def test_warping_runes_allow_mods_that_need_their_tag() -> None:
    (effect,) = game_data.augments()[
        "Metadata/Items/SoulCores/RuneWarpingDecayInfluence"
    ].effects
    allowing = {
        mod.name
        for mod in game_data.mods().values()
        if any(tag.tag in effect.item_tags and tag.allowed for tag in mod.spawn_tags)
    }

    assert effect.item_tags == ("decay",)
    assert allowing == {"Katla's", "of Decay"}


def test_mods_include_those_that_only_currency_adds() -> None:
    of_essences = {
        mod
        for essence in game_data.essences().values()
        for target in essence.targets
        for mod in target.mods
    }
    of_currency = {
        mod
        for used in game_data.currency().values()
        for mods in (used.adds or {}).values()
        for mod in mods
    }

    assert of_essences <= game_data.mods().keys()
    assert of_currency <= game_data.mods().keys()


def test_affix_limits_are_by_rarity() -> None:
    limits = game_data.affix_limits()

    assert (limits["Magic"].prefixes, limits["Magic"].suffixes) == (1, 1)
    assert (limits["Rare"].prefixes, limits["Rare"].suffixes) == (3, 3)


def test_item_classes_are_grouped() -> None:
    assert game_data.class_groups()["jewellery"] == {"Amulet", "Ring", "Belt"}
    assert "Ring" in game_data.recombinable_classes()


def test_skills_have_their_name() -> None:
    assert game_data.skills()["skill.spark"] == "Spark"


@pytest.mark.parametrize("language", Language)
def test_every_language_names_the_items_and_classes(language: Language) -> None:
    translation = game_data.translation(language)

    assert translation.items[EXALTED_ORB]
    classes = {base.item_class for base in game_data.base_items().values()}
    assert classes <= translation.item_classes.keys()


def test_translations_are_english_without_a_language() -> None:
    assert game_data.translation().items[EXALTED_ORB] == "Exalted Orb"


def test_omens_of_earlier_leagues_are_only_in_standard() -> None:
    omens = {
        omen.name: game_data.is_standard_only(omen.id)
        for omen in game_data.omens().values()
    }

    assert omens["Omen of Homogenising Exaltation"]
    assert not omens["Omen of Dextral Exaltation"]


def test_items_that_arent_traded_arent_only_in_standard() -> None:
    assert not game_data.is_standard_only("Metadata/Items/Rings/FourRing1")


def test_every_traded_item_has_a_picture() -> None:
    pictures = [game_data.picture(item) for item in game_data.traded_items()]

    assert all(picture is not None and picture.is_file() for picture in pictures)


def test_every_tablet_has_a_picture() -> None:
    tablets = [
        base.id for base in game_data.base_items().values() if base.domain == "tablet"
    ]
    pictures = [game_data.picture(tablet) for tablet in tablets]

    assert pictures
    assert all(picture is not None and picture.is_file() for picture in pictures)


def test_unique_items_have_a_picture_by_their_name() -> None:
    picture = game_data.unique_picture("Mageblood")

    assert picture is not None
    assert picture.is_file()


@pytest.mark.parametrize("name", ["Grand Spectrum", "Utility Belt"])
def test_names_of_several_or_no_unique_items_have_no_picture(name: str) -> None:
    assert game_data.unique_picture(name) is None


def test_other_items_have_no_picture() -> None:
    assert game_data.picture("Metadata/Items/Rings/FourRing1") is None


def test_runeshapes_list_their_runes_in_order_and_what_they_make() -> None:
    alchemy = game_data.runeshapes()["3SlotOrbofAlchemy1"]

    assert alchemy.runes == ("Adaptive", "Rebirth", "Prismatic")
    assert alchemy.reward is not None
    assert alchemy.reward.name == "Orb of Alchemy"
    assert alchemy.count == 1


def test_runeshapes_that_make_no_item_say_what_they_make() -> None:
    random = game_data.runeshapes()["5SlotAstackofrandomcurrency1"]

    assert random.reward is None
    assert random.description == "5x Random Currency"


def test_runeshapes_that_make_traded_items_make_no_gem_of_a_level() -> None:
    traded = game_data.traded_items()
    makes_traded = [
        shape
        for shape in game_data.runeshapes().values()
        if shape.reward is not None and shape.reward.id in traded
    ]

    assert makes_traded
    assert all(shape.gem_level is None for shape in makes_traded)


def test_every_rune_of_a_runeshape_has_a_picture_on_the_tile() -> None:
    pictures = game_data.runeshape_pictures()
    runes = {rune for shape in game_data.runeshapes().values() for rune in shape.runes}

    assert runes <= pictures.keys()
    assert all(picture.is_file() for picture in pictures.values())
    assert game_data.runeshape_tile().is_file()


def test_weights_are_for_the_kind_of_item() -> None:
    ring = game_data.weights(base("Sapphire Ring"))
    robe = game_data.weights(base("Tattered Robe"))

    assert ring is not None
    assert ring.measured
    assert robe is not None
    assert robe.tag == "int_armour"


def test_weights_are_unknown_for_jewels() -> None:
    assert game_data.weights(base("Ruby")) is None
