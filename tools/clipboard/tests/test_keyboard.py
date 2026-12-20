import pytest
from poetk_clipboard import keyboard
from poetk_clipboard.keyboard import Keyboard
from PySide6.QtGui import QGuiApplication
from pytestqt.qtbot import QtBot

type Pressed = list[tuple[tuple[str, ...], str]]
"""The keys that were pressed, and what the clipboard held at that moment."""


@pytest.fixture
def pressed(monkeypatch: pytest.MonkeyPatch) -> Pressed:
    pressed: Pressed = []

    def press_keys(*combinations: str) -> None:
        pressed.append((combinations, QGuiApplication.clipboard().text()))

    monkeypatch.setattr(keyboard, "press_keys", press_keys)
    return pressed


@pytest.fixture
def clipboard_before(qapp: object) -> str:
    QGuiApplication.clipboard().setText("what the player copied")
    return "what the player copied"


def test_write_pastes_and_restores_the_clipboard(
    pressed: Pressed, clipboard_before: str, qtbot: QtBot
) -> None:
    Keyboard().write("/hideout")

    qtbot.waitUntil(lambda: len(pressed) == 1)
    assert pressed == [(("Ctrl+V",), "/hideout")]
    qtbot.waitUntil(lambda: QGuiApplication.clipboard().text() == clipboard_before)


def test_send_presses_enter_around_the_text(
    pressed: Pressed, clipboard_before: str, qtbot: QtBot
) -> None:
    Keyboard().write("/hideout", send=True)

    qtbot.waitUntil(lambda: len(pressed) == 1)
    assert pressed == [(("Enter", "Ctrl+V", "Enter"), "/hideout")]
    qtbot.waitUntil(lambda: QGuiApplication.clipboard().text() == clipboard_before)
