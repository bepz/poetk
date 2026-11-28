import sys
from collections.abc import Callable

import pytest
from pytestqt.qtbot import QtBot

from poetk.app import hotkey
from poetk.app.hotkey import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_SHIFT,
    MOD_WIN,
    GlobalHotkey,
    Shortcut,
    parse_shortcut,
)


@pytest.mark.parametrize(
    ("text", "shortcut"),
    [
        ("Ctrl+Shift+Space", Shortcut(MOD_CONTROL | MOD_SHIFT, 0x20)),
        ("Alt+A", Shortcut(MOD_ALT, ord("A"))),
        ("Meta+5", Shortcut(MOD_WIN, ord("5"))),
        ("F1", Shortcut(0, 0x70)),
        ("Ctrl+F12", Shortcut(MOD_CONTROL, 0x7B)),
    ],
)
def test_parse_shortcut(text: str, shortcut: Shortcut) -> None:
    assert parse_shortcut(text) == shortcut


@pytest.mark.parametrize("text", ["", "Ctrl+A, B", "Ctrl+Home", "not a shortcut"])
def test_parse_shortcut_rejects(text: str) -> None:
    with pytest.raises(ValueError):
        parse_shortcut(text)


def test_register_rejects_invalid_shortcut(
    qtbot: QtBot, caplog: pytest.LogCaptureFixture
) -> None:
    assert not GlobalHotkey().register("Ctrl+Home")
    assert "Invalid toggle shortcut 'Ctrl+Home'." in caplog.text


def test_no_backend_outside_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")

    assert hotkey._create_backend(lambda: None) is None


def test_register_needs_windows(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(hotkey, "_create_backend", lambda on_activated: None)

    assert not GlobalHotkey().register("Ctrl+Shift+Space")
    assert "only supported on Windows" in caplog.text


class FakeBackend:
    def __init__(self, on_activated: Callable[[], None]) -> None:
        self.on_activated = on_activated
        self.shortcuts: list[Shortcut] = []

    def register(self, shortcut: Shortcut) -> bool:
        self.shortcuts.append(shortcut)
        return True


def test_register_passes_shortcut_to_backend(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    backend: FakeBackend | None = None

    def create_backend(on_activated: Callable[[], None]) -> FakeBackend:
        nonlocal backend
        backend = FakeBackend(on_activated)
        return backend

    monkeypatch.setattr(hotkey, "_create_backend", create_backend)
    global_hotkey = GlobalHotkey()
    assert backend is not None
    activations: list[None] = []
    global_hotkey.activated.connect(lambda: activations.append(None))

    assert global_hotkey.register("Ctrl+Shift+Space")
    backend.on_activated()

    assert backend.shortcuts == [Shortcut(MOD_CONTROL | MOD_SHIFT, 0x20)]
    assert activations == [None]
