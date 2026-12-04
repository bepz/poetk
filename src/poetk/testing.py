"""Helpers to test tools: run a tool like poetk does, without the real game.

`ToolTester` starts a tool with its own options, client log, overlay, data
folder and hotkeys, all kept in a folder for the test. It needs a Qt
application, like the one pytest-qt's ``qapp`` fixture provides::

    @pytest.fixture
    def tester(qapp: object, tmp_path: Path) -> Iterator[ToolTester[MyTool]]:
        tester = ToolTester(MyTool, tmp_path)
        yield tester
        tester.stop()


    def test_shows_the_area(tester: ToolTester[MyTool]) -> None:
        tool = tester.start()

        tester.log('Generating level 1 area "G1_1" with seed 1')

        assert tool.label.text() == "G1_1"
"""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from poetk.client_log import ClientLog
from poetk.config import ConfigSection, ConfigStore
from poetk.hotkeys import HotkeyError
from poetk.overlay import Overlay, OverlayMode, OverlayPanel
from poetk.state import StateFile
from poetk.tool import Tool, ToolContext

__all__ = [
    "LOG_TIME",
    "ConfigSection",
    "FakeHotkeys",
    "Overlay",
    "OverlayPanel",
    "StateFile",
    "ToolTester",
]
"""Besides the helpers, the types tests meet through a `ToolTester`."""

LOG_TIME = datetime(2025, 1, 12, 18, 3, 44)
"""When `ToolTester.log` says the game logged a line, unless told otherwise."""


class FakeHotkeys:
    """Global hotkeys that the test presses instead of the keyboard."""

    def __init__(self) -> None:
        """Start without hotkeys. Shortcuts in `taken` can't be added."""
        self.handlers: dict[str, Callable[[], None]] = {}
        """The hotkeys added, by shortcut."""
        self.taken: set[str] = {"Ctrl+Shift+Space"}
        """Shortcuts in use elsewhere, like poetk's mode toggle by default."""

    def add(self, shortcut: str, handler: Callable[[], None]) -> Callable[[], None]:
        """Add a hotkey, like poetk's hotkeys do.

        Raises:
            HotkeyError: If ``shortcut`` is in `taken`.
        """
        if shortcut in self.taken:
            raise HotkeyError(f"The shortcut {shortcut!r} is already in use.")
        self.handlers[shortcut] = handler

        def remove() -> None:
            self.handlers.pop(shortcut, None)

        return remove

    def press(self, shortcut: str) -> None:
        """Press ``shortcut``, which a tool added."""
        self.handlers[shortcut]()


class ToolTester[T: Tool[Any]]:
    """Runs a tool like poetk does, for tests."""

    def __init__(
        self, tool_class: type[T], folder: Path, tool_id: str = "tool"
    ) -> None:
        """Prepare to run ``tool_class``, keeping its files in ``folder``.

        Args:
            tool_class: The tool to test.
            folder: Holds the options, the client log and the tool's data.
            tool_id: The tool's id, as in its entry point. It identifies the
                tool's panels, e.g. in `Overlay.panel_sizes`.
        """
        self.tool_class = tool_class
        self.tool_id = tool_id
        self._store = ConfigStore(folder / "config.json")
        self.config: ConfigSection[Any] = self._store.register(
            f"tools.{tool_id}", tool_class.config_model
        )
        """The tool's options. Change them with ``config.update``."""
        self._store.load()
        self.log_path = folder / "Client.txt"
        self.log_path.touch()
        self.client_log = ClientLog(self.log_path)
        self.overlay = Overlay()
        self.hotkeys = FakeHotkeys()
        self.data_dir = folder / "tools" / tool_id
        self.tool: T | None = None
        """The running tool, if it was started."""
        self._context: ToolContext[Any] | None = None

    def start(self) -> T:
        """Start the tool, or start it again like after a restart of poetk."""
        self.stop()
        self._context = ToolContext(
            self.tool_class.name,
            self.config,
            self.client_log,
            self.overlay,
            tool_id=self.tool_id,
            data_dir=self.data_dir,
            hotkeys=self.hotkeys,
        )
        self.tool = self.tool_class(self._context)
        self.tool.start()
        return self.tool

    def stop(self) -> None:
        """Stop the tool, if it runs, and remove its panels and hotkeys."""
        if self.tool is None or self._context is None:
            return
        self.tool.stop()
        self._context.close()
        self.tool = None
        self._context = None

    def log(self, message: str, at: datetime = LOG_TIME) -> None:
        """Write ``message`` to the client log like the game does, and read it."""
        stamp = at.strftime("%Y/%m/%d %H:%M:%S")
        line = f"{stamp} 1234567 cff945b9 [DEBUG Client 1844] {message}\n"
        with self.log_path.open("a", encoding="utf-8") as log:
            log.write(line)
        self.client_log.poll()

    @property
    def mode(self) -> OverlayMode:
        """The overlay's mode; setting it switches modes like the user does."""
        return self.overlay.mode

    @mode.setter
    def mode(self, mode: OverlayMode) -> None:
        self.overlay.set_mode(mode)
