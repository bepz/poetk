"""Reading the item under the mouse: the game copies it to the clipboard.

The game's own shortcut, Ctrl+Alt+C, copies the item as text, with the kind and
tier of every mod. The clipboard gets back what it held before.
"""

from collections.abc import Callable

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication

from poetk import hold_keys

COPY_SHORTCUT = "Ctrl+Alt+C"
"""The game's shortcut to copy an item with the details of its mods."""

HOLD_MS = 50
"""How long to hold the shortcut. If it comes up at once, the game misses that Alt
is no longer held, and goes on showing the details of items."""

TIMEOUT_MS = 500
"""How long the game has to copy the item. It doesn't without one to copy."""


class ItemReader:
    """Has the game copy the item under the mouse, and reads it."""

    def __init__(self, on_read: Callable[[str | None], None]) -> None:
        """Create a reader.

        Args:
            on_read: Called with the text of the item after each `read`, or with
                `None` if the game copied nothing.
        """
        self._on_read = on_read
        self._clipboard = QGuiApplication.clipboard()
        self._previous = ""
        self._timeout = QTimer(singleShot=True, interval=TIMEOUT_MS)
        self._timeout.timeout.connect(self._give_up)

    def read(self) -> None:
        """Copy the item. Does nothing while the one before is being read."""
        if self._timeout.isActive():
            return
        self._previous = self._clipboard.text()
        self._clipboard.dataChanged.connect(self._copied)
        self._timeout.start()
        hold_keys(COPY_SHORTCUT, HOLD_MS)

    def stop(self) -> None:
        """Stop waiting for the game, so that nothing else is taken for an item."""
        if self._timeout.isActive():
            self._timeout.stop()
            self._clipboard.dataChanged.disconnect(self._copied)

    def _copied(self) -> None:
        text = self._clipboard.text()
        if not text:
            return  # Emptied first, the text follows.
        self.stop()
        previous = self._previous
        # Only after Qt is done with the change that it is telling about.
        QTimer.singleShot(0, lambda: self._clipboard.setText(previous))
        self._on_read(text.replace("\r\n", "\n"))

    def _give_up(self) -> None:
        self._clipboard.dataChanged.disconnect(self._copied)
        self._on_read(None)
