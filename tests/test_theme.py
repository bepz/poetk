import weakref
from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import QObject, QRect, QSize
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QStyle, QStyleOptionButton
from pytestqt.qtbot import QtBot

from poetk import theme

AZURE = theme.THEMES[theme.ThemeName.AZURE]


@pytest.fixture
def label(qtbot: QtBot) -> QLabel:
    label = QLabel()
    qtbot.addWidget(label)
    return label


def test_starts_with_the_default_theme() -> None:
    assert theme.current() == theme.DEFAULT_THEME == theme.THEMES[theme.ThemeName.GOLD]


def test_every_theme_has_a_look_of_its_own() -> None:
    accents = {colors.accent for colors in theme.THEMES.values()}

    assert len(accents) == len(theme.ThemeName)


def test_a_styled_widget_follows_the_theme(label: QLabel) -> None:
    theme.style(label, lambda colors: f"color: {colors.accent};")
    assert label.styleSheet() == f"color: {theme.DEFAULT_THEME.accent};"

    theme._set_current(AZURE)

    assert label.styleSheet() == f"color: {AZURE.accent};"


@pytest.mark.parametrize(
    ("style", "expected"),
    [
        (theme.style_heading, f"color: {AZURE.accent}; font-weight: bold;"),
        (theme.style_dim, f"color: {AZURE.dim};"),
    ],
)
def test_text_styles_take_the_themes_colors(
    label: QLabel, style: Callable[[QLabel], None], expected: str
) -> None:
    style(label)

    theme._set_current(AZURE)

    assert label.styleSheet() == expected


def test_a_widget_that_is_gone_isnt_followed_anymore(qtbot: QtBot) -> None:
    widget = QObject()
    themes: list[theme.Theme] = []
    theme.follow(widget, themes.append)

    with qtbot.waitSignal(widget.destroyed):
        widget.deleteLater()
    theme._set_current(AZURE)

    assert themes == [theme.DEFAULT_THEME]


class Recorder:
    def __init__(self) -> None:
        self.themes: list[theme.Theme] = []

    def record(self, colors: theme.Theme) -> None:
        self.themes.append(colors)


def test_following_doesnt_keep_a_methods_object_alive() -> None:
    widget = QObject()
    recorder = Recorder()
    theme.follow(widget, recorder.record)
    gone = weakref.ref(recorder)

    del recorder
    theme._set_current(AZURE)

    assert gone() is None


def test_choosing_the_current_theme_changes_nothing(qtbot: QtBot) -> None:
    widget = QObject()
    themes: list[theme.Theme] = []
    theme.follow(widget, themes.append)

    theme._set_current(theme.DEFAULT_THEME)

    assert themes == [theme.DEFAULT_THEME]


def test_translucent_colors_are_for_style_sheets() -> None:
    assert theme.translucent("#c8aa6e", 100) == "rgba(200, 170, 110, 100)"


def color_of(icon: QIcon, mode: QIcon.Mode = QIcon.Mode.Normal) -> QColor:
    return icon.pixmap(QSize(8, 8), mode).toImage().pixelColor(4, 4)


@pytest.fixture
def svg(tmp_path: Path) -> Path:
    """A square icon of `ICON_COLOR`, written in upper case."""
    path = tmp_path / "square.svg"
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8">'
        f'<rect width="8" height="8" fill="{theme.ICON_COLOR.upper()}"/></svg>',
        encoding="utf-8",
    )
    return path


def test_icons_take_the_themes_accent(qapp: object, svg: Path) -> None:
    icon = theme.icon(svg)
    assert color_of(icon).name() == theme.DEFAULT_THEME.accent

    theme._set_current(AZURE)

    assert color_of(icon).name() == AZURE.accent


def test_disabled_icons_are_faded(qapp: object, svg: Path) -> None:
    icon = theme.icon(svg)

    assert color_of(icon, QIcon.Mode.Disabled).alpha() < 255


def test_other_images_show_as_they_are(qapp: object, tmp_path: Path) -> None:
    path = tmp_path / "red.png"
    pixmap = QPixmap(8, 8)
    pixmap.fill(QColor("#ff0000"))
    pixmap.save(str(path))

    theme._set_current(AZURE)

    assert color_of(theme.icon(path)).name() == "#ff0000"


ENABLED = QStyle.StateFlag.State_Enabled
CHECKED = QStyle.StateFlag.State_On
UNCHECKED = QStyle.StateFlag.State_Off


def checkbox(state: QStyle.StateFlag) -> QImage:
    """A checkbox as poetk's style draws it, 20 pixels wide."""
    theme._use_palette(theme.DEFAULT_THEME)
    option = QStyleOptionButton()
    option.rect = QRect(0, 0, 20, 20)
    option.state = state
    option.palette = QApplication.palette()
    image = QImage(20, 20, QImage.Format.Format_ARGB32)
    image.fill(QColor(0, 0, 0, 0))
    painter = QPainter(image)
    box = QStyle.PrimitiveElement.PE_IndicatorCheckBox
    theme._Style().drawPrimitive(box, option, painter)
    painter.end()
    return image


@pytest.mark.parametrize(
    ("state", "group", "role"),
    [
        (ENABLED | CHECKED, QPalette.ColorGroup.Normal, QPalette.ColorRole.Accent),
        (CHECKED, QPalette.ColorGroup.Disabled, QPalette.ColorRole.Accent),
        (ENABLED | UNCHECKED, QPalette.ColorGroup.Normal, QPalette.ColorRole.Base),
    ],
    ids=["checked", "checked but disabled", "unchecked"],
)
def test_checkboxes_are_filled_in_the_accent_while_checked(
    qapp: object,
    state: QStyle.StateFlag,
    group: QPalette.ColorGroup,
    role: QPalette.ColorRole,
) -> None:
    inside = checkbox(state).pixelColor(3, 10)

    assert inside.name() == QApplication.palette().color(group, role).name()
