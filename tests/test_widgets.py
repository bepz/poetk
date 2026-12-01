import pytest
from PySide6.QtCore import QModelIndex, Qt
from pytestqt.qtbot import QtBot

from poetk.widgets import GroupedComboBox, MarkdownView

WIDTH = 320
TWENTY_LINES = "\n".join(f"- Line {n}" for n in range(20))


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


class TestMarkdownView:
    def test_renders_markdown(self, qapp: object) -> None:
        view = MarkdownView(WIDTH)

        view.show_markdown("**Beira**: +10% *cold* res")

        assert view.text() == "Beira: +10% cold res"

    def test_plain_text_keeps_markdown_characters(self, qapp: object) -> None:
        view = MarkdownView(WIDTH)

        view.show_text("Can't read my_route*.json")

        assert view.text() == "Can't read my_route*.json"

    def test_is_as_tall_as_its_text(self, qapp: object) -> None:
        view = MarkdownView(WIDTH)
        view.show_markdown("One line")
        one_line = view.height()

        view.show_markdown("- One\n- Two\n- Three")

        assert view.height() > one_line

    def test_wraps_at_its_width(self, qapp: object) -> None:
        view = MarkdownView(WIDTH)

        view.show_markdown("A long line that wraps " * 20)

        assert view.width() == WIDTH
        assert view.document().textWidth() == WIDTH

    def test_taller_text_scrolls(self, qtbot: QtBot) -> None:
        view = MarkdownView(WIDTH, max_height=50)
        qtbot.addWidget(view)

        view.show_markdown(TWENTY_LINES)
        view.show()

        assert view.height() == 50
        qtbot.waitUntil(lambda: view.verticalScrollBar().maximum() > 0)

    def test_max_height_can_change(self, qapp: object) -> None:
        view = MarkdownView(WIDTH, max_height=50)
        view.show_markdown(TWENTY_LINES)

        view.set_max_height(None)

        assert view.height() > 50
