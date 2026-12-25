import pytest
from PySide6.QtCore import QModelIndex, QSize, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from pytestqt.qtbot import QtBot

from poetk import theme
from poetk.overlay._style import _panel_style
from poetk.theme import MIN_TEXT_HEIGHT, MIN_TEXT_WIDTH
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


def test_headers_take_the_themes_accent(combo: GroupedComboBox) -> None:
    azure = theme.THEMES[theme.ThemeName.AZURE]

    theme._set_current(azure)

    header = row(combo, "Act 1").data(Qt.ItemDataRole.ForegroundRole)
    assert header.color().name() == azure.accent
    assert row(combo, "  The Riverbank").data(Qt.ItemDataRole.ForegroundRole) is None


def accent_pixels(combo: GroupedComboBox, text: str) -> int:
    """How many pixels of the row ``text`` have exactly the theme's accent."""
    view = combo.view()
    image = view.viewport().grab(view.visualRect(row(combo, text))).toImage()
    accent = QColor(theme.current().accent).rgb()
    return sum(
        image.pixel(x, y) == accent
        for x in range(image.width())
        for y in range(image.height())
    )


def test_headers_show_in_the_accent_on_a_panel(combo: GroupedComboBox) -> None:
    combo.hidePopup()
    combo.setStyleSheet(_panel_style(theme.current()))
    # Antialiased text has colored edges on Linux, which could pass for gold.
    font = combo.view().font()
    font.setStyleStrategy(QFont.StyleStrategy.NoAntialias)
    combo.view().setFont(font)
    combo.showPopup()

    assert accent_pixels(combo, "Act 1") > 0
    assert accent_pixels(combo, "  The Riverbank") == 0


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

    @pytest.mark.parametrize(
        "markdown",
        ["- [ ] Get the gem\n- [x] Kill Beira", "1. Clearfell\n2. Mud Burrow"],
        ids=["checkboxes", "numbers"],
    )
    def test_list_markers_fit_beside_the_text(
        self, qapp: object, markdown: str
    ) -> None:
        view = MarkdownView(WIDTH)
        view.show_markdown(markdown)
        view.document().setTextWidth(WIDTH)  # As wide as a shown view.

        # Drawn further right, to see what would be cut off at the view's edge.
        offset = 40
        image = QImage(WIDTH + offset, 100, QImage.Format.Format_ARGB32)
        image.fill(QColor(0, 0, 0, 0))
        painter = QPainter(image)
        painter.translate(offset, 0)
        view.document().drawContents(painter)
        painter.end()

        inked = [
            x
            for x in range(image.width())
            if any(image.pixelColor(x, y).alpha() for y in range(image.height()))
        ]
        assert inked[0] >= offset

    def test_wants_to_be_as_tall_as_its_text(self, qapp: object) -> None:
        view = MarkdownView(WIDTH)
        view.show_markdown("One line")
        one_line = view.sizeHint()

        view.show_markdown("- One\n- Two\n- Three")

        assert view.sizeHint().width() == WIDTH
        assert view.sizeHint().height() > one_line.height()

    def test_text_wraps_at_the_preferred_width(self, qapp: object) -> None:
        view = MarkdownView(WIDTH)
        view.show_markdown("A line")
        one_line = view.sizeHint().height()

        view.show_markdown("A long line that wraps " * 20)

        assert view.sizeHint().height() > 3 * one_line

    def test_wants_at_most_its_max_height(self, qapp: object) -> None:
        view = MarkdownView(WIDTH, max_height=50)

        view.show_markdown(TWENTY_LINES)

        assert view.sizeHint().height() == 50

    def test_max_height_can_change(self, qapp: object) -> None:
        view = MarkdownView(WIDTH, max_height=50)
        view.show_markdown(TWENTY_LINES)

        view.max_height = None

        assert view.max_height is None
        assert view.sizeHint().height() > 50

    def test_can_shrink_to_a_small_box(self, qapp: object) -> None:
        view = MarkdownView(WIDTH)
        view.show_markdown(TWENTY_LINES)
        assert view.minimumSizeHint() == QSize(MIN_TEXT_WIDTH, MIN_TEXT_HEIGHT)

        view.show_markdown("One line")
        assert view.minimumSizeHint().height() < MIN_TEXT_HEIGHT

    def test_text_that_doesnt_fit_scrolls(self, qtbot: QtBot) -> None:
        view = MarkdownView(WIDTH)
        qtbot.addWidget(view)
        view.show_markdown(TWENTY_LINES)

        view.resize(WIDTH, 50)
        view.show()

        qtbot.waitUntil(lambda: view.verticalScrollBar().maximum() > 0)

    def test_short_text_doesnt_scroll(self, qtbot: QtBot) -> None:
        view = MarkdownView(WIDTH)
        qtbot.addWidget(view)
        view.show_markdown("- One\n- Two\n- Three")

        view.resize(view.sizeHint())
        view.show()
        qtbot.waitExposed(view)

        assert view.verticalScrollBar().maximum() == 0
