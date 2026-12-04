"""The handlers of an event."""

from collections.abc import Callable


class Handlers[*Args]:
    """The handlers of one event, called in the order they were added."""

    def __init__(self) -> None:
        """Start without handlers."""
        self._handlers: list[Callable[[*Args], None]] = []

    def add(self, handler: Callable[[*Args], None]) -> Callable[[], None]:
        """Call ``handler`` on every event.

        Returns:
            A function that removes the handler again.
        """
        self._handlers.append(handler)
        return lambda: self._handlers.remove(handler)

    def call(self, *args: *Args) -> None:
        """Call every handler with ``args``."""
        # A copy, as handlers may add or remove handlers.
        for handler in list(self._handlers):
            handler(*args)
