"""Reading the mouse, and recording what it does while the player plays.

The cursor's position comes from Qt. Which buttons are down comes from
Windows' ``GetAsyncKeyState``, as Qt only sees clicks on poetk's own windows;
elsewhere, clicks aren't recorded.
"""

import sys
from collections.abc import Callable, Set
from typing import Protocol

from PySide6.QtCore import QPoint, QRect, QTimer
from PySide6.QtGui import QCursor

from poetk_heatmap.recording import Button, Point, Recording

SAMPLE_MS = 16
"""How often the mouse is looked at: about 60 times a second."""


class Mouse(Protocol):
    """Where the cursor is, and which buttons are down."""

    def position(self) -> QPoint:
        """Where the cursor is on the desktop."""
        ...

    def pressed(self) -> Set[Button]:
        """The buttons held down right now."""
        ...


def create_mouse() -> Mouse:
    """The system's mouse."""
    if sys.platform == "win32":
        return _WindowsMouse()  # pragma: no cover - Windows only
    return _QtMouse()


class _QtMouse:
    def position(self) -> QPoint:
        return QCursor.pos()

    def pressed(self) -> Set[Button]:
        return frozenset()


class Recorder:
    """Counts the moves and clicks of the mouse in a recording, while it runs."""

    def __init__(
        self,
        mouse: Mouse,
        recording: Recording,
        screen: Callable[[], QRect],
        on_recorded: Callable[[], None] = lambda: None,
    ) -> None:
        """Record what ``mouse`` does on ``screen`` into ``recording``.

        Args:
            mouse: The mouse to look at.
            recording: Counts the moves and clicks. Replace it with
                `recording` to start over.
            screen: The area of the desktop that the recording covers.
            on_recorded: Called after each look at the mouse that counted
                something.
        """
        self.recording = recording
        self._mouse = mouse
        self._screen = screen
        self._on_recorded = on_recorded
        self._last: Point | None = None
        self._held: Set[Button] = frozenset()
        self._timer = QTimer()
        self._timer.setInterval(SAMPLE_MS)
        self._timer.timeout.connect(self.sample)

    @property
    def is_running(self) -> bool:
        """Whether the recorder looks at the mouse."""
        return self._timer.isActive()

    def start(self) -> None:
        """Look at the mouse regularly, from where it is now."""
        self._last = None
        # A button held while recording starts wasn't clicked in the game.
        self._held = self._mouse.pressed()
        self._timer.start()

    def stop(self) -> None:
        """Stop looking at the mouse."""
        self._timer.stop()

    def sample(self) -> None:
        """Count what the mouse did since the last look."""
        area = self._screen()
        position = self._mouse.position()
        if not area.contains(position):
            # Elsewhere on the desktop, e.g. on another monitor.
            self._last = None
            return
        point = (
            (position.x() - area.x()) / area.width(),
            (position.y() - area.y()) / area.height(),
        )
        moves = self.recording.moves
        if self._last is not None:
            self.recording.add_move(self._last, point)
        self._last = point
        pressed = self._mouse.pressed()
        clicked = pressed - self._held
        for button in clicked:
            self.recording.add_click(button, point)
        self._held = pressed
        if clicked or self.recording.moves != moves:
            self._on_recorded()


if sys.platform == "win32":  # pragma: no cover - reads the real mouse
    import ctypes

    _VIRTUAL_KEYS = {Button.LEFT: 0x01, Button.RIGHT: 0x02}
    _DOWN = 0x8000

    class _WindowsMouse(_QtMouse):
        def __init__(self) -> None:
            self._user32 = ctypes.WinDLL("user32", use_last_error=True)

        def pressed(self) -> Set[Button]:
            return frozenset(
                button
                for button, key in _VIRTUAL_KEYS.items()
                if self._user32.GetAsyncKeyState(key) & _DOWN
            )
