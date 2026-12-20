from pathlib import Path

import pytest
from poetk_craft_assist.crafts import Crafts, crafts_for
from poetk_craft_assist.item_text import CopiedItem, parse_item
from poetk_craft_assist.panel import NOTHING_WORKS, CraftView
from PySide6.QtWidgets import QTreeWidgetItem
from pytestqt.qtbot import QtBot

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
    view.show_item(copied, crafts_for(copied.item))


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
        (amulet("Rare"), "Room for a prefix and a suffix."),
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
