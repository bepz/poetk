"""The contract between poetk and the tools it runs.

A tool is a `Tool` subclass registered in the ``poetk.tools`` entry point
group. The entry point's name is the tool's id::

    [project.entry-points."poetk.tools"]
    example = "poetk_example:ExampleTool"

poetk creates one `ToolContext` per tool, which gives the tool access to its
configuration, the client log, and its own overlay panel.
"""

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from typing import Any, ClassVar

from pydantic import BaseModel

from poetk.client_log import ClientLog, LogEvent
from poetk.config import ConfigSection
from poetk.overlay import Overlay, OverlayMode, OverlayPanel

TOOL_ENTRY_POINT_GROUP = "poetk.tools"


class ToolContext[C: BaseModel]:
    """Everything a running tool can access.

    Subscriptions and the panel made through the context are cleaned up
    automatically when the tool stops.
    """

    def __init__(
        self,
        name: str,
        config: ConfigSection[C],
        client_log: ClientLog,
        overlay: Overlay,
    ) -> None:
        """Create a context. poetk does this for every tool it starts."""
        self.name = name
        self._config = config
        self._client_log = client_log
        self._overlay = overlay

    @property
    def config(self) -> C:
        """The tool's current configuration values."""
        raise NotImplementedError

    @property
    def panel(self) -> OverlayPanel:
        """The tool's overlay panel, created on first access."""
        raise NotImplementedError

    def subscribe[E: LogEvent](
        self, event_type: type[E], handler: Callable[[E], None]
    ) -> None:
        """Call ``handler`` for every new client log event of ``event_type``."""
        raise NotImplementedError

    def on_mode_changed(self, handler: Callable[[OverlayMode], None]) -> None:
        """Call ``handler`` whenever the overlay switches mode."""
        raise NotImplementedError

    def on_config_changed(self, handler: Callable[[C], None]) -> None:
        """Call ``handler`` with the new values whenever the tool's options change."""
        raise NotImplementedError

    def close(self) -> None:
        """Remove the panel and cancel all subscriptions made through this context."""
        raise NotImplementedError


class Tool[C: BaseModel](ABC):
    """Base class of all poetk tools.

    Subclasses set `name` and `config_model` and implement `start`.
    """

    name: ClassVar[str]
    """Human-readable name, shown in the options dialog and the overlay."""

    config_model: type[C]
    """Pydantic model of the tool's options. Use `NoConfig` if it has none."""

    def __init__(self, context: ToolContext[C]) -> None:
        """Create the tool. poetk does this when the tool is enabled."""
        self.context = context

    @abstractmethod
    def start(self) -> None:
        """Set up the tool: create widgets and subscribe to events."""

    def stop(self) -> None:  # noqa: B027 - optional hook, intentionally empty
        """Release resources not owned by the context. Does nothing by default."""


def discover_tools() -> Mapping[str, type[Tool[Any]]]:
    """Load all tools registered in the ``poetk.tools`` entry point group.

    Returns:
        The tool classes by tool id.
    """
    raise NotImplementedError
