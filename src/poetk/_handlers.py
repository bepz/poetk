"""The handlers of an event, so that one that fails doesn't stop the others."""

import sys
from collections.abc import Callable


class Handlers[*Args]:
    """The handlers of one event, called in the order they were added.

    A handler that raises doesn't keep the others from being called. Its
    error goes to `sys.excepthook`, like an error in a Qt slot, which poetk
    logs.
    """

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
            try:
                handler(*args)
            except Exception as error:
                sys.excepthook(type(error), error, error.__traceback__)
