"""Keyboard shortcuts that work system-wide, even while the game has focus."""

import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence

from poetk.tool import HotkeyError

logger = logging.getLogger(__name__)

# Modifier flags of the Win32 RegisterHotKey function.
MOD_ALT = 0x1
MOD_CONTROL = 0x2
MOD_SHIFT = 0x4
MOD_WIN = 0x8

_MODIFIERS = {
    Qt.KeyboardModifier.AltModifier: MOD_ALT,
    Qt.KeyboardModifier.ControlModifier: MOD_CONTROL,
    Qt.KeyboardModifier.ShiftModifier: MOD_SHIFT,
    Qt.KeyboardModifier.MetaModifier: MOD_WIN,
}


@dataclass(frozen=True)
class Shortcut:
    """A key combination in Win32 terms."""

    modifiers: int
    virtual_key: int


def parse_shortcut(text: str) -> Shortcut:
    """Parse a shortcut like ``"Ctrl+Shift+Space"``.

    Supported keys are letters, digits, Space, and F1 to F24.

    Raises:
        ValueError: If ``text`` is not a single supported key combination.
    """
    sequence = QKeySequence(text)
    if sequence.count() != 1:
        raise ValueError(f"Not a single key combination: {text!r}")

    combination = sequence[0]  # ty: ignore[not-subscriptable] - missing in PySide6 stubs
    modifiers = 0
    for qt_modifier, win_modifier in _MODIFIERS.items():
        if combination.keyboardModifiers() & qt_modifier:
            modifiers |= win_modifier
    return Shortcut(modifiers, _virtual_key(combination.key(), text))


def _virtual_key(key: Qt.Key, text: str) -> int:
    code = key.value
    is_letter = Qt.Key.Key_A.value <= code <= Qt.Key.Key_Z.value
    is_digit = Qt.Key.Key_0.value <= code <= Qt.Key.Key_9.value
    if is_letter or is_digit or key == Qt.Key.Key_Space:
        return code  # Qt and Win32 use the same codes for these keys.
    if Qt.Key.Key_F1.value <= code <= Qt.Key.Key_F24.value:
        return 0x70 + code - Qt.Key.Key_F1.value
    raise ValueError(f"Unsupported key in shortcut: {text!r}")


class _Backend(Protocol):
    def register(self, hotkey_id: int, shortcut: Shortcut) -> bool:
        """Listen for ``shortcut`` and report it as ``hotkey_id``."""

    def unregister(self, hotkey_id: int) -> None:
        """Stop listening for the shortcut registered as ``hotkey_id``."""


class GlobalHotkeys:
    """Calls a handler when its shortcut is pressed anywhere.

    Only Windows is supported. Elsewhere, `add` raises `HotkeyError`.
    """

    def __init__(self) -> None:
        """Create the hotkeys. Call `add` to listen for a shortcut."""
        self._backend = _create_backend(self._activate)
        self._hotkeys: dict[int, tuple[Shortcut, Callable[[], None]]] = {}
        self._registered: set[int] = set()
        self._next_id = 1

    def add(self, shortcut: str, handler: Callable[[], None]) -> Callable[[], None]:
        """Call ``handler`` whenever ``shortcut``, e.g. ``"Ctrl+F1"``, is pressed.

        Returns:
            A function that removes the hotkey. Calling it again does nothing.

        Raises:
            HotkeyError: If ``shortcut`` is invalid, global shortcuts aren't
                supported, or another program uses ``shortcut``.
        """
        try:
            parsed = parse_shortcut(shortcut)
        except ValueError as error:
            raise HotkeyError(f"Invalid shortcut {shortcut!r}.") from error
        if self._backend is None:
            raise HotkeyError("Global shortcuts are only supported on Windows.")
        hotkey_id = self._next_id
        self._next_id += 1
        if not self._backend.register(hotkey_id, parsed):
            raise HotkeyError(f"The shortcut {shortcut!r} is already in use.")
        self._hotkeys[hotkey_id] = (parsed, handler)
        self._registered.add(hotkey_id)
        return lambda: self._remove(hotkey_id)

    def set_paused(self, paused: bool) -> None:
        """Let go of all shortcuts while ``paused``, and take them back after.

        While the user records a hotkey in the options, the keys they press
        must reach the options rather than trigger a hotkey.
        """
        if self._backend is None:
            return
        if paused:
            for hotkey_id in self._registered:
                self._backend.unregister(hotkey_id)
            self._registered.clear()
            return
        for hotkey_id, (shortcut, _handler) in self._hotkeys.items():
            if hotkey_id in self._registered:
                continue
            if self._backend.register(hotkey_id, shortcut):
                self._registered.add(hotkey_id)
            else:
                logger.warning("A global shortcut was taken while poetk paused it.")

    def _remove(self, hotkey_id: int) -> None:
        if self._hotkeys.pop(hotkey_id, None) is None:
            return
        if hotkey_id in self._registered:
            assert self._backend is not None  # Only a backend registers hotkeys.
            self._backend.unregister(hotkey_id)
            self._registered.discard(hotkey_id)

    def _activate(self, hotkey_id: int) -> None:
        if hotkey := self._hotkeys.get(hotkey_id):
            hotkey[1]()


def _create_backend(on_activated: Callable[[int], None]) -> _Backend | None:
    if sys.platform == "win32":
        return _WindowsBackend(on_activated)  # pragma: no cover - Windows only
    return None


if sys.platform == "win32":  # pragma: no cover - testing needs a faked Win32 API
    import ctypes
    from ctypes import wintypes
    from typing import override

    from PySide6.QtCore import QAbstractNativeEventFilter, QByteArray, QCoreApplication

    _WM_HOTKEY = 0x0312
    _MOD_NOREPEAT = 0x4000

    class _WindowsBackend(QAbstractNativeEventFilter):
        """Registers hotkeys with Windows and listens for WM_HOTKEY."""

        def __init__(self, on_activated: Callable[[int], None]) -> None:
            super().__init__()
            self._on_activated = on_activated
            self._user32 = ctypes.WinDLL("user32", use_last_error=True)
            app = QCoreApplication.instance()
            assert app is not None, "Create the QApplication first."
            app.installNativeEventFilter(self)

        def register(self, hotkey_id: int, shortcut: Shortcut) -> bool:
            registered = bool(
                self._user32.RegisterHotKey(
                    None,
                    hotkey_id,
                    shortcut.modifiers | _MOD_NOREPEAT,
                    shortcut.virtual_key,
                )
            )
            if not registered:
                logger.warning(
                    "Could not register a global shortcut (error %d).",
                    ctypes.get_last_error(),
                )
            return registered

        def unregister(self, hotkey_id: int) -> None:
            self._user32.UnregisterHotKey(None, hotkey_id)

        @override
        def nativeEventFilter(
            self,
            eventType: QByteArray | bytes | bytearray | memoryview,
            message: int,
        ) -> tuple[bool, int]:
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == _WM_HOTKEY:
                self._on_activated(msg.wParam)
                return True, 0
            return False, 0
