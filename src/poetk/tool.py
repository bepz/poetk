"""The contract between poetk and the tools it runs.

A tool is a `Tool` subclass registered in the ``poetk.tools`` entry point
group. The entry point's name is the tool's id::

    [project.entry-points."poetk.tools"]
    session-stats = "poetk_session_stats:SessionStatsTool"

poetk creates one `ToolContext` per tool, which gives the tool access to its
configuration, the client log, its own overlay panel, a folder for its
files, global hotkeys, timers, and file watchers.
"""

import sys
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping, Sequence
from importlib.metadata import entry_points
from pathlib import Path
from typing import Any, ClassVar, Protocol

from pydantic import BaseModel
from PySide6.QtGui import QGuiApplication, QImage, QScreen
from PySide6.QtWidgets import QWidget

from poetk import _screen_grab
from poetk.actions import Action, Actions
from poetk.chat import write_to_chat
from poetk.client_log import ClientLog, LogEvent
from poetk.config import ConfigSection, NoConfig
from poetk.file_watcher import FileWatcher
from poetk.hotkeys import HotkeyError
from poetk.leagues import League, PlayedLeague
from poetk.options import field_title
from poetk.overlay import Overlay, OverlayMode, OverlayPanel
from poetk.panel import Panel
from poetk.prices import Prices
from poetk.radial_menu import RadialItem, RadialMenu
from poetk.state import StateFile
from poetk.timer import Timer

TOOL_ENTRY_POINT_GROUP = "poetk.tools"


def grab_screen(screen: QScreen, area: tuple[int, int, int, int] | None) -> QImage:
    """A picture of what ``screen`` shows, or of its part ``area``.

    On Windows, it doesn't make the cursor flicker, unlike Qt's grab.
    """
    on_windows = sys.platform == "win32" and QGuiApplication.platformName() == "windows"
    if on_windows:  # pragma: no cover - tests use Qt's offscreen platform
        return _screen_grab.grab_without_flicker(screen, area)
    # Qt grabs the whole screen for a width and height of -1.
    x, y, width, height = area or (0, 0, -1, -1)
    return screen.grabWindow(0, x, y, width, height).toImage()


type ScreenGrabber = Callable[[tuple[int, int, int, int] | None], QImage]
"""Takes a picture of the screen, or of the part ``(x, y, width, height)``."""

PRICES_CACHE = "prices"
"""Where a tool keeps poe.ninja's answers when poetk shares no prices with it,
in its data folder."""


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


class ChatWriter(Protocol):
    """Writes into the game's chat, like `poetk.chat.write_to_chat`."""

    def __call__(self, message: str, *, send: bool = True) -> None:
        """Write ``message``, and send it too if ``send``."""
        ...


class _NoHotkeys:
    def add(self, shortcut: str, handler: Callable[[], None]) -> Callable[[], None]:
        raise HotkeyError("Global shortcuts aren't available.")


class ToolContext[C: BaseModel]:
    """Everything a running tool can access.

    Subscriptions, panels, timers and everything else made through the
    context are cleaned up automatically when the tool stops.
    """

    def __init__(
        self,
        name: str,
        config: ConfigSection[C],
        client_log: ClientLog,
        overlay: Overlay,
        *,
        tool_id: str,
        data_dir: Path,
        hotkeys: Hotkeys | None = None,
        actions: Actions | None = None,
        league: PlayedLeague | None = None,
        prices: Prices | None = None,
        screen_grabber: ScreenGrabber | None = None,
        chat_writer: ChatWriter = write_to_chat,
    ) -> None:
        """Create a context. poetk does this for every tool it starts.

        Args:
            name: The tool's name, used as the title of its panel.
            config: The tool's configuration section.
            client_log: The game's client log.
            overlay: The overlay that holds the tool's panel.
            tool_id: The tool's id, as in its entry point. It identifies the
                tool's panels, e.g. to remember where the user moved them.
            data_dir: The folder for the tool's own files. It is created when
                the tool first accesses it.
            hotkeys: Registers the tool's global hotkeys. Without it,
                `add_hotkey` always fails.
            actions: The actions of all tools. Without it, the tool only sees
                its own.
            league: The league that the user plays in. Without it, it is the
                current one.
            prices: The prices that poetk shares between the tools. Without
                it, the tool gets its own, with poe.ninja's answers in its
                data folder.
            screen_grabber: Takes the pictures of `grab_screen`, instead of
                the screen that the overlay covers. For tests, see
                `poetk.testing.ToolTester.screen`.
            chat_writer: Writes into the game's chat for `write_to_chat`. For
                tests, see `poetk.testing.ToolTester.chat`.
        """
        self._name = name
        self._config = config
        self._client_log = client_log
        self._overlay = overlay
        self._data_dir = data_dir
        self._hotkeys = hotkeys or _NoHotkeys()
        self._actions = actions or Actions()
        self._league = league or PlayedLeague()
        self._prices = prices
        self._own_prices: Prices | None = None
        self._screen_grabber = screen_grabber or self._grab_overlay_screen
        self._chat_writer = chat_writer
        self._tool_id = tool_id
        self._panel: Panel | None = None
        self._extra_panels: list[Panel] = []
        self._overlay_panels: dict[Panel, OverlayPanel] = {}
        self._menus: list[RadialMenu] = []
        self._layers: list[QWidget] = []
        self._timers: list[Timer] = []
        self._file_watchers: list[FileWatcher] = []
        self._cancellations: list[Callable[[], None]] = []

    @property
    def name(self) -> str:
        """The tool's name, the title of its panel."""
        return self._name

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

    def state_file[S: BaseModel](
        self, model: type[S], name: str = "state"
    ) -> StateFile[S]:
        """A file in `data_dir` that keeps the tool's state between sessions.

        Args:
            model: The Pydantic model of the state.
            name: The file's name without ``.json``, for a tool with several.
        """
        return StateFile(self._data_dir / f"{name}.json", model)

    @property
    def panel(self) -> Panel:
        """The tool's overlay panel, created on first access."""
        if self._panel is None:
            self._panel = self._wrap(self._overlay.add_panel(self._name, self._tool_id))
        return self._panel

    @property
    def panels(self) -> Sequence[Panel]:
        """The panels the tool made so far: `panel` first, then those of `add_panel`."""
        main = [] if self._panel is None else [self._panel]
        return [*main, *self._extra_panels]

    def add_panel(
        self, key: str, title: str, *, on_demand: bool = False, temporary: bool = False
    ) -> Panel:
        """Add another panel besides `panel`, e.g. for an editor.

        Args:
            key: Tells the tool's panels apart. Keep it stable: it identifies
                the panel, e.g. to remember where the user moved it.
            title: Shown at the top of the panel.
            on_demand: Show the panel only while it is opened with
                `Panel.open` and the overlay is interactive, like the options.
            temporary: Show the panel alone, from when `Panel.open` makes the
                overlay interactive until the user clicks next to it. It sits
                next to the game's inventory or stash, and poetk doesn't
                remember it.

        Raises:
            ValueError: If the panel is to be both on demand and temporary.
        """
        panel_id = f"{self._tool_id}.{key}"
        added = self._overlay.add_panel(
            title, panel_id, on_demand=on_demand, temporary=temporary
        )
        panel = self._wrap(added, key)
        self._extra_panels.append(panel)
        return panel

    def remove_panel(self, panel: Panel) -> None:
        """Remove ``panel``, made with `add_panel`, and the widgets on it.

        For example, for panels the user adds and closes. poetk still
        remembers where the user moved the panel, and its size, for a panel
        added later with the same key.

        Raises:
            ValueError: If ``panel`` isn't one of the panels of `add_panel`.
        """
        self._extra_panels.remove(panel)
        self._overlay.remove_panel(self._overlay_panels.pop(panel))

    def add_radial_menu(
        self, items: Sequence[RadialItem], on_chosen: Callable[[RadialItem], None]
    ) -> RadialMenu:
        """Create a radial menu, which the tool opens, e.g. from a hotkey.

        Args:
            items: The items of the ring; `RadialMenu.items` changes them.
            on_chosen: Called with the item the player chose.

        Returns:
            The menu, closed. Call `RadialMenu.open` to open it around the
            mouse. It is removed when the tool stops, or with
            `remove_radial_menu`.
        """
        menu = self._overlay.add_radial_menu(items, on_chosen)
        self._menus.append(menu)
        return menu

    def remove_radial_menu(self, menu: RadialMenu) -> None:
        """Remove ``menu``, added with `add_radial_menu`, before the tool stops."""
        self._menus.remove(menu)
        self._overlay.remove_radial_menu(menu)

    def add_layer(self, widget: QWidget) -> None:
        """Show ``widget`` over the whole screen, below the panels.

        For drawings over the game, like a heatmap of the mouse. The mouse
        goes through the layer, and it shows while the overlay shows, also in
        passive mode, until the tool hides it with ``widget.hide()``. It is
        removed when the tool stops.
        """
        self._overlay.add_layer(widget)
        self._layers.append(widget)

    def add_timer(
        self, seconds: float, handler: Callable[[], None], *, repeat: bool = True
    ) -> Timer:
        """Create a timer that calls ``handler`` ``seconds`` after it starts.

        Args:
            seconds: How long the timer waits, e.g. ``1`` to update a clock.
            handler: Called when the time is up.
            repeat: Call ``handler`` every ``seconds`` until the timer stops,
                rather than once.

        Returns:
            The timer, stopped: call `Timer.start`. It stops when the tool
            stops.
        """
        timer = Timer(seconds, handler, repeat=repeat)
        self._timers.append(timer)
        return timer

    def add_file_watcher(self, handler: Callable[[], None]) -> FileWatcher:
        """Create a watcher that calls ``handler`` when files or folders change.

        Returns:
            The watcher. Set `FileWatcher.paths` to what it watches. It stops
            when the tool stops.
        """
        watcher = FileWatcher(handler)
        self._file_watchers.append(watcher)
        return watcher

    def _owns(self, panel: OverlayPanel) -> bool:
        """Whether the overlay's ``panel`` is one of this tool's panels."""
        return panel in self._overlay_panels.values()

    def _wrap(self, panel: OverlayPanel, key: str | None = None) -> Panel:
        wrapped = Panel(panel, self._overlay, key)
        self._overlay_panels[wrapped] = panel
        return wrapped

    def subscribe[E: LogEvent](
        self, event_type: type[E], handler: Callable[[E], None]
    ) -> Callable[[], None]:
        """Call ``handler`` for every new client log event of ``event_type``.

        Returns:
            A function that cancels the subscription. Subscriptions are also
            cancelled when the tool stops.
        """
        return self._keep(self._client_log.subscribe(event_type, handler))

    def read_past_events[E: LogEvent](
        self, event_type: type[E], *, containing: str = ""
    ) -> list[E]:
        """Read the client log's events of ``event_type`` up to now, oldest first.

        `subscribe` gives the ones after that. The log goes back to when the
        game was installed, or the player deleted it, so this can take a while.

        Args:
            event_type: The events to read, any but `LogLine`.
            containing: Only read lines of the log with this text in them, which
                is a lot faster, e.g. ``"has been slain"``.
        """
        return self._client_log.read_past_events(event_type, containing=containing)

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
                another program or poetk's hotkey to toggle interactive mode.
        """
        return self._keep(self._hotkeys.add(shortcut, handler))

    def add_action(
        self, option: str, handler: Callable[[], None]
    ) -> Callable[[], None]:
        """Let other tools offer what a hotkey of this tool does, see `actions`.

        The player can also put it in a menu of their own, see the options. This
        works without a key, so add the action whether or not the player set
        one. `add_hotkey` still has to register the key.

        Args:
            option: The name of the `Hotkey` option in the tool's options. The
                action has its title.
            handler: Does what the hotkey does.

        Returns:
            A function that removes the action. Actions are also removed when
            the tool stops.

        Raises:
            ValueError: If the tool has no such option, or already added an
                action for it.
        """
        field = self._config.model.model_fields.get(option)
        if field is None:
            raise ValueError(f"{self._name} has no option {option!r}.")
        action = Action(
            id=f"{self._tool_id}.{option}",
            tool=self._name,
            title=field_title(option, field),
            run=handler,
        )
        return self._keep(self._actions.add(action))

    @property
    def actions(self) -> Sequence[Action]:
        """What the hotkeys of all running tools do, see `add_action`.

        They come and go as tools start and stop. See `on_actions_changed` to
        follow changes.
        """
        return self._actions.all

    def on_actions_changed(self, handler: Callable[[], None]) -> Callable[[], None]:
        """Call ``handler`` whenever `actions` changes.

        Returns:
            A function that cancels it, like `subscribe`.
        """
        return self._keep(self._actions.on_changed(handler))

    @property
    def league(self) -> League:
        """The league that the user plays in, as poetk's options say.

        Unless they chose another, it is the current softcore challenge league.
        See `on_league_changed` to follow changes.
        """
        return self._league.league

    def on_league_changed(
        self, handler: Callable[[League], None]
    ) -> Callable[[], None]:
        """Call ``handler`` with `league` whenever the user chooses another.

        Returns:
            A function that cancels it, like `subscribe`.
        """
        return self._keep(self._league.on_changed(handler))

    @property
    def prices(self) -> Prices:
        """The prices on poe.ninja's exchange, of the league that the user plays in.

        poetk shares them between the tools. They load only when a tool calls
        `Prices.update`. See `on_prices_changed` to follow changes.
        """
        if self._prices is None:
            self._own_prices = Prices(self._league, self._data_dir / PRICES_CACHE)
            self._prices = self._own_prices
        return self._prices

    def on_prices_changed(self, handler: Callable[[], None]) -> Callable[[], None]:
        """Call ``handler`` whenever `prices` change, see `Prices.on_changed`.

        Returns:
            A function that cancels it, like `subscribe`.
        """
        return self._keep(self.prices.on_changed(handler))

    @property
    def mode(self) -> OverlayMode:
        """The overlay's current mode. See `on_mode_changed` to follow changes."""
        return self._overlay.mode

    def on_mode_changed(
        self, handler: Callable[[OverlayMode], None]
    ) -> Callable[[], None]:
        """Call ``handler`` whenever the overlay switches mode.

        Returns:
            A function that cancels it, like `subscribe`.
        """
        return self._keep(self._overlay.on_mode_changed(handler))

    @property
    def game_focused(self) -> bool:
        """Whether the game has focus, so the player is playing.

        poetk's own windows, like the overlay in interactive mode, don't take
        the focus from the game. Unlike `GameFocusChanged` from the client
        log, this changes right away. See `on_game_focus_changed`.
        """
        return self._overlay.game_focused

    def on_game_focus_changed(
        self, handler: Callable[[bool], None]
    ) -> Callable[[], None]:
        """Call ``handler`` with `game_focused` whenever it changes.

        Returns:
            A function that cancels it, like `subscribe`.
        """
        return self._keep(self._overlay.on_game_focus_changed(handler))

    def write_to_chat(self, message: str, *, send: bool = True) -> None:
        """Write ``message`` into the game's chat, like the player would.

        This makes the overlay passive, so that the game gets the keys. It does
        nothing while the game doesn't have focus, see `game_focused`.

        The game's rules allow a tool to send one message or command each time
        that the player presses a key or button, but not by itself.

        Args:
            message: What to write, with what the game needs before it: a command
                such as ``/hideout``, or a whisper such as ``@Exile hi``.
            send: Whether to send it too. Otherwise the chat stays open, for the
                player to go on writing.
        """
        if not self.game_focused:
            return
        self._overlay.mode = OverlayMode.PASSIVE
        self._chat_writer(message, send=send)

    def grab_screen(self, area: tuple[int, int, int, int] | None = None) -> QImage:
        """A picture of what the screen that the overlay covers shows now.

        That's the screen the game is on. The picture has the screen's own
        pixels: where Windows scales the screen, it is larger than ``area``
        by `QImage.devicePixelRatio`. The overlay is on it too, so a tool
        that reads the game from it doesn't draw over what it reads.

        Args:
            area: The part to grab, as ``(x, y, width, height)`` in the
                coordinates of the overlay and its layers. Without it, the
                whole screen.
        """
        return self._screen_grabber(area)

    def _grab_overlay_screen(self, area: tuple[int, int, int, int] | None) -> QImage:
        return grab_screen(self._overlay.screen, area)

    def on_config_changed(self, handler: Callable[[C], None]) -> Callable[[], None]:
        """Call ``handler`` with the new values whenever the tool's options change.

        Returns:
            A function that cancels it, like `subscribe`.
        """
        return self._keep(self._config.on_change(handler))

    def _keep(self, cancel: Callable[[], None]) -> Callable[[], None]:
        """Cancel ``cancel`` when the tool stops; calling it earlier is fine too."""
        cancelled = False

        def cancel_once() -> None:
            nonlocal cancelled
            if not cancelled:
                cancelled = True
                cancel()

        self._cancellations.append(cancel_once)
        return cancel_once

    def _close(self) -> None:
        """Remove everything made through this context, like panels and hotkeys."""
        for cancel in self._cancellations:
            cancel()
        self._cancellations.clear()
        for panel in self._overlay_panels.values():
            self._overlay.remove_panel(panel)
        self._overlay_panels.clear()
        for menu in self._menus:
            self._overlay.remove_radial_menu(menu)
        self._menus.clear()
        for layer in self._layers:
            self._overlay.remove_layer(layer)
        self._layers.clear()
        for timer in self._timers:
            timer.stop()
        self._timers.clear()
        for watcher in self._file_watchers:
            watcher._delete()
        self._file_watchers.clear()
        self._panel = None
        self._extra_panels.clear()
        if self._own_prices is not None:
            self._own_prices.close()
            self._own_prices = None
            self._prices = None


class Tool[C: BaseModel = NoConfig](ABC):
    """Base class of all poetk tools.

    Subclasses set `name` and implement `start`. A tool with options also
    sets `config_model` and passes it as type parameter:
    ``class MyTool(Tool[MyConfig])``.
    """

    name: ClassVar[str]
    """Human-readable name, shown in the options panel and the overlay."""

    icon: ClassVar[Path | None] = None
    """An image file, shown before `name` in the options panel.

    An SVG icon shows in the theme's accent, see `poetk.theme.icon`.
    """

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
