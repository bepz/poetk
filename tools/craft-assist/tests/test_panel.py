from pathlib import Path

import pytest
from poetk_craft_assist.crafts import Crafts, crafts_for
from poetk_craft_assist.item_text import CopiedItem, parse_item
from poetk_craft_assist.panel import (
    CHANCE_COLUMN,
    KIND_COLUMN,
    NOTHING_WORKS,
    ONLY_DESCRIBED,
    STILL_ROLLS,
    CraftView,
    format_chance,
)
from poetk_craft_assist.results import BORROWED, CREDITS, INCOMPLETE, UNMEASURED
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTreeWidgetItem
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


def rows(parent: QTreeWidgetItem) -> dict[str, QTreeWidgetItem]:
    """The rows below ``parent``, by their text."""
    children = [parent.child(row) for row in range(parent.childCount())]
    return {child.text(0): child for child in children if child is not None}


def groups(view: CraftView) -> dict[str, QTreeWidgetItem]:
    return rows(view.crafts.invisibleRootItem())


def test_shows_the_item(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED, name="Layered Distorted Amulet"))

    assert view.item.name.text() == "Layered Distorted Amulet"
    assert view.item.summary.text() == "Magic Distorted Amulet, item level 75"
    assert view.item.mods == [("Prefix T6", "16(15-20)% increased Armour")]


def test_shows_what_is_special_about_a_mod(view: CraftView) -> None:
    show(view, amulet("Rare", LIFE))

    assert view.item.mods == [("Fractured prefix T9", "+15(10-19) to maximum Life")]


def test_another_item_replaces_the_one_before(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED))

    show(view, amulet("Normal"))

    assert view.item.mods == []
    assert view.item.summary.text() == "Normal Distorted Amulet, item level 75"


@pytest.mark.parametrize(
    ("copied", "room"),
    [
        (amulet("Magic", LAYERED), "No room for more mods."),
        (amulet("Magic", LAYERED, "Gold Amulet"), "Room for a suffix."),
        (amulet("Rare"), "Room for 3 prefixes and 2 suffixes."),
        (amulet("Normal"), ""),
        (amulet("Rare", "--------\nUnidentified"), ""),
        (amulet("Rare", "--------\nCorrupted"), ""),
    ],
)
def test_says_which_mods_fit(view: CraftView, copied: CopiedItem, room: str) -> None:
    show(view, copied)

    assert view.item.room.text() == room
    assert view.item.room.isHidden() == (not room)


def test_summary_says_in_which_state_the_item_is(view: CraftView) -> None:
    show(view, amulet("Rare", "--------\nUnidentified\n--------\nCorrupted"))

    assert view.item.summary.text() == (
        "Rare Distorted Amulet, item level 75, unidentified, corrupted"
    )


def test_lists_what_works_on_the_item_in_groups(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED))

    currency, essences = groups(view).values()
    assert "Regal Orb" in rows(currency)
    assert "Orb of Augmentation" not in rows(currency)
    assert "Lesser Essence of the Body" in rows(essences)
    assert currency.text(0) == f"Currency ({currency.childCount()})"


def test_a_group_without_crafts_is_missing(view: CraftView) -> None:
    show(view, amulet("Normal"))

    (currency,) = groups(view).values()
    assert "Orb of Transmutation" in rows(currency)


def test_currency_has_its_omens_below(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED))

    currency = next(iter(groups(view).values()))
    regal = rows(currency)["Regal Orb"]
    assert not regal.isExpanded()
    assert "Omen of Dextral Coronation" in rows(regal)
    assert "rare" in regal.toolTip(0).lower()


def test_shows_pictures(view: CraftView, monkeypatch: pytest.MonkeyPatch) -> None:
    show(view, amulet("Normal"))
    (currency,) = groups(view).values()
    assert not rows(currency)["Orb of Transmutation"].icon(0).isNull()

    def no_picture(item_id: str) -> Path | None:
        return None

    monkeypatch.setattr("poetk.game_data.picture", no_picture)
    show(view, amulet("Normal"))
    (currency,) = groups(view).values()
    assert rows(currency)["Orb of Transmutation"].icon(0).isNull()


def test_says_so_if_nothing_works(view: CraftView) -> None:
    view.show_item(amulet("Normal"), Crafts(currency=[], essences=[]))

    assert view.note.text() == NOTHING_WORKS
    assert not view.note.isHidden()
    assert view.crafts.isHidden()


def test_the_list_can_get_small(view: CraftView) -> None:
    size, least = view.crafts.sizeHint(), view.crafts.minimumSizeHint()

    assert least.width() < size.width()
    assert least.height() < size.height()


def click(view: CraftView, name: str) -> None:
    """Click the currency, essence or omen called ``name`` in the list."""
    everywhere = Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchRecursive
    row = view.crafts.findItems(name, everywhere)[0]
    view.crafts.itemClicked.emit(row, 0)


def outcome_groups(view: CraftView) -> dict[str, QTreeWidgetItem]:
    return rows(view.outcomes.list.invisibleRootItem())


def test_clicked_currency_shows_what_it_can_do(view: CraftView) -> None:
    show(view, amulet("Rare", LIFE.replace("Fractured ", "")))

    click(view, "Chaos Orb")

    assert view.crafts.isHidden()
    assert not view.outcomes.isHidden()
    assert view.outcomes.name.text() == "Chaos Orb"
    assert "random modifier" in view.outcomes.description.text()
    assert list(outcome_groups(view)) == ["Removes one of", "Adds one of"]


def test_lists_the_mods_with_their_tiers(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED, name="Gold Amulet"))

    click(view, "Orb of Augmentation")

    (added,) = outcome_groups(view).values()
    fire = rows(added)["+#% to Fire Resistance"]
    assert fire.text(KIND_COLUMN) == "suffix"
    assert fire.text(CHANCE_COLUMN).endswith("%")
    assert not fire.isExpanded()
    tiers = [tier.text(KIND_COLUMN) for tier in rows(fire).values()]
    assert tiers == ["T2", "T3", "T4", "T5", "T6", "T7", "T8"]


def test_mod_with_one_tier_shows_its_numbers(view: CraftView) -> None:
    show(view, amulet("Rare", LIFE.replace("Fractured ", "")))

    click(view, "Orb of Annulment")

    (removed,) = outcome_groups(view).values()
    life = rows(removed)["+15(10-19) to maximum Life"]
    assert life.text(CHANCE_COLUMN) == "100.0%"
    assert life.childCount() == 0
    assert view.outcomes.note.isHidden()


def test_unknown_chances_show_only_among_known_ones(view: CraftView) -> None:
    def shown_chances() -> set[str]:
        (added,) = outcome_groups(view).values()
        return {row.text(CHANCE_COLUMN) for row in rows(added).values()}

    show(view, parse_item(JEWEL))
    click(view, "Exalted Orb")
    assert shown_chances() == {""}

    show(view, amulet("Rare"))
    click(view, "Exalted Orb")
    assert "?" in shown_chances()


def test_mod_that_only_currency_adds_has_no_tier_number(view: CraftView) -> None:
    show(view, amulet("Rare", LIFE.replace("Fractured ", "")))

    click(view, "Perfect Essence of the Infinite")

    _, added = outcome_groups(view).values()
    assert "(7-10)% increased Strength" in rows(added)


def test_back_returns_to_the_list(view: CraftView) -> None:
    show(view, amulet("Normal"))
    click(view, "Orb of Transmutation")

    view.outcomes.back.click()

    assert view.outcomes.isHidden()
    assert not view.crafts.isHidden()


def test_another_item_returns_to_the_list(view: CraftView) -> None:
    show(view, amulet("Normal"))
    click(view, "Orb of Transmutation")

    show(view, amulet("Magic", LAYERED))

    assert view.outcomes.isHidden()
    assert not view.crafts.isHidden()


def test_says_so_if_the_outcomes_arent_known(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED))

    click(view, "Mirror of Kalandra")

    assert view.outcomes.note.text() == ONLY_DESCRIBED
    assert view.outcomes.list.isHidden()


def test_clicked_group_does_nothing(view: CraftView) -> None:
    show(view, amulet("Magic", LAYERED))

    view.crafts.itemClicked.emit(groups(view)["Essences and alloys (24)"], 0)

    assert view.outcomes.isHidden()


def kinds(view: CraftView) -> set[str]:
    """The kinds of mods that can be added."""
    added = outcome_groups(view)["Adds one of"]
    return {row.text(KIND_COLUMN) for row in rows(added).values()}


def test_clicked_omen_shows_what_it_changes(view: CraftView) -> None:
    show(view, amulet("Rare"))

    click(view, "Omen of Dextral Exaltation")

    assert view.outcomes.name.text() == "Exalted Orb"
    ticked = [box.text() for box in view.outcomes.omens.values() if box.isChecked()]
    assert ticked == ["Omen of Dextral Exaltation"]
    assert kinds(view) == {"suffix"}


def test_ticked_omens_change_the_outcomes(view: CraftView) -> None:
    show(view, amulet("Rare", LIFE))
    click(view, "Exalted Orb")
    boxes = {box.text(): box for box in view.outcomes.omens.values()}
    prefixes = boxes["Omen of Sinistral Exaltation"]
    suffixes = boxes["Omen of Dextral Exaltation"]
    same_type = boxes["Omen of Homogenising Exaltation"]
    assert kinds(view) == {"prefix", "suffix"}

    same_type.click()
    prefixes.click()
    assert kinds(view) == {"prefix"}

    suffixes.click()
    assert kinds(view) == {"suffix"}
    assert not prefixes.isChecked()
    assert same_type.isChecked()


def test_omens_of_another_currency_replace_those_before(view: CraftView) -> None:
    show(view, amulet("Rare", LIFE.replace("Fractured ", "")))
    click(view, "Exalted Orb")

    click(view, "Orb of Annulment")

    names = [box.text() for box in view.outcomes.omens.values()]
    assert names == ["Omen of Greater Annulment", "Omen of Sinistral Annulment"]


JEWEL = "Item Class: Jewels\nRarity: Rare\nRuby\n--------\nItem Level: 75\n"
SWORD = (
    "Item Class: Two Hand Swords\nRarity: Rare\nArming Longsword\n--------\n"
    "Item Level: 75\n"
)


@pytest.mark.parametrize(
    ("copied", "note"),
    [
        (parse_item(JEWEL), UNMEASURED),
        (amulet("Rare"), f"{CREDITS} {INCOMPLETE}"),
        (parse_item(SWORD), f"{CREDITS} {BORROWED} {INCOMPLETE}"),
    ],
)
def test_note_says_how_far_to_trust_the_chances(
    view: CraftView, copied: CopiedItem, note: str
) -> None:
    show(view, copied)

    click(view, "Exalted Orb")

    assert view.outcomes.note.text() == note


@pytest.mark.parametrize(
    ("chance", "text"),
    [(0.0004, "<0.1%"), (0.1234, "12.3%"), (1, "100.0%")],
)
def test_formats_chances(chance: float, text: str) -> None:
    assert format_chance(chance) == text


FIRE = """\
--------
{ Suffix Modifier "of the Whelpling" (Tier: 8) — Elemental, Fire, Resistance }
+8(6-10)% to Fire Resistance
"""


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


def test_shows_what_can_still_roll(view: CraftView) -> None:
    show(view, amulet("Rare", LAYERED))

    view.rolls.click()

    assert view.outcomes.name.text() == STILL_ROLLS
    assert list(outcome_groups(view)) == ["Prefixes", "Suffixes"]
    assert view.rolls.isHidden()
    assert view.crafts.isHidden()

    view.outcomes.back.click()
    assert not view.rolls.isHidden()
    assert not view.crafts.isHidden()


def test_items_that_cant_change_have_no_rolls(view: CraftView) -> None:
    show(view, amulet("Rare", "--------\nCorrupted"))

    assert view.rolls.isHidden()


def test_omens_and_choice_of_the_craft_before_are_gone(view: CraftView) -> None:
    show(view, amulet("Rare", LAYERED))
    click(view, "Auric Gold")
    view.outcomes.back.click()

    view.rolls.click()

    assert view.outcomes.target.isHidden()
    assert view.outcomes.omens == {}
