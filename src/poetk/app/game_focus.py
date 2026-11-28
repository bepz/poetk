"""Tracks whether the game, or poetk itself, is the foreground window."""

import os
import sys
from collections.abc import Callable
from pathlib import PureWindowsPath

from PySide6.QtCore import QObject, Signal

GAME_EXECUTABLE_PREFIX = "pathofexile"
"""Covers the standalone and Steam clients of both games, e.g. PathOfExileSteam.exe."""


def keeps_overlay_visible(process_id: int, executable: str) -> bool:
    """Whether a foreground window of this process lets the overlay stay visible.

    That is the case for the game and for poetk's own windows, such as the
    overlay in interactive mode or a file dialog.
    """
    if process_id == os.getpid():
        return True
    name = PureWindowsPath(executable).name.lower()
    return name.startswith(GAME_EXECUTABLE_PREFIX)


class GameFocus(QObject):
    """Emits `changed` when the game or poetk gains or loses the foreground.

    Only Windows is supported. Elsewhere, the game always counts as focused.
    """

    changed = Signal(bool)

    def __init__(self) -> None:
        """Start watching the foreground window."""
        super().__init__()
        self._focused = True
        self._backend = _create_backend(self._update)

    @property
    def focused(self) -> bool:
        """Whether the game or poetk is the foreground window."""
        return self._focused

    def _update(self, focused: bool) -> None:
        if focused != self._focused:
            self._focused = focused
            self.changed.emit(focused)


def _create_backend(on_change: Callable[[bool], None]) -> object | None:
    if sys.platform == "win32":
        return _WindowsBackend(on_change)  # pragma: no cover - Windows only
    return None


if sys.platform == "win32":  # pragma: no cover - testing needs a faked Win32 API
    import ctypes
    from ctypes import wintypes

    _EVENT_SYSTEM_FOREGROUND = 0x0003
    _WINEVENT_OUTOFCONTEXT = 0x0000
    _PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

    _WinEventProc = ctypes.WINFUNCTYPE(
        None,
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.HWND,
        wintypes.LONG,
        wintypes.LONG,
        wintypes.DWORD,
        wintypes.DWORD,
    )

    class _WindowsBackend:
        """Listens for foreground window changes with a WinEvent hook."""

        def __init__(self, on_change: Callable[[bool], None]) -> None:
            self._on_change = on_change
            self._user32 = ctypes.WinDLL("user32", use_last_error=True)
            self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            self._user32.GetForegroundWindow.restype = wintypes.HWND
            self._user32.SetWinEventHook.restype = wintypes.HANDLE
            # Keep a reference, or the callback is garbage collected.
            self._callback = _WinEventProc(self._on_foreground_changed)
            # Out-of-context hooks are delivered through this thread's message
            # loop, which Qt runs.
            self._hook = self._user32.SetWinEventHook(
                _EVENT_SYSTEM_FOREGROUND,
                _EVENT_SYSTEM_FOREGROUND,
                None,
                self._callback,
                0,
                0,
                _WINEVENT_OUTOFCONTEXT,
            )
            on_change(self._keeps_overlay_visible(self._user32.GetForegroundWindow()))

        def _on_foreground_changed(
            self,
            hook: int,
            event: int,
            window: int,
            object_id: int,
            child_id: int,
            thread_id: int,
            time: int,
        ) -> None:
            self._on_change(self._keeps_overlay_visible(window))

        def _keeps_overlay_visible(self, window: int | None) -> bool:
            if not window:
                return False
            process_id = wintypes.DWORD()
            self._user32.GetWindowThreadProcessId(window, ctypes.byref(process_id))
            return keeps_overlay_visible(
                process_id.value, self._executable(process_id.value)
            )

        def _executable(self, process_id: int) -> str:
            process = self._kernel32.OpenProcess(
                _PROCESS_QUERY_LIMITED_INFORMATION, False, process_id
            )
            if not process:
                return ""
            try:
                path = ctypes.create_unicode_buffer(32768)
                size = wintypes.DWORD(len(path))
                self._kernel32.QueryFullProcessImageNameW(
                    process, 0, path, ctypes.byref(size)
                )
                return path.value
            finally:
                self._kernel32.CloseHandle(process)
