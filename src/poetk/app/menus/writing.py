"""Writing text into the game: into its chat, or into the field with the focus.

The text goes to the system clipboard, Ctrl+V pastes it, and the clipboard
gets back what it held before.
"""

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication

from poetk.app.menus.config import CHAT_PREFIXES, COMMAND_PREFIX
from poetk.keyboard import press_keys

FOCUS_DELAY_MS = 20
"""A moment for the game to take the focus back, e.g. after a menu closed."""

RESTORE_DELAY_MS = 300
"""How long the text stays on the clipboard, so the game has read it."""

_REPLACES_PREFIX = (COMMAND_PREFIX, *filter(None, CHAT_PREFIXES.values()))


def paste_text(text: str) -> None:
    """Paste ``text`` into the field that has the focus."""
    _paste(text, "Ctrl+V")


def send_to_chat(message: str) -> None:
    """Open the game's chat, write ``message`` with its prefix, and send it."""
    # The chat opens with the prefix of the chat used last, such as "#". The game
    # replaces it by itself only with a command, or a message with another prefix.
    clear = [] if message.startswith(_REPLACES_PREFIX) else ["Ctrl+A"]
    _paste(message, "Enter", *clear, "Ctrl+V", "Enter")


def _paste(text: str, *keys: str) -> None:
    """Press ``keys`` while ``text`` is on the clipboard."""

    def paste() -> None:
        clipboard = QGuiApplication.clipboard()
        previous = clipboard.text()
        clipboard.setText(text)
        press_keys(*keys)
        QTimer.singleShot(RESTORE_DELAY_MS, lambda: clipboard.setText(previous))

    QTimer.singleShot(FOCUS_DELAY_MS, paste)
