"""A radial menu: items in a ring around the mouse, chosen with a click.

A tool creates one with `ToolContext.add_radial_menu` and opens it, for
example from a hotkey::

    menu = self.context.add_radial_menu(
        [RadialItem("Town", value="town"), RadialItem("Hideout", value="hideout")],
        on_chosen=lambda item: self.travel(item.value),
    )
    self.context.add_hotkey("Ctrl+F3", menu.open)

The menu appears around the mouse cursor, above the game, also while the
overlay is passive. A click on an item chooses it; an item with sub-items
shows them instead, and the center then goes back. A click in the center or
outside the ring, Esc, or switching to another window closes the menu
without a choice. Afterwards, poetk gives the game the focus back. After a
choice, the mouse also goes back to where it was when the menu opened, so that
the tool can act on what the player pointed at, like an item in the game.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, override

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QGuiApplication,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QWidget

from poetk import theme

INNER_RADIUS = 44
"""The center, which goes back or closes the menu."""

OUTER_RADIUS = 150
"""The outer edge of the ring of items."""

ICON_SIZE = 28

CENTER = -1
"""What `item_at` returns for the center of the ring."""

_MARGIN = 6
_MAX_LABEL_WIDTH = 120
_CENTER_MARK_SIZE = 26
_SUBMENU_MARK = "\u203a"  # A single right-pointing angle: the item has sub-items.
_BACK_MARK = "\u2039"  # A single left-pointing angle: back to the items above.
_CLOSE_MARK = "\u00d7"  # A multiplication sign: close the menu.


def _translucent(color: str, alpha: int) -> QColor:
    translucent = QColor(color)
    translucent.setAlpha(alpha)
    return translucent


def _slice_pen() -> QPen:
    return QPen(_translucent(theme.current().accent, 140), 1)


def _slice_brush(hovered: bool) -> QBrush:
    colors = theme.current()
    if hovered:
        # Lit from the center outwards, towards the rim.
        light = QRadialGradient(QPointF(0, 0), OUTER_RADIUS)
        light.setColorAt(INNER_RADIUS / OUTER_RADIUS, _translucent(colors.accent, 40))
        light.setColorAt(1, _translucent(colors.accent, 120))
        return QBrush(light)
    return QBrush(_translucent(colors.background, 225))


def _medallion_brush(hovered: bool) -> QBrush:
    """The center's face, lit from above, and brighter under the mouse."""
    colors = theme.current()
    radius = INNER_RADIUS - 4
    face = QRadialGradient(QPointF(0, -radius / 3), radius * 1.2)
    face.setColorAt(
        0, QColor(theme._mix(colors.background, colors.accent, 0.4 if hovered else 0.2))
    )
    face.setColorAt(1, QColor(theme._mix(colors.background, "#000000", 0.35)))
    return QBrush(face)


@dataclass(frozen=True)
class RadialItem:
    """An item of a radial menu."""

    label: str
    """Shown in the item's slice of the ring."""

    icon: Path | None = None
    """An image file shown above the label, e.g. an SVG."""

    value: Any = None
    """Anything the tool wants back when the item is chosen."""

    enabled: bool = True
    """Disabled items are shown dimmed and can't be chosen."""

    items: Sequence[RadialItem] | Callable[[], Sequence[RadialItem]] = ()
    """Sub-items: choosing this item shows them in the ring instead.

    A function is called for them each time, so that items can also lead back
    to a ring the player came from.
    """


def item_at(x: float, y: float, count: int) -> int | None:
    """Which of ``count`` items lies at ``(x, y)`` from the center of the ring.

    The first item is at the top, the others follow clockwise.

    Returns:
        The item's index, `CENTER` for the center, or `None` outside the ring.
    """
    distance = math.hypot(x, y)
    if distance < INNER_RADIUS:
        return CENTER
    if distance > OUTER_RADIUS or count == 0:
        return None
    angle = math.degrees(math.atan2(x, -y)) % 360  # 0 at the top, clockwise.
    step = 360 / count
    return int((angle + step / 2) // step) % count


def item_center(index: int, count: int) -> tuple[float, float]:
    """Where in its slice item ``index`` of ``count`` shows, from the center.

    Returns:
        ``(x, y)``, with y growing downwards, as on the screen.
    """
    angle = math.radians(index * 360 / count)
    radius = (INNER_RADIUS + OUTER_RADIUS) / 2
    return (radius * math.sin(angle), -radius * math.cos(angle))


class RadialMenu:
    """A ring of items that opens around the mouse. See the module's docs."""

    def __init__(
        self,
        items: Sequence[RadialItem],
        on_chosen: Callable[[RadialItem], None],
        on_closed: Callable[[], None] = lambda: None,
    ) -> None:
        """Create a closed menu. Use `ToolContext.add_radial_menu` instead.

        Args:
            items: The items of the ring.
            on_chosen: Called with the item the player chose.
            on_closed: Called whenever the menu closes, before ``on_chosen``.
        """
        self._window = _RadialMenuWindow(on_chosen, on_closed)
        self.items = items

    @property
    def items(self) -> Sequence[RadialItem]:
        """The items of the ring. New ones show right away, also if it's open."""
        return self._items

    @items.setter
    def items(self, items: Sequence[RadialItem]) -> None:
        self._items = tuple(items)
        self._window.show_items(self._items)

    @property
    def is_open(self) -> bool:
        """Whether the menu shows."""
        return self._window.isVisible()

    def open(self, at: tuple[int, int] | None = None) -> None:
        """Open the menu around ``at``, ``(x, y)`` on the screen, or the mouse."""
        self._window.open(QCursor.pos() if at is None else QPoint(*at), self._items)

    def close(self) -> None:
        """Close the menu without a choice."""
        if self.is_open:
            self._window.cancel()

    def _delete(self) -> None:
        """Let go of the menu's window. `Overlay.remove_radial_menu` does this."""
        self._window.hide()
        self._window.deleteLater()


class _RadialMenuWindow(QWidget):
    """Draws the ring and handles the player's clicks and keys."""

    def __init__(
        self,
        on_chosen: Callable[[RadialItem], None],
        on_closed: Callable[[], None],
    ) -> None:
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        side = 2 * (OUTER_RADIUS + _MARGIN)
        self.setFixedSize(side, side)
        self._on_chosen = on_chosen
        self._on_closed = on_closed
        self._top: Sequence[RadialItem] = ()
        self._path: list[Sequence[RadialItem]] = []
        """The sub-items on the way to those that show, outermost first."""
        self.hovered: int | None = None
        self._mouse_before = QPoint()
        """Where the mouse was when the menu opened."""

    @property
    def shown(self) -> Sequence[RadialItem]:
        """The items in the ring right now."""
        return self._path[-1] if self._path else self._top

    @property
    def in_submenu(self) -> bool:
        """Whether the ring shows sub-items, so the center goes back."""
        return bool(self._path)

    def show_items(self, items: Sequence[RadialItem]) -> None:
        self._top = items
        self._path.clear()
        self.update()

    def open(self, at: QPoint, items: Sequence[RadialItem]) -> None:
        self.show_items(items)
        self.hovered = None
        self._mouse_before = QCursor.pos()
        self.move(self._keep_on_screen(at - self.rect().center()))
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()

    def cancel(self) -> None:
        self._close()

    def click(self, target: int | None) -> None:
        """Act on a click on ``target``, as `item_at` names it."""
        if target is None:
            self._close()
        elif target == CENTER:
            self._back()
        else:
            item = self.shown[target]
            if not item.enabled:
                return
            if item.items:
                items = item.items
                self._path.append(items if isinstance(items, Sequence) else items())
                self.hovered = None
                self.update()
            else:
                self._close()
                QCursor.setPos(self._mouse_before)
                self._on_chosen(item)

    def _back(self) -> None:
        if self._path:
            self._path.pop()
            self.hovered = None
            self.update()
        else:
            self._close()

    def _close(self) -> None:
        self.hide()
        self._on_closed()

    def _target(self, position: QPointF) -> int | None:
        center = QPointF(self.rect().center())
        offset = position - center
        return item_at(offset.x(), offset.y(), len(self.shown))

    def _keep_on_screen(self, top_left: QPoint) -> QPoint:
        screen = QGuiApplication.screenAt(top_left) or QGuiApplication.primaryScreen()
        area = screen.geometry()
        x = min(max(top_left.x(), area.left()), area.right() - self.width())
        y = min(max(top_left.y(), area.top()), area.bottom() - self.height())
        return QPoint(x, y)

    @override
    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        hovered = self._target(event.position())
        if hovered != self.hovered:
            self.hovered = hovered
            self.update()

    @override
    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() is Qt.MouseButton.LeftButton:
            self.click(self._target(event.position()))

    @override
    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._back()
        else:
            super().keyPressEvent(event)

    @override
    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        # The player switched to another window: the menu is in the way.
        switched = event.type() is QEvent.Type.ActivationChange
        if switched and self.isVisible() and not self.isActiveWindow():
            self._close()

    @override
    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(QPointF(self.rect().center()))
        items = self.shown
        for index, item in enumerate(items):
            self._paint_slice(painter, index, item, len(items))
        self._paint_rim(painter)
        self._paint_center(painter)
        painter.end()

    def _paint_slice(
        self, painter: QPainter, index: int, item: RadialItem, count: int
    ) -> None:
        step = 360 / count
        # Qt counts angles counterclockwise from 3 o'clock; items go clockwise
        # from 12 o'clock.
        start = 90 - index * step + step / 2
        outer = QRectF(-OUTER_RADIUS, -OUTER_RADIUS, 2 * OUTER_RADIUS, 2 * OUTER_RADIUS)
        inner = QRectF(-INNER_RADIUS, -INNER_RADIUS, 2 * INNER_RADIUS, 2 * INNER_RADIUS)
        path = QPainterPath()
        path.arcMoveTo(outer, start)
        path.arcTo(outer, start, -step)
        path.arcTo(inner, start - step, step)
        path.closeSubpath()
        painter.setPen(_slice_pen())
        painter.setBrush(_slice_brush(index == self.hovered and item.enabled))
        painter.drawPath(path)

        center_x, center_y = item_center(index, count)
        label = item.label + (f" {_SUBMENU_MARK}" if item.items else "")
        colors = theme.current()
        color = QColor(colors.text if item.enabled else colors.dim)
        if not item.enabled:
            color.setAlpha(140)
        text_top = center_y - 10
        if item.icon is not None:
            pixmap = theme.icon(item.icon).pixmap(QSize(ICON_SIZE, ICON_SIZE))
            if not item.enabled:
                painter.setOpacity(0.4)
            painter.drawPixmap(
                QPointF(center_x - ICON_SIZE / 2, center_y - ICON_SIZE), pixmap
            )
            painter.setOpacity(1)
            text_top = center_y + 2
        # As wide as the slice is in the middle, but not too wide for the ring.
        middle = (INNER_RADIUS + OUTER_RADIUS) / 2
        width = min(2 * math.pi * middle / count * 0.9, _MAX_LABEL_WIDTH)
        metrics = painter.fontMetrics()
        text = metrics.elidedText(label, Qt.TextElideMode.ElideRight, int(width))
        painter.setPen(color)
        painter.drawText(
            QRectF(center_x - width / 2, text_top, width, 20),
            Qt.AlignmentFlag.AlignCenter,
            text,
        )

    def _paint_rim(self, painter: QPainter) -> None:
        """A gold rim around the ring, with a faint one just inside it."""
        accent = theme.current().accent
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(accent), 1.5))
        painter.drawEllipse(QPointF(0, 0), OUTER_RADIUS, OUTER_RADIUS)
        painter.setPen(QPen(_translucent(accent, 50), 1))
        painter.drawEllipse(QPointF(0, 0), OUTER_RADIUS - 4, OUTER_RADIUS - 4)

    def _paint_center(self, painter: QPainter) -> None:
        painter.setPen(QPen(QColor(theme.current().accent), 1.5))
        painter.setBrush(_medallion_brush(self.hovered == CENTER))
        radius = INNER_RADIUS - 4
        painter.drawEllipse(QPointF(0, 0), radius, radius)
        painter.setPen(QColor(theme.current().accent))
        font = painter.font()
        font.setPixelSize(_CENTER_MARK_SIZE)
        painter.setFont(font)
        painter.drawText(
            QRectF(-radius, -radius, 2 * radius, 2 * radius),
            Qt.AlignmentFlag.AlignCenter,
            _BACK_MARK if self.in_submenu else _CLOSE_MARK,
        )
