from pathlib import Path

from PySide6.QtCore import QSize
from PySide6.QtGui import QColor
from pytestqt.qtbot import QtBot

from poetk import theme
from poetk.app.icon_label import IconLabel

ICONS = Path(__file__).parents[2] / "src" / "poetk" / "icons"
CHEVRON = ICONS / "chevron-down.svg"


def colors(label: IconLabel) -> set[str]:
    """The colors of the pixels the icon covers fully."""
    image = label.pixmap().toImage()
    return {
        QColor(image.pixel(x, y)).name()
        for x in range(image.width())
        for y in range(image.height())
        if QColor.fromRgba(image.pixel(x, y)).alpha() == 255
    }


def test_shows_the_icon_in_the_themes_accent(qtbot: QtBot) -> None:
    label = IconLabel(CHEVRON)
    qtbot.addWidget(label)

    assert colors(label) == {theme.current().accent}


def test_follows_when_the_theme_changes(qtbot: QtBot) -> None:
    label = IconLabel(CHEVRON)
    qtbot.addWidget(label)
    azure = theme.THEMES[theme.ThemeName.AZURE]

    theme._set_current(azure)

    assert colors(label) == {azure.accent}


def test_shows_another_icon_when_given_one(qtbot: QtBot) -> None:
    label = IconLabel(CHEVRON)
    qtbot.addWidget(label)
    before = label.pixmap().toImage()

    label.icon = ICONS / "chevron-right.svg"

    assert label.icon == ICONS / "chevron-right.svg"
    assert label.pixmap().toImage() != before


def test_shows_nothing_without_an_icon(qtbot: QtBot) -> None:
    label = IconLabel(CHEVRON)
    qtbot.addWidget(label)

    label.icon = None

    assert label.pixmap().isNull()


def test_has_the_size_it_is_given(qtbot: QtBot) -> None:
    label = IconLabel(CHEVRON, QSize(14, 14))
    qtbot.addWidget(label)

    assert label.pixmap().size() == QSize(14, 14)
