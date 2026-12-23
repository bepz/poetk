"""Calling a tool back after a while, once or again and again."""

from collections.abc import Callable

from PySide6.QtCore import QTimer


class Timer:
    """Calls a handler ``seconds`` after it starts, once or repeatedly.

    Get one from `ToolContext.add_timer`. It starts stopped, and it stops
    when the tool stops. The handler runs like the tool's other handlers,
    so it can update the tool's widgets.
    """

    def __init__(
        self, seconds: float, handler: Callable[[], None], *, repeat: bool = True
    ) -> None:
        """Call ``handler`` every ``seconds``, or only once if not ``repeat``.

        Use `ToolContext.add_timer` instead, which stops the timer when the
        tool stops.
        """
        self._timer = QTimer()
        self._timer.setInterval(round(seconds * 1000))
        self._timer.setSingleShot(not repeat)
        self._timer.timeout.connect(handler)

    @property
    def seconds(self) -> float:
        """How long it waits before it calls the handler."""
        return self._timer.interval() / 1000

    @seconds.setter
    def seconds(self, seconds: float) -> None:
        """Wait ``seconds`` from now on. A running timer starts over."""
        self._timer.setInterval(round(seconds * 1000))

    @property
    def is_running(self) -> bool:
        """Whether it will call the handler. A timer that doesn't repeat stops then."""
        return self._timer.isActive()

    def start(self) -> None:
        """Call the handler `seconds` from now, also if it is running already.

        Starting a running timer starts it over, e.g. to save a text only
        once the user paused typing.
        """
        self._timer.start()

    def stop(self) -> None:
        """Don't call the handler until the timer starts again."""
        self._timer.stop()
