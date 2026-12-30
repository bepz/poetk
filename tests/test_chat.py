from collections.abc import Callable
from functools import partial

import pytest
from PySide6.QtGui import QGuiApplication
from pytestqt.qtbot import QtBot

from poetk import chat
from poetk.chat import paste_text, write_to_chat

BEFORE = "what the player copied"


@pytest.fixture
def pressed(qapp: object, monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, ...]]:
    """The keys that were pressed, and then what the clipboard held."""
    QGuiApplication.clipboard().setText(BEFORE)
    pressed: list[tuple[str, ...]] = []

    def press_keys(*combinations: str) -> None:
        pressed.append((*combinations, QGuiApplication.clipboard().text()))

    monkeypatch.setattr(chat, "press_keys", press_keys)
    return pressed


@pytest.mark.parametrize(
    ("write", "text", "keys"),
    [
        (paste_text, "waystone", ("Ctrl+V",)),
        (paste_text, "/hideout", ("Ctrl+V",)),
        (write_to_chat, "/hideout", ("Enter", "Ctrl+V", "Enter")),
        (write_to_chat, "#hi", ("Enter", "Ctrl+V", "Enter")),
        (write_to_chat, "@Exile hi", ("Enter", "Ctrl+V", "Enter")),
        (write_to_chat, "hi", ("Enter", "Ctrl+A", "Ctrl+V", "Enter")),
        (partial(write_to_chat, send=False), "@Exile ", ("Enter", "Ctrl+V")),
    ],
    ids=["paste", "paste command", "command", "global", "whisper", "local", "draft"],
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
