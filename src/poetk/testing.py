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

A tool that shows prices gets them from `FakeNinja`, a poe.ninja for the
test::

    @pytest.fixture
    def tester(qapp: object, tmp_path: Path) -> Iterator[ToolTester[MyTool]]:
        with FakeNinja() as ninja:
            ninja.set_prices("Currency", NinjaItem("Divine Orb", 1))
            tester = ToolTester(MyTool, tmp_path, ninja=ninja)
            yield tester
            tester.stop()
"""

import json
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import TracebackType
from typing import Any, Self, override
from urllib.parse import parse_qs, urlsplit

from pydantic import BaseModel
from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QColor, QImage, QImageWriter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget

from poetk.actions import Actions
from poetk.client_log import ClientLog
from poetk.config import ConfigSection, ConfigStore
from poetk.hotkeys import HotkeyError
from poetk.leagues import League, PlayedLeague, bundled_leagues
from poetk.overlay import Overlay, OverlayMode
from poetk.panel import Panel
from poetk.prices import CATEGORIES, Prices
from poetk.tool import Tool, ToolContext, grab_screen

__all__ = ["LOG_TIME", "FakeHotkeys", "FakeNinja", "NinjaItem", "ToolTester"]

LOG_TIME = datetime(2025, 1, 12, 18, 3, 44)
"""When `ToolTester.log` says the game logged a line, unless told otherwise."""

NO_NINJA = "http://127.0.0.1:1"
"""Where tools look for poe.ninja in tests without `FakeNinja`: nowhere."""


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


@dataclass(frozen=True)
class NinjaItem:
    """An item and its price, as `FakeNinja` sends it."""

    name: str
    divines: float
    change: float | None = 0
    """How much its price changed over the last 7 days, in percent."""
    icon: str = f"{NO_NINJA}/none.png"
    """The address of its picture."""
    base: str = "Base"
    """Its base type, if it is of a category of stashes, like unique items."""
    variant: str | None = None
    """Tells it apart from items of the same name, like ``Rare``, if it is of a
    category of stashes."""
    listed_within: str | None = None
    """How recent the listings are that were counted, like ``3hours``, if it
    is of a category of stashes and has more than can be counted."""


class FakeNinja:
    """Answers like poe.ninja's API, with the prices that the test sets.

    It runs on this computer until it is closed, also by leaving a ``with``
    block. Its answers say not to keep prices, and to keep other files, like
    pictures, for a day. There are 100 exalted orbs and 20 chaos orbs to a
    divine orb.
    """

    def __init__(self) -> None:
        """Start answering, without prices."""
        self._server = _NinjaHttpServer(("127.0.0.1", 0), _NinjaHandler)
        self._server.ninja = self
        self.url = f"http://127.0.0.1:{self._server.server_port}"
        """Where its API is."""
        self.overviews: dict[tuple[str, str], bytes] = {}
        """What it answers for the prices of a category, by the league's id and
        the category's type. Set it to send what isn't prices."""
        self.files: dict[str, bytes] = {}
        """Other files, like pictures, by their path."""
        self.failing: set[str] = set()
        """Paths, or types of categories, that fail with a server error."""
        self.delay = 0.0
        """How long each answer takes, in seconds."""
        self.requests: list[str] = []
        """The paths that were asked for, with their query, in order."""
        self.user_agents: list[str] = []
        """Which program asked, for each request."""
        self.most_at_once = 0
        """The most requests that it answered at the same time."""
        self._at_once = 0
        self._lock = threading.Lock()
        # By default, the server takes up to half a second to notice that it
        # should stop.
        threading.Thread(
            target=self._server.serve_forever,
            kwargs={"poll_interval": 0.01},
            daemon=True,
        ).start()

    def __enter__(self) -> Self:
        """Answer until the ``with`` block ends."""
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Stop answering."""
        self.close()

    def close(self) -> None:
        """Stop answering."""
        self._server.shutdown()
        self._server.server_close()

    @property
    def loads(self) -> int:
        """How often the prices started to load, from the first category."""
        first = f"type={CATEGORIES[0].type}"
        return sum(request.endswith(first) for request in self.requests)

    def set_prices(
        self, category_type: str, *items: NinjaItem, league: League | None = None
    ) -> None:
        """Answer with ``items`` for the category of ``category_type``.

        Args:
            category_type: How the API calls the category, like ``Ritual``.
            items: The items and their prices.
            league: Whose prices they are; without it, the current league's.
        """
        league_id = (league or bundled_leagues().current).id
        self.overviews[league_id, category_type] = (
            _stash_overview(items)
            if category_type in _STASH_TYPES
            else _overview(items)
        )

    def add_picture(self, path: str) -> str:
        """Send a small picture at ``path``, and return its address."""
        image = QImage(8, 8, QImage.Format.Format_ARGB32)
        image.fill(QColor("gold"))
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        QImageWriter(buffer, QByteArray(b"png")).write(image)
        self.files[path] = bytes(data.data())
        return self.url + path

    def _track(self, change: int) -> None:
        """Count a request that starts (``1``) or ends (``-1``)."""
        with self._lock:
            self._at_once += change
            self.most_at_once = max(self.most_at_once, self._at_once)

    def _answer(self, target: str) -> tuple[int, bytes]:
        parts = urlsplit(target)
        query = {key: values[0] for key, values in parse_qs(parts.query).items()}
        if parts.path in self.failing or query.get("type") in self.failing:
            return 500, b"Server error"
        # Like poe.ninja, answer with no prices for what it has none of.
        if parts.path == "/economy/exchange/current/overview":
            key = (query["league"], query["type"])
            return 200, self.overviews.get(key, _overview(()))
        if parts.path == "/economy/stash/current/item/overview":
            key = (query["league"], query["type"])
            return 200, self.overviews.get(key, _stash_overview(()))
        if parts.path in self.files:
            return 200, self.files[parts.path]
        return 404, b"Not found"


_STASH_TYPES = {category.type for category in CATEGORIES if category.stash}

_CORE = {"rates": {"exalted": 100.0, "chaos": 20.0}, "primary": "divine"}


def _stash_overview(items: Sequence[NinjaItem]) -> bytes:
    """poe.ninja's prices of a category of stashes."""
    lines = [
        {
            "itemId": " ".join(filter(None, (item.name, item.base, item.variant))),
            "name": item.name,
            "baseType": item.base,
            "variant": item.variant,
            "icon": item.icon,
            "primaryValue": item.divines,
            "listingCount": 1234,
            "sparkLine": {"totalChange": item.change},
        }
        | ({"listedWithin": item.listed_within} if item.listed_within else {})
        for item in items
    ]
    return json.dumps({"core": _CORE, "lines": lines}).encode()


def _overview(items: Sequence[NinjaItem]) -> bytes:
    """poe.ninja's prices of a category of the exchange."""
    ids = [f"item-{number}" for number in range(len(items))]
    data = {
        "core": _CORE,
        "lines": [
            {
                "id": id,
                "primaryValue": item.divines,
                "volumePrimaryValue": 10.0,
                "sparkline": {"totalChange": item.change},
            }
            for id, item in zip(ids, items, strict=True)
        ],
        "items": [
            {"id": id, "name": item.name, "image": item.icon}
            for id, item in zip(ids, items, strict=True)
        ],
    }
    return json.dumps(data).encode()


class _NinjaHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        assert isinstance(self.server, _NinjaHttpServer)
        ninja = self.server.ninja
        ninja._track(1)
        ninja.requests.append(self.path)
        ninja.user_agents.append(self.headers.get("User-Agent", ""))
        status, body = ninja._answer(self.path)
        time.sleep(ninja.delay)
        ninja._track(-1)
        self.send_response(status)
        # Prices change within a test, pictures don't.
        picture = self.path in ninja.files
        self.send_header("Cache-Control", "max-age=86400" if picture else "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    @override
    def log_message(self, format: str, *args: Any) -> None:
        """Keep the test output clean."""


class _NinjaHttpServer(ThreadingHTTPServer):
    ninja: FakeNinja

    @override
    def handle_error(self, request: object, client_address: object) -> None:
        """Ignore requests that are cancelled, e.g. when a tool stops."""


class ToolTester[T: Tool[Any]]:
    """Runs a tool like poetk does, for tests."""

    def __init__(
        self,
        tool_class: type[T],
        folder: Path,
        tool_id: str = "tool",
        *,
        ninja: FakeNinja | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Prepare to run ``tool_class``, keeping its files in ``folder``.

        Args:
            tool_class: The tool to test.
            folder: Holds the options, the client log and the tool's data.
            tool_id: The tool's id, as in its entry point.
            ninja: Where the tool's prices come from. Without it, they
                can't load.
            clock: Decides when the prices load again, in seconds, see
                `Prices`.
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
        self._prices_cache = folder / "prices"
        self._ninja_url = NO_NINJA if ninja is None else ninja.url
        self._prices: Prices | None = None
        self._clock = clock
        self._screen: QImage | None = None
        self.chat: list[str] = []
        """What the tool sent in the game's chat."""
        self.chat_draft = ""
        """What the tool wrote into the game's chat without sending it."""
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
        self._prices = Prices(
            self._league, self._prices_cache, api_url=self._ninja_url, clock=self._clock
        )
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
            prices=self._prices,
            screen_grabber=self._grab_screen,
            chat_writer=self._write_to_chat,
        )
        self._tool = self._tool_class(self._context)
        self._tool.start()
        return self._tool

    def stop(self) -> None:
        """Stop the tool, if it runs, and remove its panels and hotkeys.

        Also cancels the downloads of its prices.
        """
        if self._tool is None or self._context is None or self._prices is None:
            return
        self._tool.stop()
        self._context._close()
        self._prices.close()
        self._tool = None
        self._context = None
        self._prices = None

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
    def screen(self) -> QImage | None:
        """What the screen shows, for tools that grab it, see `ToolContext.grab_screen`.

        Its `QImage.devicePixelRatio` is how much Windows scales the screen.
        Without it, the tool grabs what Qt's screen shows.
        """
        return self._screen

    @screen.setter
    def screen(self, screen: QImage | None) -> None:
        self._screen = screen

    def _write_to_chat(self, message: str, *, send: bool = True) -> None:
        if send:
            self.chat.append(message)
        else:
            self.chat_draft = message

    def _grab_screen(self, area: tuple[int, int, int, int] | None) -> QImage:
        if self._screen is None:
            return grab_screen(self._overlay.screen, area)
        if area is None:
            return self._screen.copy()
        ratio = self._screen.devicePixelRatio()
        x, y, width, height = (round(value * ratio) for value in area)
        part = self._screen.copy(x, y, width, height)
        part.setDevicePixelRatio(ratio)
        return part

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
