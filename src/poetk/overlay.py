"""The in-game overlay and the panels tools place on it."""

from collections.abc import Callable, Sequence
from enum import Enum, auto

from PySide6.QtWidgets import QLabel, QWidget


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

    @property
    def widgets(self) -> Sequence[QWidget]:
        """The widgets on this panel, in the order they were added."""
        raise NotImplementedError

    def add_label(self, text: str = "") -> QLabel:
        """Add a text label to the panel and return it for later updates."""
        raise NotImplementedError

    def add_widget(self, widget: QWidget) -> None:
        """Add any Qt widget to the panel."""
        raise NotImplementedError

    def clear(self) -> None:
        """Remove all widgets from the panel."""
        raise NotImplementedError


class Overlay:
    """The transparent window above the game that holds the tools' panels.

    The overlay starts in passive mode.
    """

    @property
    def mode(self) -> OverlayMode:
        """The current interaction mode."""
        raise NotImplementedError

    def set_mode(self, mode: OverlayMode) -> None:
        """Switch to ``mode`` and notify mode change handlers."""
        raise NotImplementedError

    def toggle_mode(self) -> None:
        """Switch between passive and interactive mode."""
        raise NotImplementedError

    def on_mode_changed(
        self, handler: Callable[[OverlayMode], None]
    ) -> Callable[[], None]:
        """Call ``handler`` with the new mode whenever it changes.

        Returns:
            A function that removes the handler again.
        """
        raise NotImplementedError

    @property
    def panels(self) -> Sequence[OverlayPanel]:
        """The panels currently on the overlay, in the order they were added."""
        raise NotImplementedError

    def add_panel(self, title: str) -> OverlayPanel:
        """Add an empty panel with ``title`` and return it."""
        raise NotImplementedError

    def remove_panel(self, panel: OverlayPanel) -> None:
        """Remove ``panel`` and its widgets from the overlay."""
        raise NotImplementedError
