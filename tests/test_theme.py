import weakref
from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import QObject, QPoint, QRect, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QIcon,
    QImage,
    QPainter,
    QPalette,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QLineEdit,
    QListWidget,
    QSpinBox,
    QStyle,
    QStyleOptionButton,
    QStyleOptionMenuItem,
    QToolButton,
    QWidget,
)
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
    inside = checkbox(state).pixelColor(10, 10)

    assert inside.name() == QApplication.palette().color(group, role).name()


def test_checkboxes_are_diamonds(qapp: object) -> None:
    box = checkbox(ENABLED | CHECKED)

    assert box.pixelColor(2, 2).alpha() == 0
    assert box.pixelColor(10, 3).alpha() == 255


def menu_item(kind: QStyleOptionMenuItem.MenuItemType) -> QImage:
    """An item of a menu or drop-down list as poetk's style draws it, 40 by 9."""
    theme._use_palette(theme.DEFAULT_THEME)
    option = QStyleOptionMenuItem()
    option.rect = QRect(0, 0, 40, 9)
    option.menuItemType = kind
    option.palette = QApplication.palette()
    image = QImage(40, 9, QImage.Format.Format_ARGB32)
    image.fill(QColor(0, 0, 0, 0))
    painter = QPainter(image)
    theme._Style().drawControl(QStyle.ControlElement.CE_MenuItem, option, painter)
    painter.end()
    return image


def test_lines_between_items_are_in_the_accent(qapp: object) -> None:
    separator = menu_item(QStyleOptionMenuItem.MenuItemType.Separator)

    line, accent = separator.pixelColor(20, 4), QColor(theme.DEFAULT_THEME.accent)
    assert 0 < line.alpha() < 255
    # Off by one, as the image keeps translucent colors less exactly.
    for channel in (QColor.red, QColor.green, QColor.blue):
        assert abs(channel(line) - channel(accent)) <= 1
    assert separator.pixelColor(20, 0).alpha() == 0
    assert separator.pixelColor(0, 4).alpha() == 0


def test_other_items_have_no_line(qapp: object) -> None:
    item = menu_item(QStyleOptionMenuItem.MenuItemType.Normal)

    assert item.pixelColor(20, 4).alpha() == 0


FIELD_STYLES = ["", "QSpinBox { background: #101010; border: 1px solid #202020; }"]
"""Qt draws a number field in another way once it has a style sheet."""


@pytest.fixture(params=FIELD_STYLES, ids=["plain", "with a style sheet"])
def number_field(request: pytest.FixtureRequest, qtbot: QtBot) -> QSpinBox:
    """A number field in poetk's style, at 5 of 0 to 10."""
    style = theme._Style()
    theme._use_palette(theme.DEFAULT_THEME)
    field = QSpinBox()
    style.setParent(field)
    field.setStyle(style)
    field.setStyleSheet(request.param)
    field.setRange(0, 10)
    field.setValue(5)
    field.resize(120, 30)
    qtbot.addWidget(field)
    # Away from the field, wherever the mouse is while the tests run.
    QCursor.setPos(field.mapToGlobal(QPoint(500, 500)))
    field.show()
    return field


def up_arrow(field: QSpinBox) -> QPoint:
    return QPoint(field.width() - 14, 8)


def down_arrow(field: QSpinBox) -> QPoint:
    return QPoint(field.width() - 14, field.height() - 8)


def colors_around(widget: QWidget, point: QPoint) -> set[str]:
    """The colors ``widget`` shows in a small square around ``point``."""
    image = widget.grab().toImage()
    ratio = image.devicePixelRatio()
    return {
        image.pixelColor(round(x * ratio), round(y * ratio)).name()
        for x in range(point.x() - 5, point.x() + 6)
        for y in range(point.y() - 5, point.y() + 6)
    }


def test_arrows_change_the_number(qtbot: QtBot, number_field: QSpinBox) -> None:
    left = Qt.MouseButton.LeftButton

    qtbot.mouseClick(number_field, left, pos=up_arrow(number_field))
    assert number_field.value() == 6

    qtbot.mouseClick(number_field, left, pos=down_arrow(number_field))
    assert number_field.value() == 5


def test_arrows_are_drawn_beside_the_number(number_field: QSpinBox) -> None:
    line = number_field.lineEdit()

    assert len(colors_around(number_field, up_arrow(number_field))) > 1
    assert len(colors_around(number_field, down_arrow(number_field))) > 1
    assert line.geometry().right() < up_arrow(number_field).x() - 5


def test_an_arrow_is_gray_where_the_number_ends(number_field: QSpinBox) -> None:
    up, down = up_arrow(number_field), down_arrow(number_field)
    up_before = colors_around(number_field, up)
    down_before = colors_around(number_field, down)

    number_field.setValue(0)

    assert colors_around(number_field, up) == up_before
    assert colors_around(number_field, down) != down_before


def test_only_the_arrow_under_the_mouse_lights_up(
    qtbot: QtBot, number_field: QSpinBox
) -> None:
    up, down = up_arrow(number_field), down_arrow(number_field)
    up_before = colors_around(number_field, up)
    down_before = colors_around(number_field, down)

    QCursor.setPos(number_field.mapToGlobal(up))
    qtbot.waitUntil(number_field.underMouse)

    assert colors_around(number_field, up) != up_before
    assert colors_around(number_field, down) == down_before


def test_translucent_fields_are_even_behind_the_arrows(
    qtbot: QtBot, number_field: QSpinBox
) -> None:
    number_field.setStyleSheet(
        "QSpinBox { background: rgba(0, 0, 0, 160); border: 1px solid black; }"
        "QLineEdit { background: transparent; }"
    )
    number_field.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    pixmap = QPixmap(number_field.size())
    pixmap.fill(Qt.GlobalColor.white)

    number_field.render(pixmap, renderFlags=QWidget.RenderFlag.DrawChildren)

    image = pixmap.toImage()
    middle = number_field.height() // 2
    behind_text = image.pixelColor(60, middle)
    behind_arrows = image.pixelColor(number_field.width() - 4, middle)
    assert behind_arrows == behind_text


def test_the_button_that_clears_a_field_is_poetks_cross(qtbot: QtBot) -> None:
    clear = QStyle.StandardPixmap.SP_LineEditClearButton

    icon = theme._Style().standardIcon(clear)

    cross = theme.icon(theme._CLEAR_ICON)
    size = QSize(16, 16)
    assert icon.pixmap(size).toImage() == cross.pixmap(size).toImage()


def test_buttons_in_a_field_show_the_background_of_a_style_sheet(
    qtbot: QtBot,
) -> None:
    field = QLineEdit("F2")
    qtbot.addWidget(field)
    style = theme._Style()
    style.setParent(field)
    field.setClearButtonEnabled(True)
    field.setStyleSheet("QToolButton { background: #ff0000; }")
    button = field.findChild(QToolButton)
    assert isinstance(button, QToolButton)
    button.setStyle(style)
    field.show()

    assert button.grab().toImage().pixelColor(1, 1).name() == "#ff0000"


def test_lists_keep_the_apps_font(
    qapp: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = QApplication.font()

    def set_style(style: QStyle) -> None:
        """What it does to the font on Windows, but not on the tests' platform."""
        font = QFont("Windows Font")
        QApplication.setFont(font, "QListWidget")  # ty: ignore[invalid-argument-type] - PySide's hint says bytes, but it takes str

    monkeypatch.setattr(QApplication, "setStyle", set_style)
    QApplication.setFont(QFont("App Font"))
    try:
        theme._use_in_qt()
        assert QApplication.font(QListWidget()).family() == "App Font"
    finally:
        QApplication.setFont(before)
