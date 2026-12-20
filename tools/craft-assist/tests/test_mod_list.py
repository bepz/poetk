from typing import Final

import pytest
from poetk_craft_assist.item_text import CopiedItem, parse_item
from poetk_craft_assist.mod_list import FREE, LEVEL, LOST, REMOVED, SAFE, ModList
from PySide6.QtGui import QTextDocumentFragment
from PySide6.QtWidgets import QLabel
from pytestqt.qtbot import QtBot

HEAD = "Item Class: Amulets\nRarity: {rarity}\n{name}\n--------\nItem Level: 75\n"
LIFE: Final = """\
--------
{ Fractured Prefix Modifier "Hale" (Tier: 9) — Life }
+15(10-19) to maximum Life
"""
ARMOUR: Final = """\
--------
{ Prefix Modifier "Layered" (Tier: 6) — Armour }
16(15-20)% increased Armour
"""
FIRE: Final = """\
--------
{ Suffix Modifier "of the Whelpling" (Tier: 8) — Elemental, Fire, Resistance }
+8(6-10)% to Fire Resistance
"""


def amulet(rarity: str, rest: str = "", name: str = "Gold Amulet") -> CopiedItem:
    return parse_item(HEAD.format(rarity=rarity, name=name) + rest)


@pytest.fixture
def mods(qtbot: QtBot) -> ModList:
    mods = ModList()
    qtbot.addWidget(mods)
    return mods


def plain(label: QLabel) -> str:
    """What the player reads."""
    return QTextDocumentFragment.fromHtml(label.text()).toPlainText()


def headings(mods: ModList) -> list[str]:
    return [heading.text() for heading in mods.headings]


def values(mods: ModList) -> list[str]:
    return [row.value.text() for row in mods.rows]


def test_shows_each_mod_with_its_tier_and_level(mods: ModList) -> None:
    mods.show_mods(amulet("Rare", ARMOUR + FIRE))

    assert [
        (row.tier.text(), plain(row.text), row.value.text()) for row in mods.rows
    ] == [
        ("T6", "16(15-20)% increased Armour", "16"),
        ("T8", "+8(6-10)% to Fire Resistance", "1"),
    ]
    assert mods.column == LEVEL


def test_special_mods_have_an_icon_and_a_color(mods: ModList) -> None:
    mods.show_mods(amulet("Rare", LIFE + FIRE))

    fractured, ordinary = mods.rows
    assert not fractured.mark.pixmap().isNull()
    assert ordinary.mark.pixmap().isNull()
    assert fractured.text.text().startswith('<span style="color: #f0a060">')
    assert fractured.text.toolTip() == "Hale\nFractured prefix T9\nModifier level: 1"


@pytest.mark.parametrize(
    ("copied", "titles", "free"),
    [
        (amulet("Rare", ARMOUR), ["Prefixes 1 of 3", "Suffixes 0 of 3"], 5),
        (amulet("Magic", ARMOUR), ["Prefixes 1 of 1", "Suffixes 0 of 1"], 1),
        (
            amulet("Magic", ARMOUR, "Distorted Amulet"),
            ["Prefixes 1 of 1", "Suffixes 0 of 0"],
            0,
        ),
        (amulet("Normal"), [], 0),
        (amulet("Rare", "--------\nUnidentified"), [], 0),
        (amulet("Rare", ARMOUR + "--------\nCorrupted"), ["Prefixes"], 0),
    ],
)
def test_shows_the_room_for_more_mods(
    mods: ModList, copied: CopiedItem, titles: list[str], free: int
) -> None:
    mods.show_mods(copied)

    assert headings(mods) == titles
    assert [label.text() for label in mods.free] == [FREE] * free


def test_the_next_item_replaces_the_one_before(mods: ModList) -> None:
    copied = amulet("Rare", ARMOUR)
    mods.show_mods(copied)
    mods.losses = dict.fromkeys(copied.mods, 1)

    mods.show_mods(amulet("Rare", FIRE))

    assert values(mods) == ["1"]
    assert mods.losses == {}


def test_certain_loss_is_crossed_out(mods: ModList) -> None:
    copied = amulet("Rare", ARMOUR + FIRE)
    mods.show_mods(copied)

    mods.losses = {copied.mods[1]: 1}

    kept, removed = mods.rows
    assert values(mods) == ["16", REMOVED]
    assert mods.column == LEVEL
    assert "<s>" in removed.text.text()
    assert "<s>" not in kept.text.text()


def test_possible_losses_show_their_chances(mods: ModList) -> None:
    copied = amulet("Rare", LIFE + ARMOUR + FIRE)
    mods.show_mods(copied)

    mods.losses = dict.fromkeys(copied.mods[1:], 0.5)

    assert values(mods) == [SAFE, "50.0%", "50.0%"]
    assert mods.column == LOST
    assert "<s>" not in mods.rows[1].text.text()


def test_enchantments_have_a_group_of_their_own(mods: ModList) -> None:
    jacket = (
        "Item Class: Body Armours\nRarity: Normal\nSleek Jacket\n--------\n"
        "Item Level: 80\n--------\n"
        "{ Corruption Enhancement — Evasion, Energy Shield }\n"
        "20(15-25)% increased Evasion and Energy Shield\n--------\nCorrupted"
    )

    mods.show_mods(parse_item(jacket))

    (row,) = mods.rows
    assert headings(mods) == ["Enchantments"]
    assert row.tier.text() == ""
    assert row.text.toolTip() == "Corrupted\nModifier level: 1"


def test_best_tier_stands_out(mods: ModList) -> None:
    mods.show_mods(amulet("Rare", ARMOUR.replace("Tier: 6", "Tier: 1") + FIRE))

    best, worse = mods.rows
    assert "bold" in best.tier.styleSheet()
    assert "bold" not in worse.tier.styleSheet()


def test_list_doesnt_grow_with_each_item(mods: ModList) -> None:
    mods.show_mods(amulet("Rare", ARMOUR))
    height = mods.sizeHint().height()

    for _ in range(5):
        mods.show_mods(amulet("Rare", ARMOUR))

    assert mods.sizeHint().height() == height
