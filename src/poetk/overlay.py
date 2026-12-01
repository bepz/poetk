"""The in-game overlay and the panels tools place on it."""

import math
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence, Set
from enum import Enum, auto
from pathlib import Path
from typing import override

from PySide6.QtCore import QEvent, QObject, QPoint, QSignalBlocker, QSize, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QIcon,
    QMouseEvent,
    QPainter,
    QPaintEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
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

type Size = tuple[int, int]
"""A panel's size, as ``(width, height)`` in pixels."""

_PANEL_STYLE = """
QFrame#panel {
    background-color: rgba(20, 20, 20, 200);
    border: 1px solid rgba(200, 170, 110, 160);
    border-radius: 4px;
}
QLabel, QCheckBox { color: #e6e1d6; }
QLabel#title { color: #c8aa6e; font-weight: bold; }
QLineEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: rgba(0, 0, 0, 160);
    color: #e6e1d6;
    border: 1px solid rgba(200, 170, 110, 100);
    border-radius: 3px;
    padding: 2px 4px;
}
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QComboBox:focus {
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
QPushButton:disabled {
    background-color: rgba(200, 170, 110, 15);
    color: rgba(200, 170, 110, 70);
    border-color: rgba(200, 170, 110, 60);
}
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
QListWidget {
    background: transparent;
    border: none;
    border-right: 1px solid rgba(200, 170, 110, 100);
    color: #a09a8c;
    selection-color: #c8aa6e;
    outline: 0;
}
QListWidget::item {
    padding: 6px 10px;
    border-radius: 3px;
}
QListWidget::item:hover { background-color: rgba(200, 170, 110, 20); }
QListWidget::item:selected {
    background-color: rgba(200, 170, 110, 40);
    color: #c8aa6e;
}
QStackedWidget > QWidget { background: transparent; }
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
        on_drag_finished: Callable[[bool], None],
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
            released_at = self.mapTo(self._frame, ev.position().toPoint())
            self._on_drag_finished(self._frame.rect().contains(released_at))


class _ResizeGrip(QPushButton):
    """Resizes the panel the menu is shown for while dragged with the left button.

    It looks like the menu's other buttons, but is dragged rather than clicked.
    """

    def __init__(
        self,
        on_started: Callable[[], None],
        on_moved: Callable[[QPoint], None],
        on_finished: Callable[[], None],
    ) -> None:
        super().__init__(QIcon(str(_ICONS / "resize.svg")), "")
        self.setIconSize(_ICON_SIZE)
        self.setToolTip("Drag to resize")
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        self.setStyleSheet(_PANEL_MENU_BUTTON_STYLE)
        self._on_started = on_started
        self._on_moved = on_moved
        self._on_finished = on_finished
        self._start: QPoint | None = None
        """Where the drag started, on the screen, while dragging."""

    @override
    def mousePressEvent(self, ev: QMouseEvent) -> None:
        if ev.button() == Qt.MouseButton.LeftButton:
            self._start = ev.globalPosition().toPoint()
            self._on_started()

    @override
    def mouseMoveEvent(self, ev: QMouseEvent) -> None:
        if self._start is not None:
            self._on_moved(ev.globalPosition().toPoint() - self._start)

    @override
    def mouseReleaseEvent(self, ev: QMouseEvent) -> None:
        if ev.button() == Qt.MouseButton.LeftButton and self._start is not None:
            self._start = None
            self._on_finished()

    @property
    def dragging(self) -> bool:
        """Whether the user is dragging the grip."""
        return self._start is not None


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
        on_drag_finished: Callable[[OverlayPanel, bool], None] = lambda panel, over: (
            None
        ),
        *,
        on_demand: bool = False,
    ) -> None:
        """Create a panel. Use `Overlay.add_panel` instead of calling this.

        Args:
            title: Shown at the top of the panel.
            panel_id: Identifies the panel, e.g. to remember where the user
                moved it. Defaults to the title.
            on_drag_started: Called with the panel when the user starts dragging it.
            on_drag_finished: Called with the panel when the user drops it, and
                whether the mouse is still over the panel.
            on_demand: Whether the panel is only shown while opened, see
                `Overlay.open_panel`.
        """
        self.title = title
        self.id = panel_id or title
        self.on_demand = on_demand
        self.frame = QFrame()
        self.frame.setObjectName("panel")
        self.frame.setStyleSheet(_PANEL_STYLE)
        self._fade = QGraphicsOpacityEffect(self.frame)
        self._fade.setOpacity(_HIDDEN_PANEL_OPACITY)
        self._fade.setEnabled(False)
        self.frame.setGraphicsEffect(self._fade)
        self._layout = QVBoxLayout(self.frame)
        self._title_bar = _TitleBar(
            title,
            self.frame,
            on_drag_started=lambda: on_drag_started(self),
            on_drag_finished=lambda over: on_drag_finished(self, over),
        )
        self._layout.addWidget(self._title_bar)
        self._widgets: list[QWidget] = []
        self._size: QSize | None = None
        """The size the user gave the panel, if they resized it."""

    def set_title(self, title: str) -> None:
        """Show ``title`` at the top of the panel. The panel's `id` stays the same."""
        self.title = title
        self._title_bar.setText(title)

    def minimum_size(self) -> QSize:
        """The smallest size that still fits the panel's content."""
        return self._layout.totalMinimumSize()

    def _size_to_content(self) -> None:
        if self._size is not None:
            self._use_chosen_size()
            return
        # Outside the overlay's layout, nothing resizes the panel when its
        # content changes, so let its own layout do that.
        self._layout.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)
        self.frame.adjustSize()

    def _set_faded(self, faded: bool) -> None:
        self._fade.setEnabled(faded)

    def _size_to_layout(self) -> None:
        """Undo `_size_to_content`, so the overlay's layout sizes the panel again."""
        self._layout.setSizeConstraint(QLayout.SizeConstraint.SetDefaultConstraint)
        if self._size is not None:
            self._use_chosen_size()
            return
        self.frame.setMinimumSize(0, 0)
        self.frame.setMaximumSize(_QWIDGETSIZE_MAX, _QWIDGETSIZE_MAX)

    def _use_chosen_size(self) -> None:
        assert self._size is not None
        self._layout.setSizeConstraint(QLayout.SizeConstraint.SetDefaultConstraint)
        self.frame.setFixedSize(self._size.expandedTo(self.minimum_size()))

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


_PANEL_MENU_HIDE_DELAY_MS = 300
"""Leaves time to move the mouse from a panel to its menu."""

_PANEL_MENU_GAP = 4

_PANEL_MENU_BUTTON_STYLE = (
    _OPTIONS_BUTTON_STYLE
    + """
QPushButton:disabled { color: rgba(200, 170, 110, 70); }
QPushButton:checked { background-color: rgba(200, 170, 110, 90); }
QPushButton { padding: 0; }
"""
)

_PANEL_MENU_BUTTON_SIZE = 30
"""Width and height of the square buttons in the panel menu, in pixels."""

_ICONS = Path(__file__).with_name("icons")

_ICON_SIZE = QSize(18, 18)

_HIDDEN_PANEL_OPACITY = 0.45
"""How panels that are hidden in passive mode look in interactive mode."""


class _PanelMenu(QFrame):
    """Buttons next to the panel under the mouse, for actions on that panel."""

    def __init__(self, overlay: Overlay) -> None:
        super().__init__(overlay.window)
        self.setObjectName("panelMenu")
        self._overlay = overlay
        self._panels: dict[QObject, OverlayPanel] = {}
        self._panel: OverlayPanel | None = None
        self._hovered: set[QObject] = set()

        self.reset_button = QPushButton(QIcon(str(_ICONS / "reset.svg")), "")
        self.reset_button.setIconSize(_ICON_SIZE)
        self.reset_button.setToolTip("Reset position and size")
        self.reset_button.setStyleSheet(_PANEL_MENU_BUTTON_STYLE)
        self.reset_button.clicked.connect(self._reset_position)

        self.hide_button = QPushButton()
        self.hide_button.setCheckable(True)
        self.hide_button.setIconSize(_ICON_SIZE)
        self.hide_button.setStyleSheet(_PANEL_MENU_BUTTON_STYLE)
        self.hide_button.toggled.connect(self._set_hidden_when_passive)

        self.options_button = QPushButton(QIcon(str(_ICONS / "gear.svg")), "")
        self.options_button.setIconSize(_ICON_SIZE)
        self.options_button.setToolTip("Options")
        self.options_button.setStyleSheet(_PANEL_MENU_BUTTON_STYLE)
        self.options_button.clicked.connect(self._open_options)

        self._resizing: OverlayPanel | None = None
        """The panel being resized, while the user drags the grip."""
        self.resize_grip = _ResizeGrip(
            self._start_resize, self._resize, self._finish_resize
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(_PANEL_MENU_GAP)
        for button in (self.options_button, self.hide_button, self.reset_button):
            button.setFixedSize(_PANEL_MENU_BUTTON_SIZE, _PANEL_MENU_BUTTON_SIZE)
            layout.addWidget(button)
        layout.addStretch()
        self.resize_grip.setFixedSize(_PANEL_MENU_BUTTON_SIZE, _PANEL_MENU_BUTTON_SIZE)
        layout.addWidget(self.resize_grip)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.setInterval(_PANEL_MENU_HIDE_DELAY_MS)
        self._hide_timer.timeout.connect(self._hide_unless_hovered)
        self.installEventFilter(self)
        self.hide()

    @property
    def panel(self) -> OverlayPanel | None:
        """The panel the menu is shown for, if it is shown."""
        return self._panel if self.isVisible() else None

    def watch(self, panel: OverlayPanel) -> None:
        """Show the menu whenever the mouse is over ``panel``."""
        self._panels[panel.frame] = panel
        panel.frame.installEventFilter(self)

    def forget(self, panel: OverlayPanel) -> None:
        """Stop watching ``panel``, e.g. because it is removed."""
        del self._panels[panel.frame]
        self._hovered.discard(panel.frame)
        if self._panel is panel:
            self.close_menu()

    def reopen(self, panel: OverlayPanel) -> None:
        """Show the menu for ``panel``, which the mouse is over, e.g. after a drag.

        The mouse didn't enter the panel, so there was no hover to show it.
        """
        self._hovered.add(panel.frame)
        self._show_for(panel)

    def close_menu(self) -> None:
        """Hide the menu right away.

        It shows again when the mouse enters a panel the next time.
        """
        self._hide_timer.stop()
        # A hidden or click-through overlay may not report the mouse leaving.
        self._hovered.clear()
        self._panel = None
        self.hide()

    @override
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Enter:
            self._hovered.add(watched)
            self._hide_timer.stop()
            if watched in self._panels:
                self._show_for(self._panels[watched])
        elif event.type() == QEvent.Type.Leave:
            self._hovered.discard(watched)
            self._hide_timer.start()
        return False

    def _show_for(self, panel: OverlayPanel) -> None:
        self._panel = panel
        self.reset_button.setEnabled(
            self._overlay.is_moved(panel) or self._overlay.is_resized(panel)
        )
        self.hide_button.setVisible(self._overlay.can_hide(panel))
        self.options_button.setVisible(self._overlay.options_for(panel) is not None)
        with QSignalBlocker(self.hide_button):  # Showing the state changes nothing.
            self.hide_button.setChecked(self._overlay.is_hidden_when_passive(panel))
        self._update_hide_button()
        self._place_next_to(panel)
        self.show()
        self.raise_()

    def _place_next_to(self, panel: OverlayPanel) -> None:
        """As tall as the panel, so the resize grip is at its bottom corner."""
        frame = panel.frame.geometry()
        self.setFixedHeight(max(frame.height(), self.minimumSizeHint().height()))
        self.adjustSize()
        x = frame.right() + 1 + _PANEL_MENU_GAP
        overlay = self.parentWidget()
        if overlay is not None and x + self.width() > overlay.width():
            x = frame.left() - _PANEL_MENU_GAP - self.width()
        self.move(x, frame.top())

    def _hide_unless_hovered(self) -> None:
        if not self._hovered and self._resizing is None:
            self.close_menu()

    def _start_resize(self) -> None:
        self._resizing = self._current_panel()
        self._overlay._start_resize(self._resizing)

    def _resize(self, moved: QPoint) -> None:
        assert self._resizing is not None, "Resizing starts with a press."
        self._overlay._resize(self._resizing, moved)
        self._place_next_to(self._resizing)

    def _finish_resize(self) -> None:
        assert self._resizing is not None, "Resizing starts with a press."
        panel, self._resizing = self._resizing, None
        self._overlay._finish_resize(panel)
        self._place_next_to(panel)

    def _current_panel(self) -> OverlayPanel:
        assert self._panel is not None, "The buttons are only visible with a panel."
        return self._panel

    def _reset_position(self) -> None:
        panel = self._current_panel()
        self.close_menu()  # The panel moves away from the menu.
        self._overlay.reset_panel_position(panel)

    def _open_options(self) -> None:
        open_options = self._overlay.options_for(self._current_panel())
        assert open_options is not None, "The button is only visible with options."
        open_options()

    def _set_hidden_when_passive(self, hidden: bool) -> None:
        self._overlay.set_hidden_when_passive(self._current_panel(), hidden)
        self._update_hide_button()

    def _update_hide_button(self) -> None:
        if self.hide_button.isChecked():
            self.hide_button.setIcon(QIcon(str(_ICONS / "eye-off.svg")))
            self.hide_button.setToolTip("Hidden in passive mode. Click to show it.")
        else:
            self.hide_button.setIcon(QIcon(str(_ICONS / "eye.svg")))
            self.hide_button.setToolTip("Shown in passive mode. Click to hide it.")


type PanelOptions = Callable[[OverlayPanel], Callable[[], None] | None]
"""Finds the function that opens a panel's options, see `Overlay.set_panel_options`."""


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

        self._options_button = QPushButton(QIcon(str(_ICONS / "gear.svg")), "")
        self._options_button.setIconSize(_ICON_SIZE)
        self._options_button.setFixedSize(
            _PANEL_MENU_BUTTON_SIZE, _PANEL_MENU_BUTTON_SIZE
        )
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
            "Options", "options", self._start_drag, self._finish_drag, on_demand=True
        )
        self._on_demand_column = QVBoxLayout()
        self._on_demand_column.addStretch()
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
        self._content.addLayout(self._on_demand_column)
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
        self._open_panels: set[OverlayPanel] = set()
        self._options_open = False
        self._panel_options: PanelOptions = lambda panel: None
        self._positions: dict[str, QPoint] = {}
        self._position_handlers: list[Callable[[Mapping[str, Position]], None]] = []
        self._sizes: dict[str, QSize] = {}
        self._size_handlers: list[Callable[[Mapping[str, Size]], None]] = []
        self._resize_start: QSize | None = None
        self._hidden_when_passive: set[str] = set()
        self._visibility_handlers: list[Callable[[Set[str]], None]] = []
        self._panel_menu = _PanelMenu(self)
        self._panel_menu.watch(self._options_panel)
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
        # Qt would pass the button's checked state to a handler with a default
        # argument, such as `Application.open_options`.
        self._options_button.clicked.connect(lambda: handler())

    @property
    def options_visible(self) -> bool:
        """Whether the options panel is shown."""
        return not self._options_panel.frame.isHidden()

    def show_options(self, widget: QWidget) -> None:
        """Show ``widget`` in the options panel below the options icon.

        A different widget shown before is removed and deleted. The panel
        stays open until `hide_options`, but is hidden while the overlay is
        passive.
        """
        if widget not in self._options_panel.widgets:
            self._options_panel.clear()
            self._options_panel.add_widget(widget)
        self._options_open = True
        self._update_options_visibility()

    def hide_options(self) -> None:
        """Close the options panel."""
        if self._panel_menu.panel is self._options_panel:
            self._panel_menu.close_menu()
        self._options_open = False
        self._update_options_visibility()

    def _update_options_visibility(self) -> None:
        interactive = self._mode is OverlayMode.INTERACTIVE
        self._options_panel.frame.setVisible(self._options_open and interactive)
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
            self._panel_menu.close_menu()
        self._update_options_visibility()
        for panel in self._panels:
            self._update_panel_visibility(panel)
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

    def add_panel(
        self, title: str, panel_id: str | None = None, *, on_demand: bool = False
    ) -> OverlayPanel:
        """Add an empty panel with ``title`` and return it.

        Args:
            title: Shown at the top of the panel.
            panel_id: Identifies the panel, e.g. to remember where the user
                moved it. Defaults to the title.
            on_demand: Show the panel only while it is opened with
                `open_panel` and the overlay is interactive, like the options.
                Such panels sit next to the options and can't be hidden in
                passive mode by the user.
        """
        panel = OverlayPanel(
            title, panel_id, self._start_drag, self._finish_drag, on_demand=on_demand
        )
        self._panel_menu.watch(panel)
        if on_demand:
            # Like the options, don't grow into the free space next to them.
            panel.frame.setSizePolicy(
                QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Maximum
            )
            column = self._on_demand_column
        else:
            # Keep the space of a panel hidden in passive mode, so that the
            # others don't move when switching modes.
            size_policy = panel.frame.sizePolicy()
            size_policy.setRetainSizeWhenHidden(True)
            panel.frame.setSizePolicy(size_policy)
            column = self._panel_column
        column.insertWidget(column.count() - 1, panel.frame)
        self._panels.append(panel)
        self._place(panel)
        self._apply_size(panel)
        self._update_panel_visibility(panel)
        return panel

    def remove_panel(self, panel: OverlayPanel) -> None:
        """Remove ``panel`` and its widgets from the overlay."""
        self._panels.remove(panel)
        self._open_panels.discard(panel)
        self._panel_menu.forget(panel)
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
        """Put all panels back where, and as large as, the overlay makes them."""
        self._sizes.clear()
        for panel in self._all_panels():
            panel._size = None
            self._return_to_layout(panel)
        self._report_positions()
        self._report_sizes()

    def reset_panel_position(self, panel: OverlayPanel) -> None:
        """Put ``panel`` back where, and as large as, the overlay makes it."""
        self._sizes.pop(panel.id, None)
        panel._size = None
        self._return_to_layout(panel)
        self._report_positions()
        self._report_sizes()

    @property
    def panel_sizes(self) -> Mapping[str, Size]:
        """The sizes the user gave panels, by panel id.

        Panels that aren't listed are as large as their content.
        """
        return {
            panel_id: (size.width(), size.height())
            for panel_id, size in self._sizes.items()
        }

    def restore_panel_sizes(self, sizes: Mapping[str, Size]) -> None:
        """Resize panels like the user did before, e.g. in an earlier session.

        This also applies to panels that are added later.
        """
        self._sizes = {
            panel_id: QSize(width, height)
            for panel_id, (width, height) in sizes.items()
        }
        for panel in self._all_panels():
            self._apply_size(panel)

    def is_resized(self, panel: OverlayPanel) -> bool:
        """Whether the user gave ``panel`` a size of their own."""
        return panel.id in self._sizes

    def on_panels_resized(
        self, handler: Callable[[Mapping[str, Size]], None]
    ) -> Callable[[], None]:
        """Call ``handler`` with `panel_sizes` whenever they change.

        That is when the user finishes resizing a panel, and when the sizes
        are reset.

        Returns:
            A function that removes the handler again.
        """
        self._size_handlers.append(handler)
        return lambda: self._size_handlers.remove(handler)

    def is_moved(self, panel: OverlayPanel) -> bool:
        """Whether the user moved ``panel`` away from its automatic place."""
        return panel.id in self._positions

    @property
    def hidden_panels(self) -> Set[str]:
        """The ids of the panels that are hidden in passive mode."""
        return frozenset(self._hidden_when_passive)

    def can_hide(self, panel: OverlayPanel) -> bool:
        """Whether ``panel`` can be hidden in passive mode.

        Panels shown on demand, like the options, can't: they close when the
        overlay becomes passive anyway.
        """
        return not panel.on_demand

    def open_panel(self, panel: OverlayPanel) -> None:
        """Show ``panel``, which was added with ``on_demand=True``.

        It stays open until `close_panel`, but is hidden while the overlay is
        passive.
        """
        self._open_panels.add(panel)
        self._update_panel_visibility(panel)

    def close_panel(self, panel: OverlayPanel) -> None:
        """Hide ``panel``, which was opened with `open_panel`."""
        self._open_panels.discard(panel)
        if self._panel_menu.panel is panel:
            self._panel_menu.close_menu()
        self._update_panel_visibility(panel)

    def is_open(self, panel: OverlayPanel) -> bool:
        """Whether ``panel``, added with ``on_demand=True``, is open."""
        return panel in self._open_panels

    def set_panel_options(self, options_for: PanelOptions) -> None:
        """Offer an options button in the menu of panels that have options.

        Args:
            options_for: Returns a function that opens the options of a
                panel, or `None` if the panel has none.
        """
        self._panel_options = options_for

    def options_for(self, panel: OverlayPanel) -> Callable[[], None] | None:
        """The function that opens the options of ``panel``, if it has options."""
        return self._panel_options(panel)

    def is_hidden_when_passive(self, panel: OverlayPanel) -> bool:
        """Whether ``panel`` is hidden in passive mode."""
        return panel.id in self._hidden_when_passive

    def set_hidden_when_passive(self, panel: OverlayPanel, hidden: bool) -> None:
        """Hide ``panel`` in passive mode, or show it again.

        In interactive mode, hidden panels are shown faded, so the user can
        show them again.
        """
        if hidden:
            self._hidden_when_passive.add(panel.id)
        else:
            self._hidden_when_passive.discard(panel.id)
        self._update_panel_visibility(panel)
        hidden_panels = self.hidden_panels
        for handler in list(self._visibility_handlers):
            handler(hidden_panels)

    def restore_hidden_panels(self, panel_ids: Iterable[str]) -> None:
        """Hide panels in passive mode, e.g. like in an earlier session.

        This also applies to panels that are added later.
        """
        self._hidden_when_passive = set(panel_ids)
        for panel in self._panels:
            self._update_panel_visibility(panel)

    def on_panels_hidden(
        self, handler: Callable[[Set[str]], None]
    ) -> Callable[[], None]:
        """Call ``handler`` with `hidden_panels` whenever the user hides or shows one.

        Returns:
            A function that removes the handler again.
        """
        self._visibility_handlers.append(handler)
        return lambda: self._visibility_handlers.remove(handler)

    def _update_panel_visibility(self, panel: OverlayPanel) -> None:
        interactive = self._mode is OverlayMode.INTERACTIVE
        if panel.on_demand:
            panel.frame.setVisible(self.is_open(panel) and interactive)
            return
        hidden = self.is_hidden_when_passive(panel)
        panel.frame.setVisible(interactive or not hidden)
        panel._set_faded(interactive and hidden)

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
        self._on_demand_column.removeWidget(panel.frame)
        self._content.removeWidget(panel.frame)
        panel._size_to_content()

    def _start_drag(self, panel: OverlayPanel) -> None:
        self._panel_menu.close_menu()
        self._release_from_layout(panel)

    def _return_to_layout(self, panel: OverlayPanel) -> None:
        self._positions.pop(panel.id, None)
        if panel is self._options_panel:
            self._content.removeWidget(panel.frame)
            self._content.addWidget(panel.frame, alignment=Qt.AlignmentFlag.AlignTop)
        else:
            # Keep the order in which the panels were added.
            column = self._on_demand_column if panel.on_demand else self._panel_column
            column.removeWidget(panel.frame)
            earlier = self._panels[: self._panels.index(panel)]
            index = sum(
                1
                for other in earlier
                if other.on_demand == panel.on_demand and not self.is_moved(other)
            )
            column.insertWidget(index, panel.frame)
        panel._size_to_layout()

    def _finish_drag(self, panel: OverlayPanel, mouse_over_panel: bool) -> None:
        self._positions[panel.id] = panel.frame.pos()
        self._report_positions()
        if mouse_over_panel:
            self._panel_menu.reopen(panel)

    def _report_positions(self) -> None:
        positions = self.panel_positions
        for handler in list(self._position_handlers):
            handler(positions)

    def _apply_size(self, panel: OverlayPanel) -> None:
        """Give ``panel`` the size the user chose for it, if they did."""
        panel._size = self._sizes.get(panel.id)
        if self.is_moved(panel):
            panel._size_to_content()
        else:
            panel._size_to_layout()

    def _start_resize(self, panel: OverlayPanel) -> None:
        self._resize_start = panel.frame.size()

    def _resize(self, panel: OverlayPanel, moved: QPoint) -> None:
        """Resize ``panel`` by ``moved``, keeping it on the overlay."""
        assert self._resize_start is not None, "Resizing starts with a press."
        corner = panel.frame.geometry().topLeft()
        largest = QSize(
            self.window.width() - corner.x(), self.window.height() - corner.y()
        )
        size = (
            QSize(
                self._resize_start.width() + moved.x(),
                self._resize_start.height() + moved.y(),
            )
            .boundedTo(largest)
            .expandedTo(panel.minimum_size())
        )
        self._sizes[panel.id] = size
        self._apply_size(panel)

    def _finish_resize(self, panel: OverlayPanel) -> None:
        self._resize_start = None
        self._report_sizes()

    def _report_sizes(self) -> None:
        sizes = self.panel_sizes
        for handler in list(self._size_handlers):
            handler(sizes)
