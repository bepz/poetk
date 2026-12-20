"""The buttons next to a panel: options, hiding, resetting and resizing."""

from collections.abc import Callable
from typing import TYPE_CHECKING, override

from PySide6.QtCore import QEvent, QObject, QPoint, QSignalBlocker, Qt, QTimer
from PySide6.QtGui import (
    QMouseEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QPushButton,
    QVBoxLayout,
)

from poetk import theme
from poetk.overlay._panel import OverlayPanel
from poetk.overlay._style import (
    _ICONS,
    _PANEL_MENU_BUTTON_SIZE,
    _PANEL_MENU_GAP,
    _PANEL_MENU_HIDE_DELAY_MS,
    _panel_menu_button_style,
)
from poetk.theme import ICON_SIZE

if TYPE_CHECKING:
    from poetk.overlay import Overlay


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
        super().__init__(theme.icon(_ICONS / "resize.svg"), "")
        self.setIconSize(ICON_SIZE)
        self.setToolTip("Drag to resize")
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        theme.style(self, _panel_menu_button_style)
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


class _PanelMenu(QFrame):
    """Buttons next to the panel under the mouse, for actions on that panel."""

    def __init__(self, overlay: Overlay) -> None:
        super().__init__(overlay.window)
        self.setObjectName("panelMenu")
        self._overlay = overlay
        self._panels: dict[QObject, OverlayPanel] = {}
        self._panel: OverlayPanel | None = None
        self._hovered: set[QObject] = set()

        self.reset_button = QPushButton(theme.icon(_ICONS / "reset.svg"), "")
        self.reset_button.setIconSize(ICON_SIZE)
        self.reset_button.setToolTip("Reset position and size")
        theme.style(self.reset_button, _panel_menu_button_style)
        self.reset_button.clicked.connect(self._reset_position)

        self.hide_button = QPushButton()
        self.hide_button.setCheckable(True)
        self.hide_button.setIconSize(ICON_SIZE)
        theme.style(self.hide_button, _panel_menu_button_style)
        self.hide_button.toggled.connect(self._set_hidden_when_passive)

        self.options_button = QPushButton(theme.icon(_ICONS / "gear.svg"), "")
        self.options_button.setIconSize(ICON_SIZE)
        self.options_button.setToolTip("Options")
        theme.style(self.options_button, _panel_menu_button_style)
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
        self.reset_button.setVisible(not panel.temporary)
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
            self.hide_button.setIcon(theme.icon(_ICONS / "eye-off.svg"))
            self.hide_button.setToolTip("Hidden in passive mode. Click to show it.")
        else:
            self.hide_button.setIcon(theme.icon(_ICONS / "eye.svg"))
            self.hide_button.setToolTip("Shown in passive mode. Click to hide it.")
