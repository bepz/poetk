"""The transparent window that holds the overlay, and letting clicks through."""

import math
import sys
from collections.abc import Callable
from typing import override

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QScreen,
)
from PySide6.QtWidgets import (
    QWidget,
)

_DIM_ALPHA = 110
"""How strongly the background darkens the game in interactive mode, of 255."""

_TINT_ALPHA = 1
"""The invisible background in passive mode, of 255.

Windows lets clicks on fully transparent pixels fall through to the window
below, so the background is never fully transparent.
"""


class _OverlayWindow(QWidget):
    """The overlay's window, which covers a screen.

    Reports clicks on its empty background, and when it covers another area
    of the screens.
    """

    def __init__(
        self,
        on_background_clicked: Callable[[], None],
        on_resized: Callable[[], None],
    ) -> None:
        super().__init__()
        self._on_background_clicked = on_background_clicked
        self._on_resized = on_resized
        self._dimmed = False
        self._screen = QGuiApplication.primaryScreen()
        self._screen.geometryChanged.connect(self._cover)
        app = QGuiApplication.instance()
        assert isinstance(app, QGuiApplication), "Widgets need a QApplication."
        app.screenRemoved.connect(self._screen_removed)
        self.setGeometry(self._screen.geometry())

    @property
    def covered_screen(self) -> QScreen:
        """The screen the window covers, also when its size changes."""
        return self._screen

    @covered_screen.setter
    def covered_screen(self, screen: QScreen) -> None:
        self._screen.geometryChanged.disconnect(self._cover)
        self._screen = screen
        screen.geometryChanged.connect(self._cover)
        self._cover(screen.geometry())

    def _cover(self, geometry: QRect) -> None:
        self.setGeometry(geometry)
        self._on_resized()

    def _screen_removed(self, screen: QScreen) -> None:
        if screen is self._screen:
            self.covered_screen = QGuiApplication.primaryScreen()

    @property
    def opacity(self) -> float:
        """The window opacity, from 0 (invisible) to 1."""
        return self.windowOpacity()

    @opacity.setter
    def opacity(self, opacity: float) -> None:
        self.setWindowOpacity(opacity)
        self.update()

    @property
    def dimmed(self) -> bool:
        """Whether the game below the overlay is darkened."""
        return self._dimmed

    @dimmed.setter
    def dimmed(self, dimmed: bool) -> None:
        self._dimmed = dimmed
        self.update()

    @override
    def paintEvent(self, event: QPaintEvent) -> None:
        QPainter(self).fillRect(self.rect(), self._background())

    def _background(self) -> QColor:
        # The window opacity fades the background too, so compensate for it.
        # Qt rounds the opacity, so use the value it actually applies.
        opacity = max(self.opacity, 1 / 255)
        alpha = _DIM_ALPHA if self.dimmed else _TINT_ALPHA
        return QColor(0, 0, 0, min(math.ceil(alpha / opacity), 255))

    @override
    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        # Not on the press: the click makes the window let clicks through,
        # so the game would get the release, and Qt would wait for it.
        if self.childAt(event.position().toPoint()) is None:
            self._on_background_clicked()


def _set_click_through(window: QWidget, enabled: bool) -> None:
    """Let mouse input pass through ``window`` to the windows below, or stop it."""
    on_windows = QGuiApplication.platformName() == "windows"
    if on_windows:  # pragma: no cover - tests use Qt's offscreen platform
        # Qt's flag for this briefly drops the window's transparency when it
        # changes, which flashes a black frame. Switch only the Win32 style.
        # winId() creates the native window if it doesn't exist yet.
        _set_native_click_through(int(window.winId()), enabled)
        return

    handle = window.windowHandle()
    if handle is None:
        # Not shown yet, so changing the widget's flag can't flicker.
        window.setWindowFlag(Qt.WindowType.WindowTransparentForInput, enabled)
    else:
        # Changing the widget's flag would hide the window for a moment, which
        # flickers. The native window's flag doesn't.
        handle.setFlag(Qt.WindowType.WindowTransparentForInput, enabled)


if sys.platform == "win32":  # pragma: no cover - tests use Qt's offscreen platform
    import ctypes
    from ctypes import wintypes

    _GWL_EXSTYLE = -20
    _WS_EX_TRANSPARENT = 0x20

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    _user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]

    def _set_native_click_through(window: int, enabled: bool) -> None:
        style = _user32.GetWindowLongPtrW(window, _GWL_EXSTYLE)
        if enabled:
            style |= _WS_EX_TRANSPARENT
        else:
            style &= ~_WS_EX_TRANSPARENT
        _user32.SetWindowLongPtrW(window, _GWL_EXSTYLE, style)
