"""Writing text into the game: into its chat, or into the field with the focus.

The text goes to the system clipboard, Ctrl+V pastes it, and the clipboard
gets back what it held before.
"""

from collections.abc import Mapping
from enum import StrEnum

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication

from poetk.keyboard import press_keys


class Chat(StrEnum):
    """Where a message in the game's chat goes."""

    LOCAL = "local"
    GLOBAL = "global"
    TRADE = "trade"
    PARTY = "party"
    GUILD = "guild"
    WHISPER = "whisper"


CHAT_PREFIXES: Mapping[Chat, str] = {
    Chat.LOCAL: "",
    Chat.GLOBAL: "#",
    Chat.TRADE: "$",
    Chat.PARTY: "%",
    Chat.GUILD: "&",
    Chat.WHISPER: "@",
}
"""What a message starts with for the game to send it to a chat."""

COMMAND_PREFIX = "/"

FOCUS_DELAY_MS = 20
"""A moment for the game to take the focus back, e.g. after a menu closed."""

RESTORE_DELAY_MS = 300
"""How long the text stays on the clipboard, so the game has read it."""

_REPLACES_PREFIX = (COMMAND_PREFIX, *filter(None, CHAT_PREFIXES.values()))


def paste_text(text: str) -> None:
    """Paste ``text`` into the field that has the focus."""
    _paste(text, "Ctrl+V")


def write_to_chat(message: str, *, send: bool = True) -> None:
    """Open the game's chat, and write ``message`` with its prefix.

    Args:
        message: What to write, e.g. ``/hideout`` or ``@Exile hi``.
        send: Whether to send it too, or leave that to the player.
    """
    # The chat opens with the prefix of the chat used last, such as "#". The game
    # replaces it by itself only with a command, or a message with another prefix.
    clear = [] if message.startswith(_REPLACES_PREFIX) else ["Ctrl+A"]
    submit = ["Enter"] if send else []
    _paste(message, "Enter", *clear, "Ctrl+V", *submit)


def _paste(text: str, *keys: str) -> None:
    """Press ``keys`` while ``text`` is on the clipboard."""

    def paste() -> None:
        clipboard = QGuiApplication.clipboard()
        previous = clipboard.text()
        clipboard.setText(text)
        press_keys(*keys)
        QTimer.singleShot(RESTORE_DELAY_MS, lambda: clipboard.setText(previous))

    QTimer.singleShot(FOCUS_DELAY_MS, paste)
