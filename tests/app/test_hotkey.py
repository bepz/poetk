import sys

import pytest

from poetk.app import hotkey
from poetk.app.hotkey import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_SHIFT,
    MOD_WIN,
    GlobalHotkeys,
    Shortcut,
    parse_shortcut,
)
from poetk.app.hotkey import _create_backend as create_backend
from poetk.tool import HotkeyError
from tests.app.conftest import FakeHotkeyBackend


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


@pytest.fixture
def backend(hotkey_backends: list[FakeHotkeyBackend]) -> FakeHotkeyBackend:
    return hotkey_backends[0]


@pytest.fixture
def hotkeys(hotkey_backends: list[FakeHotkeyBackend]) -> GlobalHotkeys:
    return GlobalHotkeys()


def test_pressed_shortcut_calls_its_handler(
    hotkeys: GlobalHotkeys, backend: FakeHotkeyBackend
) -> None:
    presses: list[str] = []
    hotkeys.add("Ctrl+F1", lambda: presses.append("F1"))
    hotkeys.add("Ctrl+F2", lambda: presses.append("F2"))

    backend.press("Ctrl+F2")
    backend.press("Ctrl+F1")

    assert presses == ["F2", "F1"]


def test_removed_hotkey_is_unregistered(
    hotkeys: GlobalHotkeys, backend: FakeHotkeyBackend
) -> None:
    presses: list[None] = []
    remove = hotkeys.add("Ctrl+F1", lambda: presses.append(None))
    hotkey_id = next(iter(backend.shortcuts))

    remove()
    remove()
    backend.on_activated(hotkey_id)

    assert backend.shortcuts == {}
    assert presses == []


def test_shortcut_in_use_is_rejected(
    hotkeys: GlobalHotkeys, backend: FakeHotkeyBackend
) -> None:
    hotkeys.add("Ctrl+F1", lambda: None)

    with pytest.raises(HotkeyError, match=r"'Ctrl\+F1' is already in use"):
        hotkeys.add("Ctrl+F1", lambda: None)


def test_invalid_shortcut_is_rejected(hotkeys: GlobalHotkeys) -> None:
    with pytest.raises(HotkeyError, match=r"Invalid shortcut 'Ctrl\+Home'"):
        hotkeys.add("Ctrl+Home", lambda: None)


def test_no_backend_outside_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")

    assert create_backend(lambda hotkey_id: None) is None


def test_hotkeys_need_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hotkey, "_create_backend", lambda on_activated: None)

    with pytest.raises(HotkeyError, match="only supported on Windows"):
        GlobalHotkeys().add("Ctrl+F1", lambda: None)


class TestPausing:
    def test_paused_hotkeys_let_go_of_their_shortcuts(
        self, hotkeys: GlobalHotkeys, backend: FakeHotkeyBackend
    ) -> None:
        presses: list[None] = []
        hotkeys.add("Ctrl+F1", lambda: presses.append(None))

        hotkeys.set_paused(True)
        hotkeys.set_paused(True)
        assert backend.shortcuts == {}

        hotkeys.set_paused(False)
        hotkeys.set_paused(False)
        backend.press("Ctrl+F1")
        assert presses == [None]

    def test_hotkey_removed_while_paused_stays_gone(
        self, hotkeys: GlobalHotkeys, backend: FakeHotkeyBackend
    ) -> None:
        remove = hotkeys.add("Ctrl+F1", lambda: None)
        hotkeys.set_paused(True)

        remove()
        hotkeys.set_paused(False)

        assert backend.shortcuts == {}

    def test_hotkey_added_while_paused_isnt_added_twice(
        self, hotkeys: GlobalHotkeys, backend: FakeHotkeyBackend
    ) -> None:
        hotkeys.set_paused(True)
        hotkeys.add("Ctrl+F1", lambda: None)

        hotkeys.set_paused(False)

        assert list(backend.shortcuts.values()) == [parse_shortcut("Ctrl+F1")]

    def test_shortcut_taken_while_paused_is_logged(
        self,
        hotkeys: GlobalHotkeys,
        backend: FakeHotkeyBackend,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        hotkeys.add("Ctrl+F1", lambda: None)
        hotkeys.set_paused(True)
        backend.register(999, parse_shortcut("Ctrl+F1"))  # Another program.

        hotkeys.set_paused(False)

        assert "taken while poetk paused it" in caplog.text

    def test_pausing_without_windows_does_nothing(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(hotkey, "_create_backend", lambda on_activated: None)

        GlobalHotkeys().set_paused(True)
