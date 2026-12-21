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

from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget

from poetk.actions import Actions
from poetk.client_log import ClientLog
from poetk.config import ConfigSection, ConfigStore
from poetk.hotkeys import HotkeyError
from poetk.leagues import League, PlayedLeague
from poetk.overlay import Overlay, OverlayMode
from poetk.panel import Panel
from poetk.tool import Tool, ToolContext

__all__ = ["LOG_TIME", "FakeHotkeys", "ToolTester"]

LOG_TIME = datetime(2025, 1, 12, 18, 3, 44)
"""When `ToolTester.log` says the game logged a line, unless told otherwise."""


class FakeHotkeys:
    """Global hotkeys that the test presses instead of the keyboard."""

    def __init__(self) -> None:
        """Start without hotkeys. Shortcuts in `taken` can't be added."""
        self.handlers: dict[str, Callable[[], None]] = {}
        """The hotkeys added, by shortcut."""
        self.taken: set[str] = {"Ctrl+Shift+Space"}
        """Shortcuts in use elsewhere, like poetk's to toggle interactive mode."""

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
            tool_id: The tool's id, as in its entry point.
        """
        self._tool_class = tool_class
        self._tool_id = tool_id
        self._store = ConfigStore(folder / "config.json")
        self._config: ConfigSection[Any] = self._store.register(
            f"tools.{tool_id}", tool_class.config_model
        )
        self._store.load()
        self._log_path = folder / "Client.txt"
        self._log_path.touch()
        self._client_log = ClientLog(self._log_path)
        self._overlay = Overlay()
        self._hotkeys = FakeHotkeys()
        self._actions = Actions()
        self._league = PlayedLeague()
        self._data_dir = folder / "tools" / tool_id
        self._tool: T | None = None
        self._context: ToolContext[Any] | None = None

    @property
    def tool(self) -> T | None:
        """The running tool, if it was started."""
        return self._tool

    @property
    def data_dir(self) -> Path:
        """The tool's data folder, see `ToolContext.data_dir`. Not created yet."""
        return self._data_dir

    @property
    def hotkeys(self) -> FakeHotkeys:
        """The global hotkeys, which the test presses."""
        return self._hotkeys

    @property
    def actions(self) -> Actions:
        """The actions of all tools; add some to stand in for other tools."""
        return self._actions

    def run_action(self, option: str) -> None:
        """Run the tool's action for its `Hotkey` option, like another tool does."""
        action_id = f"{self._tool_id}.{option}"
        next(action for action in self._actions.all if action.id == action_id).run()

    @property
    def config(self) -> BaseModel:
        """The tool's options; setting them is like the user changing them."""
        return self._config.value

    @config.setter
    def config(self, config: BaseModel) -> None:
        self._config.update(config)

    @property
    def league(self) -> League:
        """The league the user plays in; setting it is like the user choosing it."""
        return self._league.league

    @league.setter
    def league(self, league: League) -> None:
        self._league.league = league

    def start(self) -> T:
        """Start the tool, or start it again like after a restart of poetk."""
        self.stop()
        self._context = ToolContext(
            self._tool_class.name,
            self._config,
            self._client_log,
            self._overlay,
            tool_id=self._tool_id,
            data_dir=self._data_dir,
            hotkeys=self._hotkeys,
            actions=self._actions,
            league=self._league,
        )
        self._tool = self._tool_class(self._context)
        self._tool.start()
        return self._tool

    def stop(self) -> None:
        """Stop the tool, if it runs, and remove its panels and hotkeys."""
        if self._tool is None or self._context is None:
            return
        self._tool.stop()
        self._context._close()
        self._tool = None
        self._context = None

    def log(self, message: str, at: datetime = LOG_TIME) -> None:
        """Write ``message`` to the client log like the game does, and read it."""
        stamp = at.strftime("%Y/%m/%d %H:%M:%S")
        line = f"{stamp} 1234567 cff945b9 [DEBUG Client 1844] {message}\n"
        with self._log_path.open("a", encoding="utf-8") as log:
            log.write(line)
        self._client_log.poll()

    @property
    def mode(self) -> OverlayMode:
        """The overlay's mode; setting it switches modes like the user does."""
        return self._overlay.mode

    @mode.setter
    def mode(self, mode: OverlayMode) -> None:
        self._overlay.mode = mode

    @property
    def game_focused(self) -> bool:
        """Whether the game has focus; setting it is like the user switching."""
        return self._overlay.game_focused

    @game_focused.setter
    def game_focused(self, focused: bool) -> None:
        self._overlay.game_focused = focused

    @property
    def panels(self) -> Sequence[Panel]:
        """The panels of the running tool, see `ToolContext.panels`."""
        return [] if self._context is None else self._context.panels

    def show(self) -> None:
        """Show the overlay on the screen, and wait until it is.

        For tests of how the widgets on panels are laid out, which Qt does
        only for widgets on the screen.
        """
        self._overlay.show()
        QTest.qWaitForWindowExposed(self._overlay.window)

    def frame(self, panel: Panel) -> QWidget:
        """The widget that shows ``panel`` on the overlay, with its title.

        For example, to check its size, or whether it shows.
        """
        return panel._panel.frame

    def resize(self, panel: Panel, size: tuple[int, int]) -> None:
        """Resize ``panel`` to ``(width, height)``, like the user does."""
        sizes = {**self._overlay.panel_sizes, panel._panel.id: size}
        self._overlay.restore_panel_sizes(sizes)
