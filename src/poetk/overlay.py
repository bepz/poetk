"""The in-game overlay and the panels tools place on it."""

import math
import sys
from collections.abc import Callable, Mapping, Sequence
from enum import Enum, auto
from typing import override

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QMouseEvent,
    QPainter,
    QPaintEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

_QWIDGETSIZE_MAX = (1 << 24) - 1
"""Qt's largest widget size, which PySide6 doesn't export."""

type Position = tuple[int, int]
"""A point on the overlay, as ``(x, y)`` in pixels from its top left corner."""

_PANEL_STYLE = """
QFrame#panel {
    background-color: rgba(20, 20, 20, 200);
    border: 1px solid rgba(200, 170, 110, 160);
    border-radius: 4px;
}
QLabel, QCheckBox { color: #e6e1d6; }
QLabel#title { color: #c8aa6e; font-weight: bold; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: rgba(0, 0, 0, 160);
    color: #e6e1d6;
    border: 1px solid rgba(200, 170, 110, 100);
    border-radius: 3px;
    padding: 2px 4px;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border-color: #c8aa6e;
}
QCheckBox::indicator {
    width: 12px;
    height: 12px;
    background-color: rgba(0, 0, 0, 160);
    border: 1px solid rgba(200, 170, 110, 160);
    border-radius: 3px;
}
QCheckBox::indicator:checked { background-color: #c8aa6e; }
QComboBox QAbstractItemView {
    background-color: #141414;
    color: #e6e1d6;
    selection-background-color: rgba(200, 170, 110, 90);
}
QPushButton {
    background-color: rgba(200, 170, 110, 40);
    color: #c8aa6e;
    border: 1px solid rgba(200, 170, 110, 160);
    border-radius: 3px;
    padding: 4px 12px;
}
QPushButton:hover { background-color: rgba(200, 170, 110, 80); }
QTabWidget::pane {
    border: 1px solid rgba(200, 170, 110, 100);
    border-radius: 3px;
}
QTabWidget > QStackedWidget > QWidget { background: transparent; }
QTabBar::tab {
    background: transparent;
    color: #a09a8c;
    padding: 4px 12px;
}
QTabBar::tab:selected {
    background-color: rgba(200, 170, 110, 40);
    color: #c8aa6e;
}
"""

_OPTIONS_BUTTON_STYLE = """
QPushButton {
    background-color: rgba(20, 20, 20, 200);
    color: #c8aa6e;
    border: 1px solid rgba(200, 170, 110, 160);
    border-radius: 4px;
    font-size: 18px;
    padding: 2px 6px;
}
"""


class OverlayMode(Enum):
    """How the overlay handles user input."""

    PASSIVE = auto()
    """Visible, but all input goes to the game."""

    INTERACTIVE = auto()
    """The user can interact with the overlay."""


class _TitleBar(QLabel):
    """A panel's title. Dragging it with the left mouse button moves the panel."""

    def __init__(
        self,
        title: str,
        frame: QFrame,
        on_drag_started: Callable[[], None],
        on_drag_finished: Callable[[], None],
    ) -> None:
        super().__init__(title)
        self.setObjectName("title")
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self._frame = frame
        self._on_drag_started = on_drag_started
        self._on_drag_finished = on_drag_finished
        self._grab_point: QPoint | None = None
        """Where in the frame the user grabbed it, while dragging."""

    @override
    def mousePressEvent(self, ev: QMouseEvent) -> None:
        if ev.button() == Qt.MouseButton.LeftButton:
            self._grab_point = self.mapTo(self._frame, ev.position().toPoint())
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self._on_drag_started()
            self._frame.raise_()

    @override
    def mouseMoveEvent(self, ev: QMouseEvent) -> None:
        overlay = self._frame.parentWidget()
        if self._grab_point is None or overlay is None:
            return
        cursor = overlay.mapFromGlobal(ev.globalPosition().toPoint())
        self._frame.move(_keep_inside(cursor - self._grab_point, self._frame, overlay))

    @override
    def mouseReleaseEvent(self, ev: QMouseEvent) -> None:
        if ev.button() == Qt.MouseButton.LeftButton and self._grab_point is not None:
            self._grab_point = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self._on_drag_finished()


def _keep_inside(position: QPoint, widget: QWidget, area: QWidget) -> QPoint:
    """Limit ``position`` so that ``widget`` stays fully inside ``area``."""
    x = min(max(position.x(), 0), area.width() - widget.width())
    y = min(max(position.y(), 0), area.height() - widget.height())
    return QPoint(x, y)


class OverlayPanel:
    """A region of the overlay that belongs to one tool.

    The user can move the panel by dragging its title in interactive mode.
    """

    def __init__(
        self,
        title: str,
        panel_id: str | None = None,
        on_drag_started: Callable[[OverlayPanel], None] = lambda panel: None,
        on_drag_finished: Callable[[OverlayPanel], None] = lambda panel: None,
    ) -> None:
        """Create a panel. Use `Overlay.add_panel` instead of calling this.

        Args:
            title: Shown at the top of the panel.
            panel_id: Identifies the panel, e.g. to remember where the user
                moved it. Defaults to the title.
            on_drag_started: Called with the panel when the user starts dragging it.
            on_drag_finished: Called with the panel when the user drops it.
        """
        self.title = title
        self.id = panel_id or title
        self.frame = QFrame()
        self.frame.setObjectName("panel")
        self.frame.setStyleSheet(_PANEL_STYLE)
        self._layout = QVBoxLayout(self.frame)
        self._layout.addWidget(
            _TitleBar(
                title,
                self.frame,
                on_drag_started=lambda: on_drag_started(self),
                on_drag_finished=lambda: on_drag_finished(self),
            )
        )
        self._widgets: list[QWidget] = []

    def _size_to_content(self) -> None:
        # Outside the overlay's layout, nothing resizes the panel when its
        # content changes, so let its own layout do that.
        self._layout.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)
        self.frame.adjustSize()

    def _size_to_layout(self) -> None:
        """Undo `_size_to_content`, so the overlay's layout sizes the panel again."""
        self._layout.setSizeConstraint(QLayout.SizeConstraint.SetDefaultConstraint)
        self.frame.setMinimumSize(0, 0)
        self.frame.setMaximumSize(_QWIDGETSIZE_MAX, _QWIDGETSIZE_MAX)

    @property
    def widgets(self) -> Sequence[QWidget]:
        """The widgets on this panel, in the order they were added."""
        return list(self._widgets)

    def add_label(self, text: str = "") -> QLabel:
        """Add a text label to the panel and return it for later updates."""
        label = QLabel(text)
        self.add_widget(label)
        return label

    def add_widget(self, widget: QWidget) -> None:
        """Add any Qt widget to the panel."""
        self._layout.addWidget(widget)
        self._widgets.append(widget)

    def clear(self) -> None:
        """Remove all widgets from the panel."""
        for widget in self._widgets:
            widget.deleteLater()
        self._widgets.clear()


_DIM_ALPHA = 110
"""How strongly the background darkens the game in interactive mode, of 255."""

_TINT_ALPHA = 1
"""The invisible background in passive mode, of 255.

Windows lets clicks on fully transparent pixels fall through to the window
below, so the background is never fully transparent.
"""


class _OverlayWindow(QWidget):
    """The overlay's window. Reports clicks on its empty background."""

    def __init__(self, on_background_clicked: Callable[[], None]) -> None:
        super().__init__()
        self._on_background_clicked = on_background_clicked
        self._dimmed = False

    def set_opacity(self, opacity: float) -> None:
        """Set the window opacity, from 0 (invisible) to 1."""
        self.setWindowOpacity(opacity)
        self.update()

    def set_dimmed(self, dimmed: bool) -> None:
        """Darken the game below the overlay, or stop darkening it."""
        self._dimmed = dimmed
        self.update()

    @override
    def paintEvent(self, event: QPaintEvent) -> None:
        QPainter(self).fillRect(self.rect(), self._background())

    def _background(self) -> QColor:
        # The window opacity fades the background too, so compensate for it.
        # Qt rounds the opacity, so use the value it actually applies.
        opacity = max(self.windowOpacity(), 1 / 255)
        alpha = _DIM_ALPHA if self._dimmed else _TINT_ALPHA
        return QColor(0, 0, 0, min(math.ceil(alpha / opacity), 255))

    @override
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self.childAt(event.position().toPoint()) is None:
            self._on_background_clicked()


def _set_click_through(window: QWidget, enabled: bool) -> None:
    """Let mouse input pass through ``window`` to the windows below, or stop it."""
    on_windows = QGuiApplication.platformName() == "windows"
    if on_windows:  # pragma: no cover - tests use Qt's offscreen platform
        # Qt's flag for this briefly drops the window's transparency when it
        # changes, which flashes a black frame. Switch only the Win32 style.
        # winId() creates the native window if it doesn't exist yet.
        _set_native_click_through(int(window.winId()), enabled)
        return

    handle = window.windowHandle()
    if handle is None:
        # Not shown yet, so changing the widget's flag can't flicker.
        window.setWindowFlag(Qt.WindowType.WindowTransparentForInput, enabled)
    else:
        # Changing the widget's flag would hide the window for a moment, which
        # flickers. The native window's flag doesn't.
        handle.setFlag(Qt.WindowType.WindowTransparentForInput, enabled)


if sys.platform == "win32":  # pragma: no cover - tests use Qt's offscreen platform
    import ctypes
    from ctypes import wintypes

    _GWL_EXSTYLE = -20
    _WS_EX_TRANSPARENT = 0x20

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    _user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]

    def _set_native_click_through(window: int, enabled: bool) -> None:
        style = _user32.GetWindowLongPtrW(window, _GWL_EXSTYLE)
        if enabled:
            style |= _WS_EX_TRANSPARENT
        else:
            style &= ~_WS_EX_TRANSPARENT
        _user32.SetWindowLongPtrW(window, _GWL_EXSTYLE, style)


class Overlay:
    """The transparent window above the game that holds the tools' panels.

    The overlay covers the primary screen and starts in passive mode. In
    interactive mode, clicking anywhere outside the panels returns to passive
    mode. It is only visible while the game has focus, see `set_game_focused`.
    """

    def __init__(self) -> None:
        """Create the overlay window. Call `show` to display it."""
        self.window = _OverlayWindow(
            on_background_clicked=lambda: self.set_mode(OverlayMode.PASSIVE)
        )
        self.window.setWindowTitle("poetk overlay")
        self.window.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.window.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )

        self._options_button = QPushButton("\N{GEAR}")
        self._options_button.setToolTip("Options")
        self._options_button.setStyleSheet(_OPTIONS_BUTTON_STYLE)
        # Keep its space while hidden, or the panels below move with the mode.
        size_policy = self._options_button.sizePolicy()
        size_policy.setRetainSizeWhenHidden(True)
        self._options_button.setSizePolicy(size_policy)
        self._options_button.hide()

        self._panel_column = QVBoxLayout()
        self._panel_column.addStretch()

        self._options_panel = OverlayPanel(
            "Options", "options", self._release_from_layout, self._finish_drag
        )
        self._options_panel.frame.setSizePolicy(
            QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Maximum
        )
        self._options_panel.frame.hide()

        top_bar = QHBoxLayout()
        top_bar.addStretch()
        top_bar.addWidget(self._options_button)

        layout = QVBoxLayout(self.window)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.addLayout(top_bar)
        self._content = QHBoxLayout()
        self._content.addLayout(self._panel_column)
        self._content.addStretch()
        self._content.addWidget(
            self._options_panel.frame, alignment=Qt.AlignmentFlag.AlignTop
        )
        layout.addLayout(self._content, stretch=1)

        self._opacity = 1.0
        self._shown = False
        self._game_focused = True
        self._mode = OverlayMode.PASSIVE
        self._mode_handlers: list[Callable[[OverlayMode], None]] = []
        self._panels: list[OverlayPanel] = []
        self._positions: dict[str, QPoint] = {}
        self._position_handlers: list[Callable[[Mapping[str, Position]], None]] = []
        _set_click_through(self.window, True)

    def show(self) -> None:
        """Show the overlay over the whole primary screen while the game has focus."""
        screen = QGuiApplication.primaryScreen()
        self.window.setGeometry(screen.geometry())
        self._shown = True
        for panel in self._all_panels():
            self._place(panel)  # The screen may be smaller than when it was moved.
        self._update_visibility()

    @property
    def game_focused(self) -> bool:
        """Whether the game has focus. The overlay is hidden while it doesn't."""
        return self._game_focused

    def set_game_focused(self, focused: bool) -> None:
        """Hide the overlay while the game doesn't have focus, and show it again.

        Losing focus also returns the overlay to passive mode.
        """
        self._game_focused = focused
        if not focused:
            self.set_mode(OverlayMode.PASSIVE)
        self._update_visibility()

    def _update_visibility(self) -> None:
        self.window.setVisible(self._shown and self._game_focused)

    def set_opacity(self, opacity: float) -> None:
        """Set the opacity of the whole overlay, from 0 (invisible) to 1.

        While the options are shown, the overlay stays fully opaque so they
        remain readable at any opacity.
        """
        self._opacity = opacity
        self._update_opacity()

    def on_options_requested(self, handler: Callable[[], None]) -> None:
        """Call ``handler`` when the user clicks the options icon."""
        self._options_button.clicked.connect(handler)

    @property
    def options_visible(self) -> bool:
        """Whether the options panel is shown."""
        return not self._options_panel.frame.isHidden()

    def show_options(self, widget: QWidget) -> None:
        """Show ``widget`` in the options panel below the options icon.

        A different widget shown before is removed and deleted. The panel
        closes when the overlay becomes passive.
        """
        if widget not in self._options_panel.widgets:
            self._options_panel.clear()
            self._options_panel.add_widget(widget)
        self._options_panel.frame.show()
        self._update_opacity()

    def hide_options(self) -> None:
        """Close the options panel."""
        self._options_panel.frame.hide()
        self._update_opacity()

    def _update_opacity(self) -> None:
        self.window.set_opacity(1.0 if self.options_visible else self._opacity)

    @property
    def mode(self) -> OverlayMode:
        """The current interaction mode."""
        return self._mode

    def set_mode(self, mode: OverlayMode) -> None:
        """Switch to ``mode`` and notify mode change handlers.

        Interactive mode is only possible while the game has focus, because the
        overlay is hidden otherwise.
        """
        if mode is self._mode:
            return
        if mode is OverlayMode.INTERACTIVE and not self._game_focused:
            return

        self._mode = mode
        interactive = mode is OverlayMode.INTERACTIVE
        _set_click_through(self.window, not interactive)
        self.window.set_dimmed(interactive)
        self._options_button.setVisible(interactive)
        if not interactive:
            self.hide_options()
        if interactive:
            self.window.activateWindow()

        for handler in list(self._mode_handlers):
            handler(mode)

    def toggle_mode(self) -> None:
        """Switch between passive and interactive mode."""
        if self._mode is OverlayMode.PASSIVE:
            self.set_mode(OverlayMode.INTERACTIVE)
        else:
            self.set_mode(OverlayMode.PASSIVE)

    def on_mode_changed(
        self, handler: Callable[[OverlayMode], None]
    ) -> Callable[[], None]:
        """Call ``handler`` with the new mode whenever it changes.

        Returns:
            A function that removes the handler again.
        """
        self._mode_handlers.append(handler)
        return lambda: self._mode_handlers.remove(handler)

    @property
    def panels(self) -> Sequence[OverlayPanel]:
        """The panels currently on the overlay, in the order they were added."""
        return list(self._panels)

    def add_panel(self, title: str, panel_id: str | None = None) -> OverlayPanel:
        """Add an empty panel with ``title`` and return it.

        Args:
            title: Shown at the top of the panel.
            panel_id: Identifies the panel, e.g. to remember where the user
                moved it. Defaults to the title.
        """
        panel = OverlayPanel(
            title, panel_id, self._release_from_layout, self._finish_drag
        )
        stretch_index = self._panel_column.count() - 1
        self._panel_column.insertWidget(stretch_index, panel.frame)
        self._panels.append(panel)
        self._place(panel)
        return panel

    def remove_panel(self, panel: OverlayPanel) -> None:
        """Remove ``panel`` and its widgets from the overlay."""
        self._panels.remove(panel)
        panel.frame.deleteLater()

    @property
    def panel_positions(self) -> Mapping[str, Position]:
        """Where the user moved panels to, by panel id.

        Panels that aren't listed are placed automatically.
        """
        return {
            panel_id: (position.x(), position.y())
            for panel_id, position in self._positions.items()
        }

    def restore_panel_positions(self, positions: Mapping[str, Position]) -> None:
        """Move panels to where the user put them before, e.g. in an earlier session.

        This also applies to panels that are added later.
        """
        self._positions = {
            panel_id: QPoint(x, y) for panel_id, (x, y) in positions.items()
        }
        for panel in self._all_panels():
            self._place(panel)

    def reset_panel_positions(self) -> None:
        """Put all moved panels back where the overlay places them automatically."""
        self._positions.clear()
        for panel in self._panels:
            self._panel_column.removeWidget(panel.frame)
            stretch_index = self._panel_column.count() - 1
            self._panel_column.insertWidget(stretch_index, panel.frame)
            panel._size_to_layout()
        self._content.removeWidget(self._options_panel.frame)
        self._content.addWidget(
            self._options_panel.frame, alignment=Qt.AlignmentFlag.AlignTop
        )
        self._options_panel._size_to_layout()
        self._report_positions()

    def on_panels_moved(
        self, handler: Callable[[Mapping[str, Position]], None]
    ) -> Callable[[], None]:
        """Call ``handler`` with `panel_positions` whenever they change.

        That is when the user drops a panel, and when the positions are reset.

        Returns:
            A function that removes the handler again.
        """
        self._position_handlers.append(handler)
        return lambda: self._position_handlers.remove(handler)

    def _all_panels(self) -> list[OverlayPanel]:
        return [*self._panels, self._options_panel]

    def _place(self, panel: OverlayPanel) -> None:
        """Move ``panel`` to its remembered position, if it has one."""
        position = self._positions.get(panel.id)
        if position is None:
            return
        self._release_from_layout(panel)
        if self._shown:
            position = _keep_inside(position, panel.frame, self.window)
        panel.frame.move(position)

    def _release_from_layout(self, panel: OverlayPanel) -> None:
        """Let a moved panel stay where the user puts it."""
        self._panel_column.removeWidget(panel.frame)
        self._content.removeWidget(panel.frame)
        panel._size_to_content()

    def _finish_drag(self, panel: OverlayPanel) -> None:
        self._positions[panel.id] = panel.frame.pos()
        self._report_positions()

    def _report_positions(self) -> None:
        positions = self.panel_positions
        for handler in list(self._position_handlers):
            handler(positions)
