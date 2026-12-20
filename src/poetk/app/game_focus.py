"""Tracks whether the game is the foreground window, so the overlay shows."""

import logging
import os
import sys
from collections.abc import Callable
from pathlib import PureWindowsPath
from typing import Protocol

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QScreen

logger = logging.getLogger(__name__)

GAME_EXECUTABLE_PREFIX = "pathofexile"
"""Covers the standalone and Steam clients of both games, e.g. PathOfExileSteam.exe."""


def overlay_visibility(process_id: int, executable: str) -> bool | None:
    """Whether a foreground window of this process shows or hides the overlay.

    The game shows it, and other programs hide it. poetk's own windows, such
    as the overlay in interactive mode, a file dialog or the tray menu, leave
    it as it is: shown if the user came from the game, hidden otherwise.

    Returns:
        `True` to show the overlay, `False` to hide it, `None` to keep it.
    """
    if process_id == os.getpid():
        return None
    name = PureWindowsPath(executable).name.lower()
    return name.startswith(GAME_EXECUTABLE_PREFIX)


class _Backend(Protocol):
    def return_to_game(self) -> None: ...

    def game_screen(self) -> QScreen | None: ...


class GameFocus(QObject):
    """Emits `changed` when the game gains or loses the foreground.

    Switching to one of poetk's own windows changes nothing, see
    `overlay_visibility`.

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
        """Whether the game was the last foreground window other than poetk's."""
        return self._focused

    @property
    def screen(self) -> QScreen | None:
        """The screen that shows the game, or `None` if that isn't known.

        It isn't known outside Windows, or before the game had focus.
        """
        return None if self._backend is None else self._backend.game_screen()

    def return_to_game(self) -> None:
        """Bring the game back to the foreground if one of poetk's windows has it.

        For example after a click on the overlay, which takes the foreground
        from the game. If the user switched to another program, it stays in
        the foreground.
        """
        if self._backend is not None:
            self._backend.return_to_game()

    def _update(self, focused: bool | None) -> None:
        if focused is not None and focused != self._focused:
            self._focused = focused
            logger.info("The game %s focus.", "got" if focused else "lost")
            self.changed.emit(focused)


def _create_backend(on_change: Callable[[bool | None], None]) -> _Backend | None:
    if sys.platform == "win32":
        return _WindowsBackend(on_change)  # pragma: no cover - Windows only
    return None


if sys.platform == "win32":  # pragma: no cover - testing needs a faked Win32 API
    import ctypes
    from ctypes import wintypes

    from PySide6.QtGui import QGuiApplication, QNativeInterface

    _EVENT_SYSTEM_FOREGROUND = 0x0003
    _WINEVENT_OUTOFCONTEXT = 0x0000
    _PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    _MONITOR_DEFAULTTONEAREST = 0x0002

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

        def __init__(self, on_change: Callable[[bool | None], None]) -> None:
            self._on_change = on_change
            self._user32 = ctypes.WinDLL("user32", use_last_error=True)
            self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            self._user32.GetForegroundWindow.restype = wintypes.HWND
            self._user32.SetForegroundWindow.argtypes = [wintypes.HWND]
            self._user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
            self._user32.MonitorFromWindow.restype = wintypes.HANDLE
            self._game_window: int | None = None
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
            self._report(self._user32.GetForegroundWindow())

        def return_to_game(self) -> None:
            foreground = self._user32.GetForegroundWindow()
            if self._game_window and self._process_id(foreground) == os.getpid():
                self._user32.SetForegroundWindow(self._game_window)

        def game_screen(self) -> QScreen | None:
            if not self._game_window:
                return None
            monitor = self._user32.MonitorFromWindow(
                self._game_window, _MONITOR_DEFAULTTONEAREST
            )
            # On Windows, Qt's screens know their monitor's handle.
            return next(
                (
                    screen
                    for screen in QGuiApplication.screens()
                    if _monitor_handle(screen) == monitor
                ),
                None,
            )

        def _report(self, window: int | None) -> None:
            visibility = self._overlay_visibility(window)
            if visibility:
                self._game_window = window
            self._on_change(visibility)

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
            # Not `window`: the notification can come late, when the game is
            # already in front again, and no other one would follow.
            self._report(self._user32.GetForegroundWindow())

        def _overlay_visibility(self, window: int | None) -> bool | None:
            if not window:
                return False
            process_id = self._process_id(window)
            return overlay_visibility(process_id, self._executable(process_id))

        def _process_id(self, window: int | None) -> int:
            process_id = wintypes.DWORD()
            self._user32.GetWindowThreadProcessId(window, ctypes.byref(process_id))
            return process_id.value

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

    def _monitor_handle(screen: QScreen) -> int | None:
        native = screen.nativeInterface()
        if isinstance(native, QNativeInterface.QWindowsScreen):
            return native.handle()
        return None
