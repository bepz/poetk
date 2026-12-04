import sys

import pytest

from poetk.app import hotkey
from poetk.app.hotkey import GlobalHotkeys
from poetk.app.hotkey import _create_backend as create_backend
from poetk.hotkeys import HotkeyError, parse_shortcut
from tests.app.conftest import FakeHotkeyBackend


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

        hotkeys.paused = True
        hotkeys.paused = True
        assert hotkeys.paused
        assert backend.shortcuts == {}

        hotkeys.paused = False
        hotkeys.paused = False
        assert not hotkeys.paused
        backend.press("Ctrl+F1")
        assert presses == [None]

    def test_hotkey_removed_while_paused_stays_gone(
        self, hotkeys: GlobalHotkeys, backend: FakeHotkeyBackend
    ) -> None:
        remove = hotkeys.add("Ctrl+F1", lambda: None)
        hotkeys.paused = True

        remove()
        hotkeys.paused = False

        assert backend.shortcuts == {}

    def test_hotkey_added_while_paused_isnt_added_twice(
        self, hotkeys: GlobalHotkeys, backend: FakeHotkeyBackend
    ) -> None:
        hotkeys.paused = True
        hotkeys.add("Ctrl+F1", lambda: None)

        hotkeys.paused = False

        assert list(backend.shortcuts.values()) == [parse_shortcut("Ctrl+F1")]

    def test_shortcut_taken_while_paused_is_logged(
        self,
        hotkeys: GlobalHotkeys,
        backend: FakeHotkeyBackend,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        hotkeys.add("Ctrl+F1", lambda: None)
        hotkeys.paused = True
        backend.register(999, parse_shortcut("Ctrl+F1"))  # Another program.

        hotkeys.paused = False

        assert "taken while poetk paused it" in caplog.text

    def test_pausing_without_windows_does_nothing(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(hotkey, "_create_backend", lambda on_activated: None)

        hotkeys = GlobalHotkeys()

        hotkeys.paused = True

        assert hotkeys.paused
