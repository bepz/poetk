"""Writing text into the game: paste it, and press Enter around it if wanted.

The text goes to the system clipboard, Ctrl+V pastes it, and the clipboard
gets back what it held before.
"""

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication

from poetk import press_keys

FOCUS_DELAY_MS = 20
"""A moment for the game to take the focus back, e.g. after a menu closed."""

RESTORE_DELAY_MS = 300
"""How long the text stays on the clipboard, so the game has read it."""


class Keyboard:
    """Writes text into the window that has the focus, normally the game."""

    def write(self, text: str, *, send: bool = False) -> None:
        """Paste ``text`` right away, and give the clipboard its content back.

        Args:
            text: What to write.
            send: Press Enter before and after ``text``, e.g. to open the
                game's chat and send the text.
        """
        QTimer.singleShot(FOCUS_DELAY_MS, lambda: self._paste(text, send))

    def _paste(self, text: str, send: bool) -> None:
        clipboard = QGuiApplication.clipboard()
        previous = clipboard.text()
        clipboard.setText(text)
        if send:
            press_keys("Enter", "Ctrl+V", "Enter")
        else:
            press_keys("Ctrl+V")
        QTimer.singleShot(RESTORE_DELAY_MS, lambda: clipboard.setText(previous))
