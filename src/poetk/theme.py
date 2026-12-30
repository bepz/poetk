"""The overlay's look, for tools whose widgets should match it.

The user picks a theme in poetk's options, and it applies right away. The
overlay's style already applies to the widgets on a panel and follows the
theme. For what it can't know, like a label that should look like a
heading, use these functions, which follow the theme too::

    heading = QLabel("Act 1")
    theme.style_heading(heading)

Draw icons in `ICON_COLOR` and load them with `icon`, so that they take the
color of the theme.
"""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from functools import partial
from inspect import ismethod
from itertools import count
from pathlib import Path
from types import MappingProxyType
from typing import Any, override
from weakref import WeakMethod, ref

from PySide6.QtCore import (
    QByteArray,
    QObject,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QGuiApplication,
    QIcon,
    QIconEngine,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QLineEdit,
    QProxyStyle,
    QStyle,
    QStyleOption,
    QStyleOptionComplex,
    QStyleOptionMenuItem,
    QStyleOptionSpinBox,
    QToolButton,
    QWidget,
)

__all__ = [
    "ICON_BUTTON_WIDTH",
    "ICON_COLOR",
    "ICON_SIZE",
    "MIN_TEXT_HEIGHT",
    "MIN_TEXT_WIDTH",
    "Theme",
    "current",
    "follow",
    "icon",
    "style",
    "style_dim",
    "style_heading",
    "translucent",
]
"""What tools use. The themes to choose from are for poetk's options."""

ICON_SIZE = QSize(18, 18)
"""The size of icons on buttons."""

ICON_BUTTON_WIDTH = 30
"""The width of a button that only shows an icon."""

MIN_TEXT_WIDTH = 120
MIN_TEXT_HEIGHT = 60
"""How small a text box can get, e.g. in a panel the user made small. Text
that doesn't fit scrolls."""

ICON_COLOR = "#c8aa6e"
"""The color to draw SVG icons in: `icon` shows it in the theme's accent."""

_DISABLED_ICON_OPACITY = 0.4


@dataclass(frozen=True)
class Theme:
    """The colors of one look of the overlay, each as ``#rrggbb``."""

    accent: str
    """Titles, headings, borders, buttons and icons."""

    text: str
    """Text."""

    dim: str
    """Text that is less important, like a hint."""

    background: str
    """Behind panels and menus, which show it a little transparent."""

    error: str
    """Text that says something went wrong."""


class ThemeName(StrEnum):
    """The themes the user can choose from, see `THEMES`."""

    GOLD = "gold"
    CRIMSON = "crimson"
    AZURE = "azure"
    JADE = "jade"
    ASH = "ash"


THEMES: Mapping[ThemeName, Theme] = MappingProxyType(
    {
        ThemeName.GOLD: Theme(
            accent="#c8aa6e",
            text="#eadfc8",
            dim="#ab9c7e",
            background="#17120c",
            error="#d9534f",
        ),
        ThemeName.CRIMSON: Theme(
            accent="#d0605a",
            text="#ece0de",
            dim="#a8948f",
            background="#181010",
            error="#e8a33d",
        ),
        ThemeName.AZURE: Theme(
            accent="#6fa8dc",
            text="#e1e8ef",
            dim="#8f9daa",
            background="#0f141a",
            error="#e06666",
        ),
        ThemeName.JADE: Theme(
            accent="#6cbf8e",
            text="#e0ebe4",
            dim="#8fa597",
            background="#0f1612",
            error="#e06666",
        ),
        ThemeName.ASH: Theme(
            accent="#c8c8c8",
            text="#ececec",
            dim="#9a9a9a",
            background="#141414",
            error="#e06666",
        ),
    }
)
"""The ready-made themes, by name."""

DEFAULT_THEME = THEMES[ThemeName.GOLD]
"""The theme poetk starts with, until the user chooses another."""


_current = DEFAULT_THEME

_followers: dict[int, Callable[[], Callable[[Theme], None] | None]] = {}
"""What `follow` calls when the theme changes, by a key of its own, each
behind a function that gives it, or `None` once a method's object is gone."""

_keys = count()


def current() -> Theme:
    """The theme the overlay shows now."""
    return _current


def _set_current(theme: Theme) -> None:
    """Show ``theme`` everywhere, right away, as the user chose in the options."""
    global _current
    if theme == _current:
        return
    _current = theme
    # First, as the style sheets the followers set fix the palette of their
    # widgets as it is then.
    _use_palette(theme)
    for follower in list(_followers.values()):
        apply = follower()
        if apply is not None:
            apply(theme)


def _use_in_qt() -> None:
    """Draw Qt's own controls in the current theme, whatever Windows' settings.

    Qt's Windows styles take the colors of Windows' light or dark mode and its
    accent color, and Windows 10 draws its own controls. Fusion draws them the
    same everywhere, in the colors of the palette.
    """
    QGuiApplication.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    # Setting a style resets the palette, and the font of lists and tables, so
    # both come after it.
    font = QApplication.font()
    QApplication.setStyle(_Style())
    QApplication.setFont(font)
    _use_palette(_current)


def _use_palette(theme: Theme) -> None:
    """Make the colors of ``theme`` those of Qt's controls, like sliders."""
    background = QColor(theme.background)
    window = background.lighter(140)
    field = background.lighter(180)
    disabled = QColor(theme.dim).darker(130)
    role = QPalette.ColorRole
    palette = QPalette()
    for color_role, color in {
        role.Window: window,
        role.WindowText: QColor(theme.text),
        role.Base: field,
        role.AlternateBase: window.lighter(115),
        role.Text: QColor(theme.text),
        role.Button: field,
        role.ButtonText: QColor(theme.text),
        role.BrightText: QColor(theme.text),
        role.PlaceholderText: QColor(theme.dim),
        role.ToolTipBase: background,
        role.ToolTipText: QColor(theme.text),
        role.Highlight: QColor(theme.accent),
        role.HighlightedText: background,
        role.Link: QColor(theme.accent),
        role.LinkVisited: QColor(theme.accent),
        role.Accent: QColor(theme.accent),
        role.Light: field.lighter(150),
        role.Midlight: field.lighter(120),
        role.Mid: field.darker(130),
        role.Dark: background,
        role.Shadow: QColor("#000000"),
    }.items():
        palette.setColor(color_role, color)
    for color_role in (role.WindowText, role.Text, role.ButtonText, role.Accent):
        palette.setColor(QPalette.ColorGroup.Disabled, color_role, disabled)
    QApplication.setPalette(palette)


_CLEAR_ICON = Path(__file__).parent / "icons" / "close.svg"

_STEP_BUTTON_WIDTH = 26
"""How wide the up and down buttons of number fields are, in pixels."""

_STEP_ARROWS = (
    QStyle.PrimitiveElement.PE_IndicatorSpinUp,
    QStyle.PrimitiveElement.PE_IndicatorSpinDown,
)


class _Style(QProxyStyle):
    """Fusion, with controls that fit the overlay.

    Checkboxes are filled in the accent while checked, number fields have
    small arrows, the button that clears a field is a plain cross, and lines
    between the items of a drop-down list or menu are in the accent.
    """

    def __init__(self) -> None:
        super().__init__("Fusion")

    @override
    def drawPrimitive(
        self,
        element: QStyle.PrimitiveElement,
        option: QStyleOption,
        painter: QPainter,
        widget: QWidget | None = None,
    ) -> None:
        if element is QStyle.PrimitiveElement.PE_IndicatorCheckBox:
            _draw_checkbox(option, painter)

        elif widget is not None and element in _STEP_ARROWS:
            # With a style sheet, Qt draws a number field from its parts.
            enabled = bool(option.state & QStyle.StateFlag.State_Enabled)
            _draw_step_button(
                painter, widget, up=element is _STEP_ARROWS[0], enabled=enabled
            )
        else:
            super().drawPrimitive(element, option, painter, widget)

    @override
    def drawControl(
        self,
        element: QStyle.ControlElement,
        option: QStyleOption,
        painter: QPainter,
        widget: QWidget | None = None,
    ) -> None:
        separator = QStyleOptionMenuItem.MenuItemType.Separator
        if (
            isinstance(option, QStyleOptionMenuItem)
            and option.menuItemType == separator
        ):
            _draw_separator(option, painter)
        else:
            super().drawControl(element, option, painter, widget)

    @override
    def drawComplexControl(
        self,
        control: QStyle.ComplexControl,
        option: QStyleOptionComplex,
        painter: QPainter,
        widget: QWidget | None = None,
    ) -> None:
        super().drawComplexControl(control, option, painter, widget)
        # Without a style sheet, Fusion draws a number field in one go.
        if isinstance(option, QStyleOptionSpinBox) and widget is not None:
            steps = option.stepEnabled
            step = QAbstractSpinBox.StepEnabledFlag
            up, down = step.StepUpEnabled in steps, step.StepDownEnabled in steps
            _draw_step_button(painter, widget, up=True, enabled=up)
            _draw_step_button(painter, widget, up=False, enabled=down)

    @override
    def subControlRect(
        self,
        control: QStyle.ComplexControl,
        option: QStyleOptionComplex,
        sub_control: QStyle.SubControl,
        widget: QWidget,
    ) -> QRect:
        rect = super().subControlRect(control, option, sub_control, widget)
        # Qt numbers the parts of each control from one, so they need both.
        number_field = control is QStyle.ComplexControl.CC_SpinBox
        up = sub_control == QStyle.SubControl.SC_SpinBoxUp
        if number_field and (up or sub_control == QStyle.SubControl.SC_SpinBoxDown):
            # Qt fills the buttons with the field's background, which makes a
            # translucent one darker there, so while painting they have no size.
            if widget.testAttribute(Qt.WidgetAttribute.WA_WState_InPaintEvent):
                return QRect()
            return _step_button(option.rect, up=up)
        if number_field and sub_control == QStyle.SubControl.SC_SpinBoxEditField:
            rect.setRight(_step_button(option.rect, up=True).left() - 1)
        return rect

    @override
    def standardIcon(
        self,
        standard_icon: QStyle.StandardPixmap,
        option: QStyleOption | None = None,
        widget: QWidget | None = None,
    ) -> QIcon:
        if standard_icon is QStyle.StandardPixmap.SP_LineEditClearButton:
            return icon(_CLEAR_ICON)
        return super().standardIcon(standard_icon, option, widget)

    @override
    def polish(self, target: Any) -> Any:
        # The buttons in a text field draw only their icon, unless told to
        # draw the background from the style sheet too, e.g. under the mouse.
        if isinstance(target, QToolButton) and isinstance(target.parent(), QLineEdit):
            target.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        return super().polish(target)


_SEPARATOR_ALPHA = 100
"""How strong lines between items are, like those around fields."""

_SEPARATOR_INSET = 4
"""Space between a line between items and the list's edges, in pixels."""


def _draw_separator(option: QStyleOption, painter: QPainter) -> None:
    """A thin line across the middle of a separator in a list or menu."""
    line = QColor(option.palette.color(QPalette.ColorRole.Accent))
    line.setAlpha(_SEPARATOR_ALPHA)
    rect = option.rect
    y = rect.center().y()
    painter.save()
    painter.setPen(line)
    painter.drawLine(
        rect.left() + _SEPARATOR_INSET, y, rect.right() - _SEPARATOR_INSET, y
    )
    painter.restore()


def _draw_checkbox(option: QStyleOption, painter: QPainter) -> None:
    """A diamond, filled in the accent while checked."""
    palette = option.palette
    enabled = bool(option.state & QStyle.StateFlag.State_Enabled)
    group = QPalette.ColorGroup.Normal if enabled else QPalette.ColorGroup.Disabled
    checked = bool(option.state & QStyle.StateFlag.State_On)
    box = QRectF(option.rect).adjusted(1.5, 1.5, -1.5, -1.5)
    diamond = QPainterPath(_at(box, 0.5, 0))
    for x, y in ((1, 0.5), (0.5, 1), (0, 0.5)):
        diamond.lineTo(_at(box, x, y))
    diamond.closeSubpath()
    accent = palette.color(group, QPalette.ColorRole.Accent)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(accent, 1))
    painter.setBrush(accent if checked else palette.color(QPalette.ColorRole.Base))
    painter.drawPath(diamond)
    painter.restore()


def _step_button(field: QRect, *, up: bool) -> QRect:
    """Where the up or down button of a number ``field`` is, inside its border."""
    inside = field.adjusted(1, 1, -1, -1)
    middle = inside.center().y()
    left = inside.right() - _STEP_BUTTON_WIDTH + 1
    if up:
        return QRect(QPoint(left, inside.top()), QPoint(inside.right(), middle))
    return QRect(QPoint(left, middle + 1), inside.bottomRight())


def _draw_step_button(
    painter: QPainter, field: QWidget, *, up: bool, enabled: bool
) -> None:
    """An arrow, in the accent and on a lighter background under the mouse.

    It is grayed out unless ``enabled``: the number can't go further that way.
    """
    button = _step_button(field.rect(), up=up)
    # Qt doesn't say which of the two buttons the mouse is over.
    mouse = field.mapFromGlobal(QCursor.pos())
    hovered = enabled and field.underMouse() and button.contains(mouse)
    if hovered:
        color = QColor(_current.accent)
    elif enabled:
        color = QColor(_current.dim)
    else:
        color = QColor(_current.dim).darker(200)
    painter.save()
    if hovered:
        background = QColor(_current.accent)
        background.setAlpha(60)
        painter.fillRect(button, background)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(color, 1.2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    center = QRectF(button).center()
    tip = -1.75 if up else 1.75
    arrow = QPainterPath(center + QPointF(-3.5, -tip))
    arrow.lineTo(center + QPointF(0, tip))
    arrow.lineTo(center + QPointF(3.5, -tip))
    painter.drawPath(arrow)
    painter.restore()


def _at(box: QRectF, x: float, y: float) -> QPointF:
    """The point at ``x`` and ``y`` of the way across ``box``."""
    return QPointF(box.left() + x * box.width(), box.top() + y * box.height())


def follow(widget: QObject, apply: Callable[[Theme], None]) -> None:
    """Call ``apply`` with the current theme now, and whenever it changes.

    It is called as long as ``widget`` exists, e.g. to color something that
    a style sheet can't reach. A method, like one of ``widget``'s, is held
    weakly, so that following the theme keeps nothing alive.
    """
    apply(_current)
    key = next(_keys)
    _followers[key] = WeakMethod(apply) if ismethod(apply) else lambda: apply
    # The dict's own method, as the module's name for it may be gone when
    # widgets go at exit. Qt passes the widget, which becomes pop's default.
    widget.destroyed.connect(partial(_followers.pop, key))


def style(widget: QWidget, style_sheet: Callable[[Theme], str]) -> None:
    """Give ``widget`` the style sheet made for the current theme, and keep it.

    ``style_sheet`` makes the style sheet for a theme, e.g.
    ``lambda theme: f"color: {theme.accent};"``.
    """
    styled = ref(widget)

    def restyle(theme: Theme) -> None:
        target = styled()
        # Qt keeps a widget's Python object while the widget exists, and its
        # follower goes with it.
        assert target is not None
        target.setStyleSheet(style_sheet(theme))

    follow(widget, restyle)


def style_heading(widget: QWidget) -> None:
    """Make ``widget``'s text look like a heading for what follows."""
    style(widget, lambda theme: f"color: {theme.accent}; font-weight: bold;")


def style_dim(widget: QWidget) -> None:
    """Make ``widget``'s text look less important, like a hint."""
    style(widget, lambda theme: f"color: {theme.dim};")


def translucent(color: str, alpha: int) -> str:
    """``color`` with ``alpha`` (0 to 255), for a style sheet: ``rgba(…)``."""
    rgb = QColor(color)
    return f"rgba({rgb.red()}, {rgb.green()}, {rgb.blue()}, {alpha})"


def _mix(color: str, other: str, amount: float) -> str:
    """``color`` with ``amount`` (0 to 1) of ``other`` mixed in, as ``#rrggbb``."""
    first, second = QColor(color), QColor(other)

    def channel(a: float, b: float) -> float:
        return a + (b - a) * amount

    return QColor.fromRgbF(
        channel(first.redF(), second.redF()),
        channel(first.greenF(), second.greenF()),
        channel(first.blueF(), second.blueF()),
    ).name()


def icon(path: Path) -> QIcon:
    """The image file at ``path`` as an icon in the theme's colors.

    In an SVG file, `ICON_COLOR` becomes the theme's accent, now and when
    the theme changes. Other images show as they are.
    """
    if path.suffix.lower() != ".svg":
        return QIcon(str(path))
    return QIcon(_ThemedIconEngine(path.read_text(encoding="utf-8")))


class _ThemedIconEngine(QIconEngine):
    """Draws an SVG with `ICON_COLOR` in the current theme's accent."""

    def __init__(self, svg: str) -> None:
        super().__init__()
        self._svg = svg
        self._renderers: dict[str, QSvgRenderer] = {}
        """The SVG made ready to draw, by accent: icons are drawn often."""

    def _renderer(self) -> QSvgRenderer:
        accent = _current.accent
        if accent not in self._renderers:
            svg = re.sub(re.escape(ICON_COLOR), accent, self._svg, flags=re.I)
            self._renderers[accent] = QSvgRenderer(QByteArray(svg.encode()))
        return self._renderers[accent]

    @override
    def paint(
        self, painter: QPainter, rect: QRect, mode: QIcon.Mode, state: QIcon.State
    ) -> None:
        painter.save()
        if mode is QIcon.Mode.Disabled:
            painter.setOpacity(_DISABLED_ICON_OPACITY)
        self._renderer().render(painter, QRectF(rect))
        painter.restore()

    @override
    def pixmap(self, size: QSize, mode: QIcon.Mode, state: QIcon.State) -> QPixmap:
        pixmap = QPixmap(size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        self.paint(painter, QRect(QPoint(), size), mode, state)
        painter.end()
        return pixmap

    @override
    def clone(self) -> QIconEngine:  # pragma: no cover - only for icons Qt changes
        return _ThemedIconEngine(self._svg)
