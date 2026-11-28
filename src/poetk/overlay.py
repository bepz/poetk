"""The in-game overlay and the panels tools place on it."""

from collections.abc import Callable, Sequence
from enum import Enum, auto

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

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


class OverlayPanel:
    """A region of the overlay that belongs to one tool."""

    def __init__(self, title: str) -> None:
        """Create a panel. Use `Overlay.add_panel` instead of calling this."""
        self.title = title
        self.frame = QFrame()
        self.frame.setObjectName("panel")
        self.frame.setStyleSheet(_PANEL_STYLE)
        title_label = QLabel(title)
        title_label.setObjectName("title")
        self._layout = QVBoxLayout(self.frame)
        self._layout.addWidget(title_label)
        self._widgets: list[QWidget] = []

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


class Overlay:
    """The transparent window above the game that holds the tools' panels.

    The overlay covers the primary screen and starts in passive mode.
    """

    def __init__(self) -> None:
        """Create the overlay window. Call `show` to display it."""
        self.window = QWidget()
        self.window.setWindowTitle("poetk overlay")
        self.window.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.window.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )

        self._options_button = QPushButton("\N{GEAR}")
        self._options_button.setToolTip("Options")
        self._options_button.setStyleSheet(_OPTIONS_BUTTON_STYLE)
        self._options_button.hide()

        self._panel_column = QVBoxLayout()
        self._panel_column.addStretch()

        self._options_panel = OverlayPanel("Options")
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
        content = QHBoxLayout()
        content.addLayout(self._panel_column)
        content.addStretch()
        content.addWidget(
            self._options_panel.frame, alignment=Qt.AlignmentFlag.AlignTop
        )
        layout.addLayout(content, stretch=1)

        self._opacity = 1.0
        self._mode = OverlayMode.PASSIVE
        self._mode_handlers: list[Callable[[OverlayMode], None]] = []
        self._panels: list[OverlayPanel] = []

    def show(self) -> None:
        """Show the overlay over the whole primary screen."""
        screen = QGuiApplication.primaryScreen()
        self.window.setGeometry(screen.geometry())
        self.window.show()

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
        self.window.setWindowOpacity(1.0 if self.options_visible else self._opacity)

    @property
    def mode(self) -> OverlayMode:
        """The current interaction mode."""
        return self._mode

    def set_mode(self, mode: OverlayMode) -> None:
        """Switch to ``mode`` and notify mode change handlers."""
        if mode is self._mode:
            return

        self._mode = mode
        interactive = mode is OverlayMode.INTERACTIVE
        was_visible = self.window.isVisible()
        self.window.setWindowFlag(
            Qt.WindowType.WindowTransparentForInput, not interactive
        )
        self._options_button.setVisible(interactive)
        if not interactive:
            self.hide_options()
        if was_visible:
            self.window.show()  # Changing window flags hides the window.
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

    def add_panel(self, title: str) -> OverlayPanel:
        """Add an empty panel with ``title`` and return it."""
        panel = OverlayPanel(title)
        self._panel_column.insertWidget(len(self._panels), panel.frame)
        self._panels.append(panel)
        return panel

    def remove_panel(self, panel: OverlayPanel) -> None:
        """Remove ``panel`` and its widgets from the overlay."""
        self._panels.remove(panel)
        panel.frame.deleteLater()
