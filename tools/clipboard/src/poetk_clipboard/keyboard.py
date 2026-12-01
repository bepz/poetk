"""Writing text into the game: paste it, and press Enter around it if wanted.

The text goes to the system clipboard, Ctrl+V pastes it, and the clipboard
gets back what it held before. Keys are pressed with Windows' ``SendInput``,
all at once so they arrive in order without gaps; elsewhere, only the
clipboard changes.
"""

import sys
from collections.abc import Sequence
from typing import Protocol

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication

VK_RETURN = 0x0D
VK_CONTROL = 0x11
VK_V = 0x56

FOCUS_DELAY_MS = 20
"""A moment for the game to take the focus back, e.g. after a menu closed."""

RESTORE_DELAY_MS = 300
"""How long the text stays on the clipboard, so the game has read it."""


class _Backend(Protocol):
    def press(self, combinations: Sequence[Sequence[int]]) -> None:
        """Press each combination of keys, e.g. Ctrl and V, one after another.

        All of them go to the system at once, so they arrive in order and
        without gaps.
        """


class Keyboard:
    """Writes text into the window that has the focus, normally the game."""

    def __init__(self) -> None:
        """Use the system's keyboard, if poetk can press keys on it."""
        self._backend = _create_backend()

    def write(self, text: str, *, send: bool = False) -> None:
        """Paste ``text`` right away, and give the clipboard its content back.

        Args:
            text: What to write.
            send: Press Enter before and after ``text``, e.g. to open the
                game's chat and send the text.
        """
        QTimer.singleShot(FOCUS_DELAY_MS, lambda: self._paste(text, send))

    def _paste(self, text: str, send: bool) -> None:
        clipboard = QGuiApplication.clipboard()
        previous = clipboard.text()
        clipboard.setText(text)
        paste = (VK_CONTROL, VK_V)
        keys = [(VK_RETURN,), paste, (VK_RETURN,)] if send else [paste]
        if self._backend is not None:
            self._backend.press(keys)
        QTimer.singleShot(RESTORE_DELAY_MS, lambda: clipboard.setText(previous))


def _create_backend() -> _Backend | None:
    if sys.platform == "win32":
        return _WindowsBackend()  # pragma: no cover - Windows only
    return None


if sys.platform == "win32":  # pragma: no cover - presses real keys
    import ctypes
    from ctypes import wintypes

    _INPUT_KEYBOARD = 1
    _KEYEVENTF_KEYUP = 0x2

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

        def press(self, combinations: Sequence[Sequence[int]]) -> None:
            events: list[_Input] = []
            for keys in combinations:
                events += [self._event(key, 0) for key in keys]
                events += [self._event(key, _KEYEVENTF_KEYUP) for key in reversed(keys)]
            array = (_Input * len(events))(*events)
            self._user32.SendInput(len(events), array, ctypes.sizeof(_Input))

        @staticmethod
        def _event(key: int, flags: int) -> _Input:
            event = _Input(type=_INPUT_KEYBOARD)
            event.union.ki = _KeyboardInput(wVk=key, dwFlags=flags)
            return event
