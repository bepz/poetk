from pathlib import Path

import pytest
from poetk_craft_assist.crafts import Category, crafts_for
from poetk_craft_assist.item_text import CopiedItem, parse_item
from poetk_craft_assist.outcome_list import OutcomeRow
from poetk_craft_assist.panel import (
    NOTHING_WORKS,
    PICK_ONE,
    STILL_ROLLS,
    CraftView,
)
from poetk_craft_assist.results import BORROWED, CREDITS, INCOMPLETE, UNMEASURED
from PySide6.QtWidgets import QToolButton
from pytestqt.qtbot import QtBot

from poetk import League

STANDARD = League(id="Standard", name="Standard")
HEAD = "Item Class: Amulets\nRarity: {rarity}\n{name}\n--------\nItem Level: 75\n"
LAYERED = """\
--------
{ Prefix Modifier "Layered" (Tier: 6) — Armour }
16(15-20)% increased Armour
"""
LIFE = """\
--------
{ Fractured Prefix Modifier "Hale" (Tier: 9) — Life }
+15(10-19) to maximum Life
"""
FIRE = """\
--------
{ Suffix Modifier "of the Whelpling" (Tier: 8) — Elemental, Fire, Resistance }
+8(6-10)% to Fire Resistance
"""


def amulet(rarity: str, rest: str = "", name: str = "Distorted Amulet") -> CopiedItem:
    return parse_item(HEAD.format(rarity=rarity, name=name) + rest)


@pytest.fixture
def view(qtbot: QtBot) -> CraftView:
    view = CraftView()
    qtbot.addWidget(view)
    return view


def show(view: CraftView, copied: CopiedItem) -> None:
    """Show an item as in Standard, where every omen is available."""
    view.show_item(copied, crafts_for(copied.item, STANDARD))


def row_with(rows: list[OutcomeRow], text: str) -> OutcomeRow:
    """The one row of ``rows`` whose text has ``text`` in it."""
    (found,) = [row for row in rows if text in row.text]
    return found


def button(view: CraftView, name: str) -> QToolButton:
    """The button of the currency or essence called ``name``."""
    return next(b for b in view.crafts.buttons.values() if b.text() == name)


def crafts(view: CraftView) -> list[str]:
    """Everything that can be picked."""
    return [button.text() for button in view.crafts.buttons.values()]


def omen(view: CraftView, name: str) -> QToolButton:
    """The button of the omen called ``name``, without *Omen of*."""
    buttons = view.outcomes.omens.buttons.values()
    return next(b for b in buttons if b.text() == f"Omen of {name}")


def omens(view: CraftView) -> list[str]:
    return [button.text() for button in view.outcomes.omens.buttons.values()]


def test_shows_the_item(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED, name="Layered Distorted Amulet"))

    assert view.item.name.text() == "Layered Distorted Amulet"
    assert view.item.summary.text() == "Magic Distorted Amulet, item level 75"
    assert len(view.item.mods.rows) == 1


def test_another_item_replaces_the_one_before(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED))

    show(view, amulet("Normal"))

    assert view.item.mods.rows == []
    assert view.item.summary.text() == "Normal Distorted Amulet, item level 75"


def test_summary_says_in_which_state_the_item_is(view: CraftView) -> None:
    show(view, amulet("Rare", "--------\nUnidentified\n--------\nCorrupted"))

    assert view.item.summary.text() == (
        "Rare Distorted Amulet, item level 75, unidentified, corrupted"
    )


def test_offers_what_works_on_the_item(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED))

    assert "Regal Orb" in crafts(view)
    assert "Lesser Essence of the Body" in crafts(view)
    assert "Orb of Augmentation" not in crafts(view)


def test_tab_shows_only_its_currency(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED))
    regal = button(view, "Regal Orb")
    essence = button(view, "Lesser Essence of the Body")
    assert view.crafts.heading.text() == "Standard currency"
    assert regal.isVisibleTo(view)
    assert not essence.isVisibleTo(view)

    view.crafts.tabs[Category.ESSENCES].click()

    assert view.crafts.heading.text() == "Essences"
    assert not regal.isVisibleTo(view)
    assert essence.isVisibleTo(view)


def test_clicked_open_tab_stays_open(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED))

    view.crafts.tabs[Category.STANDARD].click()

    assert view.crafts.tabs[Category.STANDARD].isChecked()


def test_tabs_without_anything_for_the_item_are_disabled(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED))
    assert view.crafts.tabs[Category.ESSENCES].isEnabled()

    show(view, amulet("Normal"))
    assert not view.crafts.tabs[Category.ESSENCES].isEnabled()


def test_open_tab_stays_for_the_next_item_if_it_can(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED))
    view.crafts.tabs[Category.ESSENCES].click()

    show(view, amulet("Magic", LAYERED))
    assert view.crafts.category is Category.ESSENCES

    show(view, amulet("Normal"))
    assert view.crafts.category is Category.STANDARD


def test_pick_stays_when_another_tab_is_opened(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED))
    button(view, "Regal Orb").click()

    view.crafts.tabs[Category.ESSENCES].click()

    assert view.outcomes.name.text() == "Regal Orb"


def test_tooltip_has_the_name_and_the_description(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED))

    assert button(view, "Regal Orb").toolTip() == (
        "Regal Orb\nUpgrades a Magic item to a Rare item, adding 1 modifier"
    )


def test_tooltip_has_the_levels_of_the_currency(view: CraftView) -> None:
    low_level = HEAD.format(rarity="Rare", name="Distorted Amulet")
    show(view, parse_item(low_level.replace("75", "60") + FIRE))

    assert "level" not in button(view, "Chaos Orb").toolTip()
    greater = button(view, "Greater Chaos Orb").toolTip()
    assert greater.endswith("\nMinimum modifier level: 35")
    gnawed = button(view, "Gnawed Collarbone").toolTip()
    assert gnawed.endswith("\nMaximum item level: 64")


def test_shows_pictures(view: CraftView, monkeypatch: pytest.MonkeyPatch) -> None:
    show(view, amulet("Normal"))
    assert not button(view, "Orb of Transmutation").icon().isNull()

    def no_picture(item_id: str) -> Path | None:
        return None

    monkeypatch.setattr("poetk.game_data.picture", no_picture)
    show(view, amulet("Normal"))
    assert button(view, "Orb of Transmutation").icon().isNull()


def test_better_currency_is_marked(view: CraftView) -> None:
    show(view, amulet("Rare", FIRE))

    looks = [
        button(view, name).grab().toImage()
        for name in ("Chaos Orb", "Greater Chaos Orb", "Perfect Chaos Orb")
    ]

    assert looks[0] != looks[1]
    assert looks[1] != looks[2]


def test_says_so_if_nothing_works(view: CraftView) -> None:
    view.show_item(amulet("Normal"), {})

    assert view.note.text() == NOTHING_WORKS
    assert not view.note.isHidden()
    assert view.crafts.isHidden()


def test_the_list_can_get_small(view: CraftView) -> None:
    size, least = view.outcomes.list.sizeHint(), view.outcomes.list.minimumSizeHint()

    assert least.width() < size.width()
    assert least.height() < size.height()


def click(view: CraftView, name: str) -> None:
    """Click the currency or essence called ``name``."""
    button(view, name).click()


def outcome_groups(view: CraftView) -> dict[str, list[OutcomeRow]]:
    """The rows of each group of outcomes, by its title."""
    groups: dict[str, list[OutcomeRow]] = {}
    for section in view.outcomes.list.sections:
        groups.setdefault(section.title, []).extend(section.rows)
    return groups


def levels(view: CraftView) -> list[str]:
    """The last column of the item's mods."""
    return [row.value.text() for row in view.item.mods.rows]


def test_picked_currency_shows_what_it_can_do(view: CraftView) -> None:
    show(view, amulet("Rare", LIFE.replace("Fractured ", "")))

    click(view, "Chaos Orb")

    assert view.note.isHidden()
    assert view.outcomes.name.text() == "Chaos Orb"
    assert view.outcomes.description.isHidden()
    assert list(outcome_groups(view)) == ["Adds one of"]


def test_lists_the_mods_with_their_tiers(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED, name="Gold Amulet"))

    click(view, "Orb of Augmentation")

    (added,) = outcome_groups(view).values()
    fire = row_with(added, "to Fire Resistance")
    assert fire.tier.text() == "T2\N{EN DASH}8"
    assert fire.chance.text().endswith("%")
    assert not fire.expanded
    tiers = [tier.tier.text() for tier in fire.tier_rows]
    assert tiers == ["T2", "T3", "T4", "T5", "T6", "T7", "T8"]


def test_mod_with_one_tier_shows_its_numbers(view: CraftView) -> None:
    show(view, amulet("Rare", LIFE.replace("Fractured ", "")))

    click(view, "Divine Orb")

    (rerolled,) = outcome_groups(view).values()
    (life,) = rerolled
    assert life.text == "+15(10-19) to maximum Life"
    assert life.chance.text() == "100.0%"
    assert not life.expandable


def test_unknown_chances_show_only_among_known_ones(view: CraftView) -> None:
    def shown_chances() -> set[str]:
        (added,) = outcome_groups(view).values()
        return {row.chance.text() for row in added}

    show(view, parse_item(JEWEL))
    click(view, "Exalted Orb")
    assert shown_chances() == {""}

    show(view, amulet("Rare"))
    click(view, "Exalted Orb")
    assert "?" in shown_chances()


def test_mod_that_only_currency_adds_has_no_tier_number(view: CraftView) -> None:
    show(view, amulet("Rare", LIFE.replace("Fractured ", "")))

    click(view, "Perfect Essence of the Infinite")

    (added,) = outcome_groups(view).values()
    assert row_with(added, "(7-10)% increased Strength").tier.text() == ""


def test_only_one_is_picked(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED))

    click(view, "Regal Orb")
    click(view, "Lesser Essence of the Body")

    assert not button(view, "Regal Orb").isChecked()
    assert view.outcomes.name.text() == "Lesser Essence of the Body"


def test_without_a_pick_it_shows_what_can_still_roll(view: CraftView) -> None:
    show(view, amulet("Rare", LAYERED))
    assert view.note.text() == PICK_ONE
    assert view.outcomes.name.text() == STILL_ROLLS
    assert list(outcome_groups(view)) == ["Prefixes", "Suffixes"]

    click(view, "Exalted Orb")
    assert view.outcomes.name.text() == "Exalted Orb"

    click(view, "Exalted Orb")
    assert not view.note.isHidden()
    assert view.outcomes.name.text() == STILL_ROLLS
    assert view.outcomes.omens.isHidden()


def test_items_that_cant_change_have_no_rolls(view: CraftView) -> None:
    show(view, amulet("Rare", "--------\nCorrupted"))

    assert view.outcomes.isHidden()


def test_pick_and_omens_stay_for_the_same_item(view: CraftView) -> None:
    copied = amulet("Rare", LAYERED + FIRE)
    show(view, copied)
    click(view, "Chaos Orb")
    omen(view, "Whittling").click()

    show(view, copied)

    assert view.outcomes.name.text() == "Chaos Orb"
    assert view.outcomes.omens.heading.text() == "Omens: Whittling"
    assert levels(view) == ["16", "removed"]


def test_pick_that_isnt_available_anymore_is_gone(view: CraftView) -> None:
    copied = amulet("Magic", LAYERED)
    show(view, copied)
    click(view, "Regal Orb")

    view.show_item(copied, {})

    assert view.crafts.picked is None
    assert view.outcomes.name.text() == STILL_ROLLS


def test_pick_and_omens_are_gone_for_another_item(view: CraftView) -> None:
    show(view, amulet("Rare", LAYERED + FIRE))
    click(view, "Chaos Orb")
    omen(view, "Whittling").click()

    show(view, amulet("Rare", FIRE))

    assert view.crafts.picked is None
    assert view.outcomes.name.text() == STILL_ROLLS
    click(view, "Chaos Orb")
    assert view.outcomes.omens.heading.text() == "Omens"


def test_shows_the_games_text_if_the_outcomes_arent_known(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED))

    click(view, "Mirror of Kalandra")

    name, game_text = button(view, "Mirror of Kalandra").toolTip().split("\n", 1)
    assert view.outcomes.name.text() == name
    assert view.outcomes.note.text() == game_text
    assert view.outcomes.list.isHidden()


def kinds(view: CraftView) -> set[str]:
    """The kinds of mods that can be added."""
    sections = view.outcomes.list.sections
    return {section.kind for section in sections if section.title == "Adds one of"}


def test_picked_omens_change_the_outcomes(view: CraftView) -> None:
    show(view, amulet("Rare", LIFE))
    click(view, "Exalted Orb")
    assert kinds(view) == {"prefix", "suffix"}
    assert view.outcomes.omens.heading.text() == "Omens"

    omen(view, "Homogenising Exaltation").click()
    omen(view, "Sinistral Exaltation").click()

    assert kinds(view) == {"prefix"}
    assert view.outcomes.omens.heading.text() == (
        "Omens: Sinistral Exaltation, Homogenising Exaltation"
    )


def test_omens_that_dont_work_together_are_disabled(view: CraftView) -> None:
    show(view, amulet("Rare", LIFE))
    click(view, "Exalted Orb")
    suffixes = omen(view, "Dextral Exaltation")
    why = "Doesn't work together with the Omen of Sinistral Exaltation."

    omen(view, "Sinistral Exaltation").click()
    assert not suffixes.isEnabled()
    assert suffixes.toolTip().endswith(why)
    assert omen(view, "Greater Exaltation").isEnabled()

    omen(view, "Sinistral Exaltation").click()
    assert suffixes.isEnabled()
    assert why not in suffixes.toolTip()
    assert kinds(view) == {"prefix", "suffix"}


def test_omens_stay_picked_for_better_currency(view: CraftView) -> None:
    show(view, amulet("Rare", LAYERED + FIRE))
    click(view, "Chaos Orb")
    omen(view, "Whittling").click()
    omen(view, "Dextral Erasure").click()

    click(view, "Perfect Chaos Orb")

    assert view.outcomes.omens.heading.text() == "Omens: Whittling, Dextral Erasure"
    assert not omen(view, "Sinistral Erasure").isEnabled()
    assert levels(view) == ["16", "removed"]


def test_omens_of_another_currency_replace_those_before(view: CraftView) -> None:
    show(view, amulet("Rare", LIFE.replace("Fractured ", "")))
    click(view, "Exalted Orb")

    click(view, "Orb of Annulment")

    assert omens(view) == ["Omen of Greater Annulment", "Omen of Sinistral Annulment"]


JEWEL = "Item Class: Jewels\nRarity: Rare\nRuby\n--------\nItem Level: 75\n"
SWORD = (
    "Item Class: Two Hand Swords\nRarity: Rare\nArming Longsword\n--------\n"
    "Item Level: 75\n"
)


@pytest.mark.parametrize(
    ("copied", "about"),
    [
        (amulet("Rare"), f"{CREDITS} {INCOMPLETE}"),
        (parse_item(SWORD), f"{CREDITS} {BORROWED} {INCOMPLETE}"),
    ],
)
def test_tooltip_of_chances_says_how_far_to_trust_them(
    view: CraftView, copied: CopiedItem, about: str
) -> None:
    show(view, copied)

    click(view, "Exalted Orb")

    (added,) = outcome_groups(view).values()
    family = next(row for row in added if row.expandable)
    (best_tier, *_) = family.tier_rows
    assert family.chance.toolTip() == about
    assert best_tier.chance.toolTip() == about
    assert view.outcomes.note.isHidden()


def test_exact_chances_have_no_tooltip(view: CraftView) -> None:
    show(view, amulet("Rare", FIRE))

    click(view, "Divine Orb")

    (rerolled,) = outcome_groups(view).values()
    (fire,) = rerolled
    assert fire.chance.toolTip() == ""


def test_says_so_if_nobody_knows_the_chances(view: CraftView) -> None:
    show(view, parse_item(JEWEL))

    click(view, "Exalted Orb")

    assert view.outcomes.note.text() == UNMEASURED


def test_chosen_mod_decides_what_a_mark_does(view: CraftView) -> None:
    show(view, amulet("Rare", LAYERED + FIRE))

    click(view, "Auric Gold")
    target = view.outcomes.target
    texts = [target.itemText(index) for index in range(target.count())]
    assert texts == [
        "Prefix T6: 16(15-20)% increased Armour",
        "Suffix T8: +8(6-10)% to Fire Resistance",
    ]
    assert kinds(view) == {"prefix"}

    target.setCurrentIndex(1)
    target.activated.emit(1)
    assert kinds(view) == {"suffix"}


def test_other_currency_has_no_mod_to_choose(view: CraftView) -> None:
    show(view, amulet("Rare", LAYERED))

    click(view, "Exalted Orb")

    assert view.outcomes.target.isHidden()


def test_choice_of_the_craft_before_is_gone(view: CraftView) -> None:
    show(view, amulet("Rare", LAYERED))
    click(view, "Auric Gold")

    click(view, "Auric Gold")

    assert view.outcomes.target.isHidden()


def test_list_of_mods_shows_what_the_currency_removes(view: CraftView) -> None:
    show(view, amulet("Rare", LAYERED + FIRE))
    assert levels(view) == ["16", "1"]

    click(view, "Chaos Orb")
    assert levels(view) == ["50.0%", "50.0%"]

    omen(view, "Whittling").click()
    assert levels(view) == ["16", "removed"]

    click(view, "Chaos Orb")
    assert levels(view) == ["16", "1"]


def test_unpicked_currency_removes_nothing_from_a_corrupted_item(
    view: CraftView,
) -> None:
    show(view, amulet("Rare", FIRE + "--------\nCorrupted"))
    click(view, "Vaal Siphoner")
    assert levels(view) == ["removed"]

    click(view, "Vaal Siphoner")

    assert levels(view) == ["1"]


def test_currency_with_unknown_outcomes_removes_nothing(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED))

    click(view, "Mirror of Kalandra")

    assert levels(view) == ["16"]


def test_list_is_hidden_if_the_currency_only_removes_mods(view: CraftView) -> None:
    show(view, amulet("Rare", LAYERED))

    click(view, "Orb of Annulment")

    assert view.outcomes.list.isHidden()
    assert levels(view) == ["removed"]
