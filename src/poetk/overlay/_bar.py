"""The icon bar: the options icon, and the buttons of minimized panels."""

from collections.abc import Callable, Sequence
from enum import Enum
from typing import override

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QBoxLayout, QFrame, QPushButton, QWidget

from poetk import theme
from poetk.overlay._panel import _keep_inside
from poetk.overlay._style import (
    _ICONS,
    _OVERLAY_MARGIN,
    _PANEL_MENU_BUTTON_SIZE,
    _PANEL_MENU_GAP,
    _PANEL_MENU_HIDE_DELAY_MS,
    _options_button_style,
    _panel_menu_button_style,
    _title_button_style,
)
from poetk.theme import ICON_SIZE


class IconBarDirection(Enum):
    """Which way the icon bar grows from the options icon."""

    LEFT = "left"
    """From right to left: the options icon is at the right end. The default."""

    DOWN = "down"
    """From top to bottom: the options icon is at the top."""

    RIGHT = "right"
    """From left to right: the options icon is at the left end."""

    UP = "up"
    """From bottom to top: the options icon is at the bottom."""

    @property
    def is_horizontal(self) -> bool:
        """Whether the bar is a row rather than a column."""
        return self in (IconBarDirection.LEFT, IconBarDirection.RIGHT)

    @property
    def turned(self) -> IconBarDirection:
        """The direction the rotate button turns the bar to."""
        order = list(IconBarDirection)
        return order[(order.index(self) + 1) % len(order)]


_BOX_DIRECTIONS = {
    IconBarDirection.LEFT: QBoxLayout.Direction.RightToLeft,
    IconBarDirection.DOWN: QBoxLayout.Direction.TopToBottom,
    IconBarDirection.RIGHT: QBoxLayout.Direction.LeftToRight,
    IconBarDirection.UP: QBoxLayout.Direction.BottomToTop,
}

_GRIP_THICKNESS = 16
"""How wide the grip is along the bar, in pixels."""

_HEAD = _GRIP_THICKNESS + _PANEL_MENU_GAP
"""The space of the grip before the options icon, in pixels."""

_MENU_DISTANCE = 3 * _PANEL_MENU_GAP
"""Between the bar's far end and its menu, so the menu doesn't look like
part of the bar."""


class _BarGrip(QPushButton):
    """Moves the bar while dragged with the left mouse button."""

    def __init__(
        self,
        on_started: Callable[[QPoint], None],
        on_moved: Callable[[QPoint], None],
        on_finished: Callable[[], None],
    ) -> None:
        super().__init__()
        self.setIconSize(ICON_SIZE)
        self.setToolTip("Drag to move")
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        theme.style(self, _title_button_style)
        self._on_started = on_started
        self._on_moved = on_moved
        self._on_finished = on_finished
        self.dragging = False

    def turn(self, direction: IconBarDirection) -> None:
        """Lie across a bar that grows in ``direction``."""
        if direction.is_horizontal:
            self.setIcon(theme.icon(_ICONS / "grip-vertical.svg"))
            self.setFixedSize(_GRIP_THICKNESS, _PANEL_MENU_BUTTON_SIZE)
        else:
            self.setIcon(theme.icon(_ICONS / "grip-horizontal.svg"))
            self.setFixedSize(_PANEL_MENU_BUTTON_SIZE, _GRIP_THICKNESS)

    @override
    def mousePressEvent(self, e: QMouseEvent) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self._on_started(e.globalPosition().toPoint())

    @override
    def mouseMoveEvent(self, e: QMouseEvent) -> None:
        if self.dragging:
            self._on_moved(e.globalPosition().toPoint())

    @override
    def mouseReleaseEvent(self, e: QMouseEvent) -> None:
        if e.button() == Qt.MouseButton.LeftButton and self.dragging:
            self.dragging = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self._on_finished()


class _IconBar(QFrame):
    """The options icon and the buttons of minimized panels, in a movable row.

    Its grip, before the options icon, moves it, and hovering it shows a
    menu past its far end that turns it or puts it back. The options icon
    stays in place while buttons come and go. A thin line strings the
    buttons together.
    """

    def __init__(
        self,
        overlay: QWidget,
        on_moving: Callable[[], None],
        on_moved: Callable[[], None],
    ) -> None:
        """Create the bar on ``overlay``, at the overlay's top right corner.

        Args:
            overlay: The overlay's window.
            on_moving: Called while the user drags the bar, and when it turns.
            on_moved: Called when the user drops, turns or resets the bar.
        """
        super().__init__(overlay)
        self.setObjectName("iconBar")
        self._overlay = overlay
        self._on_moving = on_moving
        self._on_moved = on_moved
        self._position: QPoint | None = None
        self._direction = IconBarDirection.LEFT
        self._grab: QPoint | None = None
        """Where the cursor is from the options icon, while dragging."""

        self.options_button = QPushButton(theme.icon(_ICONS / "gear.svg"), "")
        self.options_button.setObjectName("optionsButton")
        self.options_button.setIconSize(ICON_SIZE)
        self.options_button.setFixedSize(
            _PANEL_MENU_BUTTON_SIZE, _PANEL_MENU_BUTTON_SIZE
        )
        self.options_button.setToolTip("Options")
        theme.style(self.options_button, _options_button_style)

        self.grip = _BarGrip(self._start_drag, self._drag, self._finish_drag)
        self._dock_buttons: list[QPushButton] = []

        self._layout = QBoxLayout(_BOX_DIRECTIONS[self._direction], self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(_PANEL_MENU_GAP)
        self._layout.addWidget(self.grip)
        self._layout.addWidget(self.options_button)
        self.grip.turn(self._direction)

        self.menu = _IconBarMenu(overlay, self.turn, self.reset)
        self.menu.watch(self)
        theme.follow(self, self._repaint)

    def _repaint(self, colors: theme.Theme) -> None:
        self.update()  # The line between the buttons, in the accent.

    @property
    def position(self) -> QPoint | None:
        """Where the user put the options icon's top left corner.

        `None` puts the bar in the overlay's top right corner.
        """
        return self._position

    @position.setter
    def position(self, position: QPoint | None) -> None:
        self._position = position
        self.place()

    @property
    def direction(self) -> IconBarDirection:
        """Which way the bar grows from the options icon."""
        return self._direction

    @direction.setter
    def direction(self, direction: IconBarDirection) -> None:
        self._direction = direction
        self._layout.setDirection(_BOX_DIRECTIONS[direction])
        self.grip.turn(direction)
        self.place()

    @property
    def at_default(self) -> bool:
        """Whether the bar is where, and grows the way, the overlay puts it."""
        return self._position is None and self._direction is IconBarDirection.LEFT

    @property
    def dock_buttons(self) -> Sequence[QPushButton]:
        """The buttons of minimized panels, from the options icon on."""
        return list(self._dock_buttons)

    @dock_buttons.setter
    def dock_buttons(self, buttons: Sequence[QPushButton]) -> None:
        for button in self._dock_buttons:
            self._layout.removeWidget(button)
            button.hide()  # Until Qt deletes it, it would show where it was.
            button.deleteLater()
        self._dock_buttons = list(buttons)
        for index, button in enumerate(self._dock_buttons, start=2):
            self._layout.insertWidget(index, button)
            # Qt would show it only later, so the bar would grow later,
            # without keeping the options icon in place.
            button.show()
        self.place()

    @override
    def paintEvent(self, event: QPaintEvent) -> None:
        if not self._dock_buttons:
            return
        line = QColor(theme.current().accent)
        line.setAlpha(128)
        painter = QPainter(self)
        painter.setPen(QPen(line, 1))
        last = self._dock_buttons[-1].geometry().center()
        painter.drawLine(self.options_button.geometry().center(), last)
        painter.end()

    def options_icon_geometry(self) -> QRect:
        """Where the options icon is on the overlay."""
        return QRect(self.pos() + self.options_button.pos(), self.options_button.size())

    def place(self) -> None:
        """Size the bar to its buttons and keep the options icon in place."""
        self._layout.activate()  # Where the buttons are is needed right away.
        self.adjustSize()
        anchor = self._position
        if anchor is None:
            anchor = self._corner()
        icon_in_bar = {
            IconBarDirection.LEFT: QPoint(
                self.width() - _HEAD - _PANEL_MENU_BUTTON_SIZE, 0
            ),
            IconBarDirection.DOWN: QPoint(0, _HEAD),
            IconBarDirection.RIGHT: QPoint(_HEAD, 0),
            IconBarDirection.UP: QPoint(
                0, self.height() - _HEAD - _PANEL_MENU_BUTTON_SIZE
            ),
        }[self._direction]
        self.move(_keep_inside(anchor - icon_in_bar, self, self._overlay))
        self.raise_()
        if self.menu.isVisible():
            self.menu.place_next_to(self)

    def _corner(self) -> QPoint:
        """Where the options icon goes for a bar in the top right corner."""
        corner = QPoint(
            self._overlay.width() - _OVERLAY_MARGIN - _PANEL_MENU_BUTTON_SIZE,
            _OVERLAY_MARGIN,
        )
        if self._direction is IconBarDirection.LEFT:
            return corner - QPoint(_HEAD, 0)  # The grip goes into the corner.
        if self._direction is IconBarDirection.DOWN:
            return corner + QPoint(0, _HEAD)
        return corner  # Such a bar grows out of the corner, so it moves.

    def turn(self) -> None:
        """Turn the bar to the next direction.

        The options icon stays in place, unless the bar is in the corner: it
        stays there.
        """
        if self._position is not None:
            # Where it is, which may differ from where the user put it.
            self._position = self.options_icon_geometry().topLeft()
        self.direction = self._direction.turned
        self._on_moving()
        self._on_moved()

    def reset(self) -> None:
        """Put the bar back in the top right corner, growing to the left."""
        self.menu.close_menu()  # The bar moves away from the menu.
        self._position = None
        self.direction = IconBarDirection.LEFT
        self._on_moving()
        self._on_moved()

    def _start_drag(self, cursor: QPoint) -> None:
        self.menu.close_menu()
        on_overlay = self._overlay.mapFromGlobal(cursor)
        self._grab = on_overlay - self.options_icon_geometry().topLeft()

    def _drag(self, cursor: QPoint) -> None:
        assert self._grab is not None, "Dragging starts with a press."
        self._position = self._overlay.mapFromGlobal(cursor) - self._grab
        self.place()
        self._on_moving()

    def _finish_drag(self) -> None:
        self._grab = None
        # Where it is, which may differ from where the cursor wanted it.
        self._position = self.options_icon_geometry().topLeft()
        self._on_moved()


class _IconBarMenu(QFrame):
    """Buttons next to the icon bar while the mouse is over it."""

    def __init__(
        self,
        overlay: QWidget,
        on_turn: Callable[[], None],
        on_reset: Callable[[], None],
    ) -> None:
        super().__init__(overlay)
        self.setObjectName("iconBarMenu")
        self._hovered: set[QObject] = set()

        self.turn_button = QPushButton(theme.icon(_ICONS / "rotate.svg"), "")
        self.turn_button.setToolTip("Turn the bar")
        self.turn_button.clicked.connect(on_turn)
        self.reset_button = QPushButton(theme.icon(_ICONS / "reset.svg"), "")
        self.reset_button.setToolTip("Back to the top right corner")
        self.reset_button.clicked.connect(on_reset)

        self._layout = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(_PANEL_MENU_GAP)
        for button in (self.turn_button, self.reset_button):
            button.setIconSize(ICON_SIZE)
            button.setFixedSize(_PANEL_MENU_BUTTON_SIZE, _PANEL_MENU_BUTTON_SIZE)
            theme.style(button, _panel_menu_button_style)
            self._layout.addWidget(button)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.setInterval(_PANEL_MENU_HIDE_DELAY_MS)
        self._hide_timer.timeout.connect(self._hide_unless_hovered)
        self.installEventFilter(self)
        self.hide()

    def watch(self, bar: _IconBar) -> None:
        """Show the menu next to ``bar`` while the mouse is over it."""
        self._bar = bar
        bar.installEventFilter(self)

    def close_menu(self) -> None:
        """Hide the menu right away, until the mouse enters the bar again."""
        self._hide_timer.stop()
        self._hovered.clear()
        self.hide()

    @override
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Enter:
            self._hovered.add(watched)
            self._hide_timer.stop()
            if watched is self._bar and not self._bar.grip.dragging:
                self.reset_button.setEnabled(not self._bar.at_default)
                self.place_next_to(self._bar)
                self.show()
                self.raise_()
        elif event.type() == QEvent.Type.Leave:
            self._hovered.discard(watched)
            self._hide_timer.start()
        return False

    def place_next_to(self, bar: _IconBar) -> None:
        """Past the bar's far end, as if it continued the bar.

        There, it can't cover the options, which open beside the options
        icon. Without room past the end, it goes beside the end.
        """
        direction = bar.direction
        self._layout.setDirection(
            QBoxLayout.Direction.LeftToRight
            if direction.is_horizontal
            else QBoxLayout.Direction.TopToBottom
        )
        self.adjustSize()
        frame = bar.geometry()
        overlay = self.parentWidget()
        assert overlay is not None, "The menu is on the overlay."
        past_the_end = {
            IconBarDirection.LEFT: QPoint(
                frame.left() - _MENU_DISTANCE - self.width(), frame.top()
            ),
            IconBarDirection.DOWN: QPoint(
                frame.left(), frame.bottom() + 1 + _MENU_DISTANCE
            ),
            IconBarDirection.RIGHT: QPoint(
                frame.right() + 1 + _MENU_DISTANCE, frame.top()
            ),
            IconBarDirection.UP: QPoint(
                frame.left(), frame.top() - _MENU_DISTANCE - self.height()
            ),
        }[direction]
        if overlay.rect().contains(QRect(past_the_end, self.size())):
            self.move(past_the_end)
            return
        if direction.is_horizontal:
            y = frame.bottom() + 1 + _PANEL_MENU_GAP
            if y + self.height() > overlay.height():
                y = frame.top() - _PANEL_MENU_GAP - self.height()
            end_left = direction is IconBarDirection.LEFT
            x = frame.left() if end_left else frame.right() + 1 - self.width()
        else:
            x = frame.right() + 1 + _PANEL_MENU_GAP
            if x + self.width() > overlay.width():
                x = frame.left() - _PANEL_MENU_GAP - self.width()
            end_below = direction is IconBarDirection.DOWN
            y = frame.bottom() + 1 - self.height() if end_below else frame.top()
        self.move(_keep_inside(QPoint(x, y), self, overlay))

    def _hide_unless_hovered(self) -> None:
        if not self._hovered:
            self.close_menu()
