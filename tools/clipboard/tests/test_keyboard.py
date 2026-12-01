import sys
from collections.abc import Sequence

import pytest
from poetk_clipboard import keyboard
from poetk_clipboard.keyboard import VK_CONTROL, VK_RETURN, VK_V, Keyboard
from PySide6.QtGui import QGuiApplication
from pytestqt.qtbot import QtBot


class FakeBackend:
    """Records what is pressed, and what the clipboard held at that moment."""

    def __init__(self) -> None:
        self.pressed: list[tuple[list[tuple[int, ...]], str]] = []

    def press(self, combinations: Sequence[Sequence[int]]) -> None:
        keys = [tuple(combination) for combination in combinations]
        self.pressed.append((keys, QGuiApplication.clipboard().text()))


@pytest.fixture
def backend(monkeypatch: pytest.MonkeyPatch) -> FakeBackend:
    backend = FakeBackend()
    monkeypatch.setattr(keyboard, "_create_backend", lambda: backend)
    return backend


@pytest.fixture
def clipboard_before(qapp: object) -> str:
    QGuiApplication.clipboard().setText("what the player copied")
    return "what the player copied"


def test_write_pastes_and_restores_the_clipboard(
    backend: FakeBackend, clipboard_before: str, qtbot: QtBot
) -> None:
    Keyboard().write("/hideout")

    qtbot.waitUntil(lambda: len(backend.pressed) == 1)
    assert backend.pressed == [([(VK_CONTROL, VK_V)], "/hideout")]
    qtbot.waitUntil(lambda: QGuiApplication.clipboard().text() == clipboard_before)


def test_send_presses_enter_around_the_text(
    backend: FakeBackend, clipboard_before: str, qtbot: QtBot
) -> None:
    Keyboard().write("/hideout", send=True)

    qtbot.waitUntil(lambda: len(backend.pressed) == 1)
    assert backend.pressed == [
        ([(VK_RETURN,), (VK_CONTROL, VK_V), (VK_RETURN,)], "/hideout")
    ]
    qtbot.waitUntil(lambda: QGuiApplication.clipboard().text() == clipboard_before)


def test_without_backend_only_the_clipboard_changes(
    monkeypatch: pytest.MonkeyPatch, clipboard_before: str, qtbot: QtBot
) -> None:
    monkeypatch.setattr(keyboard, "_create_backend", lambda: None)

    Keyboard().write("/hideout")

    qtbot.waitUntil(lambda: QGuiApplication.clipboard().text() == "/hideout")
    qtbot.waitUntil(lambda: QGuiApplication.clipboard().text() == clipboard_before)


def test_no_backend_outside_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")

    assert keyboard._create_backend() is None
