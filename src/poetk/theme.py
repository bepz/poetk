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
from typing import override
from weakref import WeakMethod, ref

from PySide6.QtCore import QByteArray, QObject, QPoint, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QIconEngine, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QWidget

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
            text="#e6e1d6",
            dim="#a09a8c",
            background="#141414",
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
    _use_accent(theme)
    for follower in list(_followers.values()):
        apply = follower()
        if apply is not None:
            apply(theme)


def _use_accent(theme: Theme) -> None:
    """Draw Qt's own controls, like sliders, in the accent of ``theme``.

    Without it they show the accent color the user chose in Windows.
    """
    palette = QApplication.palette()
    palette.setColor(QPalette.ColorRole.Accent, QColor(theme.accent))
    QApplication.setPalette(palette)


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
