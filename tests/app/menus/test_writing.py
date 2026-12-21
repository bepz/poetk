from collections.abc import Callable

import pytest
from PySide6.QtGui import QGuiApplication
from pytestqt.qtbot import QtBot

from poetk.app.menus import writing
from poetk.app.menus.writing import paste_text, send_to_chat

BEFORE = "what the player copied"


@pytest.fixture
def pressed(qapp: object, monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, ...]]:
    """The keys that were pressed, and then what the clipboard held."""
    QGuiApplication.clipboard().setText(BEFORE)
    pressed: list[tuple[str, ...]] = []

    def press_keys(*combinations: str) -> None:
        pressed.append((*combinations, QGuiApplication.clipboard().text()))

    monkeypatch.setattr(writing, "press_keys", press_keys)
    return pressed


@pytest.mark.parametrize(
    ("write", "text", "keys"),
    [
        (paste_text, "waystone", ("Ctrl+V",)),
        (paste_text, "/hideout", ("Ctrl+V",)),
        (send_to_chat, "/hideout", ("Enter", "Ctrl+V", "Enter")),
        (send_to_chat, "#hi", ("Enter", "Ctrl+V", "Enter")),
        (send_to_chat, "@Exile hi", ("Enter", "Ctrl+V", "Enter")),
        (send_to_chat, "hi", ("Enter", "Ctrl+A", "Ctrl+V", "Enter")),
    ],
    ids=["paste", "paste command", "command", "global", "whisper", "local"],
)
def test_presses_the_keys_and_restores_the_clipboard(
    pressed: list[tuple[str, ...]],
    qtbot: QtBot,
    write: Callable[[str], None],
    text: str,
    keys: tuple[str, ...],
) -> None:
    write(text)

    qtbot.waitUntil(lambda: pressed == [(*keys, text)])
    qtbot.waitUntil(lambda: QGuiApplication.clipboard().text() == BEFORE)
