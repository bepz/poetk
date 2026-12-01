"""The contract between poetk and the tools it runs.

A tool is a `Tool` subclass registered in the ``poetk.tools`` entry point
group. The entry point's name is the tool's id::

    [project.entry-points."poetk.tools"]
    example = "poetk_example:ExampleTool"

poetk creates one `ToolContext` per tool, which gives the tool access to its
configuration, the client log, its own overlay panel, a folder for its
files, and global hotkeys.
"""

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping, Sequence
from importlib.metadata import entry_points
from pathlib import Path
from typing import Any, ClassVar, Protocol

from pydantic import BaseModel

from poetk.client_log import ClientLog, LogEvent
from poetk.config import ConfigSection, NoConfig
from poetk.overlay import Overlay, OverlayMode, OverlayPanel

TOOL_ENTRY_POINT_GROUP = "poetk.tools"


class HotkeyError(Exception):
    """A global hotkey couldn't be added. The message says why."""


class Hotkeys(Protocol):
    """Registers global hotkeys. poetk passes one to every `ToolContext`."""

    def add(self, shortcut: str, handler: Callable[[], None]) -> Callable[[], None]:
        """Call ``handler`` whenever ``shortcut`` is pressed.

        Returns:
            A function that removes the hotkey. Calling it again does nothing.

        Raises:
            HotkeyError: If the hotkey can't be added.
        """
        ...


class _NoHotkeys:
    def add(self, shortcut: str, handler: Callable[[], None]) -> Callable[[], None]:
        raise HotkeyError("Global shortcuts aren't available.")


class ToolContext[C: BaseModel]:
    """Everything a running tool can access.

    Subscriptions and the panels made through the context are cleaned up
    automatically when the tool stops.
    """

    def __init__(
        self,
        name: str,
        config: ConfigSection[C],
        client_log: ClientLog,
        overlay: Overlay,
        *,
        data_dir: Path,
        hotkeys: Hotkeys | None = None,
        panel_id: str | None = None,
    ) -> None:
        """Create a context. poetk does this for every tool it starts.

        Args:
            name: The tool's name, used as the title of its panel.
            config: The tool's configuration section.
            client_log: The game's client log.
            overlay: The overlay that holds the tool's panel.
            data_dir: The folder for the tool's own files. It is created when
                the tool first accesses it.
            hotkeys: Registers the tool's global hotkeys. Without it,
                `add_hotkey` always fails.
            panel_id: Identifies the tool's panel, e.g. to remember where the
                user moved it. Defaults to ``name``.
        """
        self.name = name
        self._config = config
        self._client_log = client_log
        self._overlay = overlay
        self._data_dir = data_dir
        self._hotkeys = hotkeys or _NoHotkeys()
        self._panel_id = panel_id
        self._panel: OverlayPanel | None = None
        self._extra_panels: list[OverlayPanel] = []
        self._cancellations: list[Callable[[], None]] = []

    @property
    def config(self) -> C:
        """The tool's current configuration values."""
        return self._config.value

    @property
    def data_dir(self) -> Path:
        """A folder for the tool's own files, such as state that isn't an option.

        The folder is created on first access and kept when the tool stops.
        """
        self._data_dir.mkdir(parents=True, exist_ok=True)
        return self._data_dir

    @property
    def panel(self) -> OverlayPanel:
        """The tool's overlay panel, created on first access."""
        if self._panel is None:
            self._panel = self._overlay.add_panel(self.name, self._panel_id)
        return self._panel

    @property
    def panels(self) -> Sequence[OverlayPanel]:
        """The panels the tool made so far: `panel` first, then those of `add_panel`."""
        main = [] if self._panel is None else [self._panel]
        return [*main, *self._extra_panels]

    def add_panel(
        self, key: str, title: str, *, on_demand: bool = False
    ) -> OverlayPanel:
        """Add another panel besides `panel`, e.g. for an editor.

        Args:
            key: Tells the tool's panels apart. Keep it stable: it identifies
                the panel, e.g. to remember where the user moved it.
            title: Shown at the top of the panel.
            on_demand: Show the panel only while it is opened with
                `open_panel` and the overlay is interactive, like the options.
        """
        panel_id = f"{self._panel_id or self.name}.{key}"
        panel = self._overlay.add_panel(title, panel_id, on_demand=on_demand)
        self._extra_panels.append(panel)
        return panel

    def open_panel(self, panel: OverlayPanel) -> None:
        """Show ``panel``, which was added with ``on_demand=True``.

        It stays open until `close_panel`, but is hidden while the overlay is
        passive.
        """
        self._overlay.open_panel(panel)

    def close_panel(self, panel: OverlayPanel) -> None:
        """Hide ``panel``, which was opened with `open_panel`."""
        self._overlay.close_panel(panel)

    def is_hidden_when_passive(self, panel: OverlayPanel) -> bool:
        """Whether ``panel`` is hidden while the overlay is passive."""
        return self._overlay.is_hidden_when_passive(panel)

    def set_hidden_when_passive(self, panel: OverlayPanel, hidden: bool) -> None:
        """Hide ``panel`` while the overlay is passive, or show it again.

        This is the setting the user changes with the eye button in the
        panel's menu, and poetk remembers it the same way. In interactive mode,
        hidden panels are shown faded.
        """
        self._overlay.set_hidden_when_passive(panel, hidden)

    def subscribe[E: LogEvent](
        self, event_type: type[E], handler: Callable[[E], None]
    ) -> None:
        """Call ``handler`` for every new client log event of ``event_type``."""
        self._cancellations.append(self._client_log.subscribe(event_type, handler))

    def add_hotkey(
        self, shortcut: str, handler: Callable[[], None]
    ) -> Callable[[], None]:
        """Call ``handler`` whenever ``shortcut`` is pressed, even in the game.

        Args:
            shortcut: A key combination like ``"Ctrl+F1"``: modifiers plus a
                letter, digit, Space, or F1 to F24.
            handler: Called on every press.

        Returns:
            A function that removes the hotkey, e.g. to change its shortcut.
            Hotkeys are also removed when the tool stops.

        Raises:
            HotkeyError: If ``shortcut`` is invalid or already in use, e.g. by
                another program or the overlay's mode toggle.
        """
        remove = self._hotkeys.add(shortcut, handler)
        self._cancellations.append(remove)
        return remove

    @property
    def mode(self) -> OverlayMode:
        """The overlay's current mode. See `on_mode_changed` to follow changes."""
        return self._overlay.mode

    def on_mode_changed(self, handler: Callable[[OverlayMode], None]) -> None:
        """Call ``handler`` whenever the overlay switches mode."""
        self._cancellations.append(self._overlay.on_mode_changed(handler))

    def on_config_changed(self, handler: Callable[[C], None]) -> None:
        """Call ``handler`` with the new values whenever the tool's options change."""
        self._cancellations.append(self._config.on_change(handler))

    def close(self) -> None:
        """Remove the panels, hotkeys and subscriptions made through this context."""
        for cancel in self._cancellations:
            cancel()
        self._cancellations.clear()
        if self._panel is not None:
            self._overlay.remove_panel(self._panel)
            self._panel = None
        for panel in self._extra_panels:
            self._overlay.remove_panel(panel)
        self._extra_panels.clear()


class Tool[C: BaseModel = NoConfig](ABC):
    """Base class of all poetk tools.

    Subclasses set `name` and implement `start`. A tool with options also
    sets `config_model` and passes it as type parameter:
    ``class MyTool(Tool[MyConfig])``.
    """

    name: ClassVar[str]
    """Human-readable name, shown in the options panel and the overlay."""

    config_model: type[C] = NoConfig  # ty: ignore[invalid-assignment] - only tools without options use it, and their C defaults to NoConfig
    """Pydantic model of the tool's options. Tools without options keep the default."""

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
    return {
        entry_point.name: entry_point.load()
        for entry_point in entry_points(group=TOOL_ENTRY_POINT_GROUP)
    }
