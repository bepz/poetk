"""Writing text into the game: paste it, and press Enter around it if wanted.

The text goes to the system clipboard, Ctrl+V pastes it, and the clipboard
gets back what it held before. Keys are pressed with Windows' ``SendInput``;
elsewhere, writing does nothing.
"""

import sys
from collections.abc import Callable, Sequence
from typing import Protocol

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication

VK_RETURN = 0x0D
VK_CONTROL = 0x11
VK_V = 0x56

STEP_DELAY_MS = 60
"""Time between the steps, so the game can follow, e.g. open its chat."""

FOCUS_DELAY_MS = 120
"""Time to wait first, so the game has the focus back, e.g. after a menu."""


class _Backend(Protocol):
    def press(self, keys: Sequence[int]) -> None:
        """Press ``keys`` together, e.g. Ctrl and V, and let go of them."""


class Keyboard:
    """Writes text into the window that has the focus, normally the game."""

    def __init__(self) -> None:
        """Use the system's keyboard, if poetk can press keys on it."""
        self._backend = _create_backend()

    def write(self, text: str, *, send: bool = False) -> None:
        """Paste ``text`` soon, then give the clipboard its content back.

        Args:
            text: What to write.
            send: Press Enter before and after ``text``, e.g. to open the
                game's chat and send the text.
        """
        clipboard = QGuiApplication.clipboard()
        previous = clipboard.text()
        steps: list[Callable[[], None]] = []
        if send:
            steps.append(lambda: self._press(VK_RETURN))
        steps.append(lambda: clipboard.setText(text))
        steps.append(lambda: self._press(VK_CONTROL, VK_V))
        if send:
            steps.append(lambda: self._press(VK_RETURN))
        steps.append(lambda: clipboard.setText(previous))
        self._run(steps, FOCUS_DELAY_MS)

    def _press(self, *keys: int) -> None:
        if self._backend is not None:
            self._backend.press(keys)

    def _run(self, steps: list[Callable[[], None]], delay: int) -> None:
        if steps:
            step, *rest = steps
            QTimer.singleShot(delay, lambda: (step(), self._run(rest, STEP_DELAY_MS)))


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

        def press(self, keys: Sequence[int]) -> None:
            events = [self._event(key, 0) for key in keys]
            events += [self._event(key, _KEYEVENTF_KEYUP) for key in reversed(keys)]
            array = (_Input * len(events))(*events)
            self._user32.SendInput(len(events), array, ctypes.sizeof(_Input))

        @staticmethod
        def _event(key: int, flags: int) -> _Input:
            event = _Input(type=_INPUT_KEYBOARD)
            event.union.ki = _KeyboardInput(wVk=key, dwFlags=flags)
            return event
