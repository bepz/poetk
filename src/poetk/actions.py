"""What the hotkeys of the tools do, for other tools to offer without the key.

A tool adds an action for a `Hotkey` option with `ToolContext.add_action`.
Other tools find it in `ToolContext.actions` and run it, whether or not the
player set a key for it.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from poetk._handlers import Handlers


@dataclass(frozen=True)
class Action:
    """What a hotkey of a running tool does."""

    id: str
    """Tells actions apart, also after a restart, e.g. to save a choice."""

    tool: str
    """The name of the tool that the action belongs to."""

    title: str
    """What the action does, as the options call its hotkey."""

    run: Callable[[], None]
    """Does it, like a press of the hotkey."""


class Actions:
    """The actions of all running tools. poetk shares them between the tools."""

    def __init__(self) -> None:
        """Start without actions."""
        self._actions: dict[str, Action] = {}
        self._changed = Handlers[()]()

    @property
    def all(self) -> Sequence[Action]:
        """The actions, in the order they were added."""
        return list(self._actions.values())

    def add(self, action: Action) -> Callable[[], None]:
        """Offer ``action`` until the function this returns is called.

        Raises:
            ValueError: If there is an action with the same id.
        """
        if action.id in self._actions:
            raise ValueError(f"There already is an action {action.id!r}.")
        self._actions[action.id] = action
        self._changed.call()

        def remove() -> None:
            del self._actions[action.id]
            self._changed.call()

        return remove

    def on_changed(self, handler: Callable[[], None]) -> Callable[[], None]:
        """Call ``handler`` whenever an action was added or removed.

        Returns:
            A function that removes the handler.
        """
        return self._changed.add(handler)
