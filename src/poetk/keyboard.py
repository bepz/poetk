"""Pressing keys for the player, so that the game does something.

Keys are pressed with Windows' ``SendInput``, all at once, so they arrive in
order and without gaps.
"""

import sys
from collections.abc import Sequence, Set
from dataclasses import dataclass
from typing import Protocol

from poetk.hotkeys import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_SHIFT,
    MOD_WIN,
    Shortcut,
    parse_shortcut,
)

VK_RETURN = 0x0D
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_ALT = 0x12
VK_WIN = 0x5B

_ENTER = "Enter"
_MODIFIER_KEYS = {
    MOD_CONTROL: VK_CONTROL,
    MOD_ALT: VK_ALT,
    MOD_SHIFT: VK_SHIFT,
    MOD_WIN: VK_WIN,
}
# The Windows key isn't among them: let go on its own, it opens the start menu.
_HELD_WITH_OTHERS = frozenset({VK_CONTROL, VK_ALT, VK_SHIFT})


@dataclass(frozen=True)
class KeyEvent:
    """A key that goes down or up, by its Win32 virtual key."""

    key: int
    down: bool


class _Backend(Protocol):
    def is_held(self, key: int) -> bool:
        """Whether the player holds ``key`` down."""

    def send(self, events: Sequence[KeyEvent]) -> None:
        """Send all ``events`` to the system at once."""


def press_keys(*combinations: str) -> None:
    """Press key combinations, one after another, like the player would.

    They go to the program that has the focus, so check
    `ToolContext.game_focused` first. Keys that the player still holds, such as
    those of the hotkey that called the tool, don't get in the way.

    Only Windows is supported. Elsewhere, this does nothing.

    Args:
        *combinations: What to press, such as ``"Ctrl+V"``: modifiers plus a
            key, like a `Hotkey`, or ``"Enter"``.

    Raises:
        HotkeyError: If one of ``combinations`` isn't a supported combination.
    """
    shortcuts = [_parse(combination) for combination in combinations]
    backend = _create_backend()
    if backend is None:
        return
    keys = _HELD_WITH_OTHERS.union(shortcut.virtual_key for shortcut in shortcuts)
    held = {key for key in keys if backend.is_held(key)}
    backend.send(_events(shortcuts, held))


def _parse(combination: str) -> Shortcut:
    if combination == _ENTER:
        return Shortcut(modifiers=0, virtual_key=VK_RETURN)
    return parse_shortcut(combination)


def _events(shortcuts: Sequence[Shortcut], held: Set[int]) -> Sequence[KeyEvent]:
    """Press ``shortcuts`` as if no key was ``held``, and hold modifiers again."""
    events = [KeyEvent(key, down=False) for key in sorted(held)]
    for shortcut in shortcuts:
        keys = [
            key
            for modifier, key in _MODIFIER_KEYS.items()
            if shortcut.modifiers & modifier
        ]
        keys.append(shortcut.virtual_key)
        events += [KeyEvent(key, down=True) for key in keys]
        events += [KeyEvent(key, down=False) for key in reversed(keys)]
    # The player can press a hotkey again without letting go of its modifiers.
    events += [KeyEvent(key, down=True) for key in sorted(held & _HELD_WITH_OTHERS)]
    return events


def _create_backend() -> _Backend | None:
    if sys.platform == "win32":
        return _WindowsBackend()  # pragma: no cover - Windows only
    return None


if sys.platform == "win32":  # pragma: no cover - presses real keys
    import ctypes
    from ctypes import wintypes

    _INPUT_KEYBOARD = 1
    _KEYEVENTF_KEYUP = 0x2
    _HELD = 0x8000

    class _KeyboardInput(ctypes.Structure):
        _fields_ = (
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        )

    class _MouseInput(ctypes.Structure):
        # Part of the union only so that it has the size Windows expects.
        _fields_ = (
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        )

    class _InputUnion(ctypes.Union):
        _fields_ = (("ki", _KeyboardInput), ("mi", _MouseInput))

    class _Input(ctypes.Structure):
        _fields_ = (("type", wintypes.DWORD), ("union", _InputUnion))

    class _WindowsBackend:
        def __init__(self) -> None:
            self._user32 = ctypes.WinDLL("user32", use_last_error=True)

        def is_held(self, key: int) -> bool:
            return bool(self._user32.GetAsyncKeyState(key) & _HELD)

        def send(self, events: Sequence[KeyEvent]) -> None:
            array = (_Input * len(events))(*(self._input(event) for event in events))
            self._user32.SendInput(len(events), array, ctypes.sizeof(_Input))

        @staticmethod
        def _input(event: KeyEvent) -> _Input:
            result = _Input(type=_INPUT_KEYBOARD)
            flags = 0 if event.down else _KEYEVENTF_KEYUP
            result.union.ki = _KeyboardInput(wVk=event.key, dwFlags=flags)
            return result
