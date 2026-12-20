import sys
from collections.abc import Sequence, Set

import pytest
from pytestqt.qtbot import QtBot

from poetk import HotkeyError, hold_keys, keyboard, press_keys
from poetk.keyboard import (
    VK_ALT,
    VK_CONTROL,
    VK_RETURN,
    VK_SHIFT,
    VK_WIN,
    KeyEvent,
)

VK_C = ord("C")
VK_D = ord("D")


class FakeBackend:
    """Records the keys instead of pressing them, while some are held."""

    def __init__(self) -> None:
        self.held: Set[int] = set()
        self.sent: list[Sequence[KeyEvent]] = []

    def is_held(self, key: int) -> bool:
        return key in self.held

    def send(self, events: Sequence[KeyEvent]) -> None:
        self.sent.append(events)


@pytest.fixture
def backend(monkeypatch: pytest.MonkeyPatch) -> FakeBackend:
    backend = FakeBackend()
    monkeypatch.setattr(keyboard, "_create_backend", lambda: backend)
    return backend


def down(*keys: int) -> list[KeyEvent]:
    return [KeyEvent(key, down=True) for key in keys]


def up(*keys: int) -> list[KeyEvent]:
    return [KeyEvent(key, down=False) for key in keys]


def test_modifiers_are_held_around_the_key(backend: FakeBackend) -> None:
    press_keys("Ctrl+Alt+C")

    assert backend.sent == [
        [*down(VK_CONTROL, VK_ALT, VK_C), *up(VK_C, VK_ALT, VK_CONTROL)]
    ]


def test_combinations_are_sent_at_once_and_in_order(backend: FakeBackend) -> None:
    press_keys("Enter", "Shift+F1")

    vk_f1 = 0x70
    assert backend.sent == [
        [
            *[*down(VK_RETURN), *up(VK_RETURN)],
            *[*down(VK_SHIFT, vk_f1), *up(vk_f1, VK_SHIFT)],
        ]
    ]


def test_held_modifiers_are_let_go_and_held_again(backend: FakeBackend) -> None:
    backend.held = {VK_SHIFT, VK_WIN, VK_D}

    press_keys("Ctrl+C")

    assert backend.sent == [
        [
            *up(VK_SHIFT),
            *[*down(VK_CONTROL, VK_C), *up(VK_C, VK_CONTROL)],
            *down(VK_SHIFT),
        ]
    ]


def test_held_key_is_let_go_so_that_it_can_be_pressed(backend: FakeBackend) -> None:
    backend.held = {VK_C}

    press_keys("C")

    assert backend.sent == [[*up(VK_C), *down(VK_C), *up(VK_C)]]


def test_held_combination_comes_up_later(backend: FakeBackend, qtbot: QtBot) -> None:
    hold_keys("Ctrl+Alt+C", 10)
    assert backend.sent == [down(VK_CONTROL, VK_ALT, VK_C)]

    qtbot.waitUntil(lambda: len(backend.sent) == 2)

    assert backend.sent[1] == up(VK_C, VK_ALT, VK_CONTROL)


def test_modifier_that_the_player_still_holds_stays_down(
    backend: FakeBackend, qtbot: QtBot
) -> None:
    backend.held = {VK_CONTROL}

    hold_keys("Ctrl+Alt+C", 10)
    qtbot.waitUntil(lambda: len(backend.sent) == 2)

    assert backend.sent == [
        [*up(VK_CONTROL), *down(VK_CONTROL, VK_ALT, VK_C)],
        up(VK_C, VK_ALT),
    ]


def test_modifier_that_the_player_let_go_of_comes_up(
    backend: FakeBackend, qtbot: QtBot
) -> None:
    backend.held = {VK_CONTROL}
    hold_keys("Ctrl+Alt+C", 10)

    backend.held = set()
    qtbot.waitUntil(lambda: len(backend.sent) == 2)

    assert backend.sent[1] == up(VK_C, VK_ALT, VK_CONTROL)


def test_other_held_modifiers_dont_get_stuck(
    backend: FakeBackend, qtbot: QtBot
) -> None:
    backend.held = {VK_SHIFT, VK_C}

    hold_keys("Ctrl+C", 10)
    qtbot.waitUntil(lambda: len(backend.sent) == 2)

    assert backend.sent == [
        [*up(VK_SHIFT, VK_C), *down(VK_CONTROL, VK_C)],
        up(VK_C, VK_CONTROL),
    ]


def test_unsupported_keys_are_refused(backend: FakeBackend) -> None:
    with pytest.raises(HotkeyError):
        press_keys("Ctrl+V", "Ctrl+Left")
    with pytest.raises(HotkeyError):
        hold_keys("Ctrl+Left", 10)

    assert backend.sent == []


def test_does_nothing_outside_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")

    press_keys("Ctrl+C")
    hold_keys("Ctrl+C", 10)

    assert keyboard._create_backend() is None
