import pytest
from PySide6.QtCore import QModelIndex, Qt
from pytestqt.qtbot import QtBot

from poetk.widgets import GroupedComboBox


@pytest.fixture
def combo(qtbot: QtBot) -> GroupedComboBox:
    combo = GroupedComboBox()
    qtbot.addWidget(combo)
    combo.add_header("Act 1")
    combo.addItem("  The Riverbank", "G1_1")
    combo.add_header("Act 2")
    combo.addItem("  The Halani Gates", "G2_3a")
    combo.setCurrentIndex(combo.findData("G2_3a"))
    combo.show()
    combo.showPopup()
    return combo


def row(combo: GroupedComboBox, text: str) -> QModelIndex:
    return combo.model().index(combo.findText(text), 0)


def click(combo: GroupedComboBox, text: str, qtbot: QtBot) -> None:
    view = combo.view()
    position = view.visualRect(row(combo, text)).center()
    qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=position)


def test_headers_cant_be_chosen(combo: GroupedComboBox) -> None:
    flags = row(combo, "Act 1").flags()

    assert not flags & Qt.ItemFlag.ItemIsEnabled
    assert not flags & Qt.ItemFlag.ItemIsSelectable


def test_headers_are_bold(combo: GroupedComboBox) -> None:
    assert row(combo, "Act 1").data(Qt.ItemDataRole.FontRole).bold()
    assert row(combo, "  The Riverbank").data(Qt.ItemDataRole.FontRole) is None


def test_clicking_a_header_keeps_the_list_open(
    combo: GroupedComboBox, qtbot: QtBot
) -> None:
    click(combo, "Act 1", qtbot)

    assert combo.view().isVisible()
    assert combo.currentData() == "G2_3a"


def test_clicking_an_item_chooses_it(combo: GroupedComboBox, qtbot: QtBot) -> None:
    click(combo, "  The Riverbank", qtbot)

    assert not combo.view().isVisible()
    assert combo.currentData() == "G1_1"
