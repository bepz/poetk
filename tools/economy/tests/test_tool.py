import json
import logging
import re
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import entry_points
from pathlib import Path
from typing import Any, override
from urllib.parse import parse_qs, urlsplit

import pytest
from poetk_economy import ninja
from poetk_economy import tool as economy_tool
from poetk_economy.ninja import CATEGORIES, PriceUnit
from poetk_economy.panel import (
    CHANGE_COLUMN,
    COLUMNS,
    GRAPH_COLUMN,
    ITEM_COLUMN,
    MAX_RESULTS,
    PRICE_COLUMN,
    STAR_COLUMN,
    VISIBLE_ROWS,
)
from poetk_economy.tool import (
    LOADS_WHEN_SEARCHING,
    NO_FAVORITES,
    REFRESH_SECONDS,
    RETRY_SECONDS,
    SEARCH_HINT,
    Economy,
    EconomyConfig,
)
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPoint, Qt
from PySide6.QtGui import QColor, QImage, QImageWriter
from pytestqt.qtbot import QtBot

from poetk import League, OverlayMode, bundled_leagues
from poetk.testing import ToolTester

LEAGUE = bundled_leagues().current
STANDARD = League(id="Standard", name="Standard")


@dataclass(frozen=True)
class Item:
    """An item and its price, for an overview."""

    name: str
    divines: float
    change: float | None = 0
    icon: str = "http://127.0.0.1:1/none.png"


def overview(*items: Item) -> bytes:
    """poe.ninja's prices of a category, with 100 exalted orbs and 20 chaos
    orbs to a divine orb."""
    ids = [f"item-{number}" for number in range(len(items))]
    data = {
        "core": {"rates": {"exalted": 100.0, "chaos": 20.0}, "primary": "divine"},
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


@dataclass
class NinjaServer:
    """Answers like poe.ninja's API, with what the test puts in it."""

    url: str
    overviews: dict[tuple[str, str], bytes] = field(default_factory=dict)
    files: dict[str, bytes] = field(default_factory=dict)
    """Other files, like pictures, by their path."""
    failing: set[str] = field(default_factory=set)
    """Paths, or category types, that fail with a server error."""
    delay: float = 0
    """How long each answer takes, in seconds."""
    requests: list[str] = field(default_factory=list)
    user_agents: list[str] = field(default_factory=list)
    most_at_once: int = 0
    """The most requests that the server answered at the same time."""
    _at_once: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock)

    @property
    def loads(self) -> int:
        """How often the tool started to load the prices, from the first category."""
        first = f"type={CATEGORIES[0].type}"
        return sum(request.endswith(first) for request in self.requests)

    def track(self, change: int) -> None:
        """Count a request that starts (``1``) or ends (``-1``)."""
        with self._lock:
            self._at_once += change
            self.most_at_once = max(self.most_at_once, self._at_once)

    def set_prices(
        self, category_type: str, *items: Item, league: League = LEAGUE
    ) -> None:
        self.overviews[league.id, category_type] = overview(*items)

    def add_picture(self, path: str) -> str:
        """Serve a small picture at ``path``, and return its address."""
        image = QImage(8, 8, QImage.Format.Format_ARGB32)
        image.fill(QColor("gold"))
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        QImageWriter(buffer, QByteArray(b"png")).write(image)
        self.files[path] = bytes(data.data())
        return self.url + path

    def answer(self, target: str) -> tuple[int, bytes]:
        parts = urlsplit(target)
        query = {key: values[0] for key, values in parse_qs(parts.query).items()}
        if parts.path in self.failing or query.get("type") in self.failing:
            return 500, b"Server error"
        if parts.path == "/economy/exchange/current/overview":
            # Like poe.ninja, answer with no prices for what it has none of.
            empty = overview()
            return 200, self.overviews.get((query["league"], query["type"]), empty)
        if parts.path in self.files:
            return 200, self.files[parts.path]
        return 404, b"Not found"


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        assert isinstance(self.server, _Server)
        ninja_server = self.server.ninja
        ninja_server.track(1)
        ninja_server.requests.append(self.path)
        ninja_server.user_agents.append(self.headers.get("User-Agent", ""))
        status, body = ninja_server.answer(self.path)
        time.sleep(ninja_server.delay)
        ninja_server.track(-1)
        self.send_response(status)
        # Prices change within a test, pictures don't.
        picture = self.path in ninja_server.files
        self.send_header("Cache-Control", "max-age=86400" if picture else "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    @override
    def log_message(self, format: str, *args: Any) -> None:
        """Keep the test output clean."""


class _Server(ThreadingHTTPServer):
    ninja: NinjaServer

    @override
    def handle_error(self, request: object, client_address: object) -> None:
        """Ignore requests the tool cancels, e.g. when it stops."""


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Iterator[NinjaServer]:
    """A poe.ninja for the test, which the tool asks instead of the real one."""
    http_server = _Server(("127.0.0.1", 0), _Handler)
    ninja_server = NinjaServer(url=f"http://127.0.0.1:{http_server.server_port}")
    http_server.ninja = ninja_server
    # By default, the server takes up to half a second to notice that it should stop.
    threading.Thread(
        target=http_server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
    ).start()
    monkeypatch.setattr(ninja, "API_URL", ninja_server.url)
    yield ninja_server
    http_server.shutdown()
    http_server.server_close()


@pytest.fixture
def tester(
    qapp: object, tmp_path: Path, server: NinjaServer
) -> Iterator[ToolTester[Economy]]:
    tester = ToolTester(Economy, tmp_path, tool_id="economy")
    yield tester
    tester.stop()


@dataclass
class FakeClock:
    now: float = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> FakeClock:
    """The clock that decides when the prices load again."""
    fake = FakeClock()
    monkeypatch.setattr(economy_tool, "clock", fake)
    return fake


def wait_for_status(qtbot: QtBot, tool: Economy, pattern: str) -> None:
    qtbot.waitUntil(lambda: re.search(pattern, tool.status.text()) is not None)


def search(tool: Economy, qtbot: QtBot, query: str) -> None:
    """Search for ``query``, and wait until the prices loaded, if they do."""
    tool.search_field.setText(query)
    wait_for_status(qtbot, tool, "^Fetched from poe.ninja|Can't|no prices")


def rows(tool: Economy) -> list[tuple[str, str, str]]:
    return [
        (row.text(ITEM_COLUMN), row.text(PRICE_COLUMN), row.text(CHANGE_COLUMN))
        for row in tool.results.rows
    ]


def test_economy_is_registered_as_poetk_tool() -> None:
    (entry_point,) = entry_points(group="poetk.tools", name="economy")

    assert entry_point.load() is Economy


def test_finds_prices_in_every_category(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1), Item("Orb of Alchemy", 0.011))
    server.set_prices("Ritual", Item("Omen of Light", 0.5, change=12.3))
    tool = tester.start()

    search(tool, qtbot, "of")

    assert rows(tool) == [
        ("Orb of Alchemy", "1.1 ex", "0%"),
        ("Omen of Light", "50 ex", "+12%"),
    ]
    assert tool.results.rows[1].toolTip(ITEM_COLUMN) == "Omens\nTraded: 10 div"


def test_loads_no_prices_before_the_first_search(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    tool = tester.start()
    qtbot.wait(100)

    assert server.requests == []
    assert tool.status.text() == LOADS_WHEN_SEARCHING


def test_says_which_league_and_when_the_prices_are_from(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1))
    tool = tester.start()
    assert tool.context.panel.title == f"Economy ({LEAGUE.name})"

    tool.search_field.setText("divine")

    assert tool.status.text() == "Loading prices from poe.ninja…"
    wait_for_status(qtbot, tool, r"^Fetched from poe\.ninja at \d\d:\d\d\.$")


def test_asks_for_one_category_after_the_other_as_poetk(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.delay = 0.01
    tool = tester.start()

    search(tool, qtbot, "divine")

    types = [parse_qs(urlsplit(path).query)["type"][0] for path in server.requests]
    assert types == [category.type for category in CATEGORIES]
    assert server.most_at_once == 1
    assert all(agent.startswith("poetk-economy/") for agent in server.user_agents)


def test_loads_the_prices_again_once_they_are_an_hour_old(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot, clock: FakeClock
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1, change=0))
    tool = tester.start()
    search(tool, qtbot, "divine")
    server.set_prices("Currency", Item("Divine Orb", 1, change=5))

    clock.now += REFRESH_SECONDS - 1
    search(tool, qtbot, "divine orb")
    assert server.loads == 1

    clock.now += 1
    search(tool, qtbot, "divine")
    qtbot.waitUntil(lambda: rows(tool) == [("Divine Orb", "1 div", "+5%")])
    assert server.loads == 2


def test_loads_once_while_the_user_types(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    tool = tester.start()

    for query in ("d", "di", "div"):
        tool.search_field.setText(query)
    search(tool, qtbot, "divi")

    assert server.loads == 1


def test_tries_again_a_minute_after_loading_failed(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot, clock: FakeClock
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1))
    server.failing.add("Currency")
    tool = tester.start()
    search(tool, qtbot, "divine")
    server.failing.clear()

    clock.now += RETRY_SECONDS - 1
    search(tool, qtbot, "divine orb")
    assert rows(tool) == []

    clock.now += 1
    search(tool, qtbot, "divine")
    qtbot.waitUntil(lambda: rows(tool) == [("Divine Orb", "1 div", "0%")])


def test_shows_results_while_searching_else_how_to_keep_prices(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1))
    tool = tester.start()
    assert tool.results.note.text() == NO_FAVORITES

    search(tool, qtbot, "divine")
    assert rows(tool) == [("Divine Orb", "1 div", "0%")]
    assert tool.results.note.isHidden()

    tool.search_field.clear()
    assert rows(tool) == []
    assert tool.results.note.text() == NO_FAVORITES


def test_shows_prices_in_the_currencies_of_the_options(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Orb of Alchemy", 0.011))
    tool = tester.start()
    search(tool, qtbot, "alchemy")
    one_line = tool.results.list.sizeHint().height()

    tester.config = EconomyConfig(prices_in={PriceUnit.DIVINE, PriceUnit.CHAOS})

    assert rows(tool) == [("Orb of Alchemy", "0.011 div\n0.22 chaos", "0%")]
    assert tool.results.list.sizeHint().height() > one_line
    assert server.loads == 1


def test_says_when_nothing_matches(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1))
    tool = tester.start()

    search(tool, qtbot, "mirror")

    assert rows(tool) == []
    assert tool.results.note.text() == "Nothing on the exchange matches “mirror”."


def test_shows_the_best_matches_and_how_many_more_there_are(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    runes = [Item(f"Rune {number}", 1) for number in range(MAX_RESULTS + 3)]
    server.set_prices("Runes", *runes)
    tool = tester.start()

    search(tool, qtbot, "rune")

    assert len(tool.results.rows) == MAX_RESULTS
    assert tool.results.note.text() == "3 more. Type more to find them."


@pytest.mark.parametrize(("found", "scrolls"), [(VISIBLE_ROWS, False), (20, True)])
def test_shows_twelve_results_and_scrolls_to_the_others(
    tester: ToolTester[Economy],
    server: NinjaServer,
    qtbot: QtBot,
    found: int,
    scrolls: bool,
) -> None:
    server.set_prices("Runes", *(Item(f"Rune {number}", 1) for number in range(found)))
    tool = tester.start()
    tester.show()
    tester.mode = OverlayMode.INTERACTIVE

    search(tool, qtbot, "rune")

    price_list = tool.results.list
    qtbot.waitUntil(lambda: price_list.height() == price_list.sizeHint().height())
    qtbot.waitUntil(lambda: (price_list.verticalScrollBar().maximum() > 0) == scrolls)
    assert len(tool.results.rows) == found


def test_searching_is_for_interactive_mode(tester: ToolTester[Economy]) -> None:
    tool = tester.start()
    tester.show()

    tester.mode = OverlayMode.PASSIVE
    assert not tool.search_field.isVisible()

    tester.mode = OverlayMode.INTERACTIVE
    assert tool.search_field.isVisible()


def test_search_field_explains_regular_expressions(
    tester: ToolTester[Economy],
) -> None:
    tool = tester.start()

    assert tool.search_field.toolTip() == SEARCH_HINT


def test_shows_the_pictures_of_the_items(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    icon = server.add_picture("/d.png")
    server.set_prices("Currency", Item("Divine Orb", 1, icon=icon))
    tool = tester.start()

    search(tool, qtbot, "divine")
    qtbot.waitUntil(lambda: not tool.results.rows[0].icon(ITEM_COLUMN).isNull())

    tool.search_field.setText("divine orb")
    assert not tool.results.rows[0].icon(ITEM_COLUMN).isNull()


def test_each_item_shows_its_own_picture(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices(
        "Currency",
        Item("Divine Orb", 1, icon=server.add_picture("/d.png")),
        Item("Divine Orb Shard", 0.1, icon=f"{server.url}/missing.png"),
    )
    tool = tester.start()

    search(tool, qtbot, "divine")
    divine, shard = tool.results.rows
    qtbot.waitUntil(lambda: not divine.icon(ITEM_COLUMN).isNull())

    assert shard.icon(ITEM_COLUMN).isNull()


def click_header(tool: Economy, qtbot: QtBot, column: int) -> None:
    header = tool.results.list.header()
    middle = header.sectionSize(column) // 2
    position = QPoint(header.sectionViewportPosition(column) + middle, 5)
    qtbot.mouseClick(header.viewport(), Qt.MouseButton.LeftButton, pos=position)


def titles(tool: Economy) -> list[str]:
    header = tool.results.list.headerItem()
    return [header.text(column) for column in range(header.columnCount())]


def names(tool: Economy) -> list[str]:
    return [name for name, _, _ in rows(tool)]


@pytest.fixture
def searched(tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot) -> Economy:
    """The tool after a search, with the best match first."""
    server.set_prices(
        "Currency",
        Item("Orb", 2, change=5),
        Item("Orb of Chance", 0.5, change=None),
        Item("Chaos Orb", 0.05, change=-10),
        Item("Mirror Orb", 300, change=20),
    )
    tool = tester.start()
    tester.mode = OverlayMode.INTERACTIVE
    tester.show()
    search(tool, qtbot, "orb")
    return tool


@pytest.mark.parametrize(
    ("column", "ascending", "descending"),
    [
        (
            ITEM_COLUMN,
            ["Chaos Orb", "Mirror Orb", "Orb", "Orb of Chance"],
            ["Orb of Chance", "Orb", "Mirror Orb", "Chaos Orb"],
        ),
        (
            PRICE_COLUMN,
            ["Chaos Orb", "Orb of Chance", "Orb", "Mirror Orb"],
            ["Mirror Orb", "Orb", "Orb of Chance", "Chaos Orb"],
        ),
        (
            CHANGE_COLUMN,  # An unknown change is always last.
            ["Chaos Orb", "Orb", "Mirror Orb", "Orb of Chance"],
            ["Mirror Orb", "Orb", "Chaos Orb", "Orb of Chance"],
        ),
    ],
)
def test_clicking_a_header_sorts_by_its_column(
    searched: Economy,
    qtbot: QtBot,
    column: int,
    ascending: list[str],
    descending: list[str],
) -> None:
    best_match_first = names(searched)

    click_header(searched, qtbot, column)
    assert names(searched) == ascending
    assert titles(searched)[column] == f"{COLUMNS[column]} ▲"

    click_header(searched, qtbot, column)
    assert names(searched) == descending
    assert titles(searched)[column] == f"{COLUMNS[column]} ▼"

    click_header(searched, qtbot, column)
    assert names(searched) == best_match_first
    assert titles(searched) == list(COLUMNS)


def test_clicking_another_header_sorts_ascending_by_that_one(
    searched: Economy, qtbot: QtBot
) -> None:
    click_header(searched, qtbot, ITEM_COLUMN)
    click_header(searched, qtbot, ITEM_COLUMN)

    click_header(searched, qtbot, PRICE_COLUMN)

    assert names(searched)[0] == "Chaos Orb"
    assert titles(searched) == ["", "Item", "Price ▲", "7 days", ""]


def test_columns_without_a_title_dont_sort(searched: Economy, qtbot: QtBot) -> None:
    click_header(searched, qtbot, PRICE_COLUMN)
    by_price = names(searched)

    click_header(searched, qtbot, STAR_COLUMN)
    click_header(searched, qtbot, GRAPH_COLUMN)

    assert names(searched) == by_price
    assert titles(searched)[PRICE_COLUMN] == "Price ▲"


def test_sorts_all_matches_and_not_only_those_that_show(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    runes = [Item(f"Rune {number}", number) for number in range(1, MAX_RESULTS + 4)]
    server.set_prices("Runes", *runes)
    tool = tester.start()
    tester.mode = OverlayMode.INTERACTIVE
    tester.show()
    search(tool, qtbot, "rune")

    click_header(tool, qtbot, PRICE_COLUMN)
    assert names(tool)[0] == "Rune 1"

    click_header(tool, qtbot, PRICE_COLUMN)
    assert names(tool)[0] == f"Rune {MAX_RESULTS + 3}"


def test_keeps_the_pictures_for_the_next_start(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    icon = server.add_picture("/d.png")
    server.set_prices("Currency", Item("Divine Orb", 1, icon=icon))
    tool = tester.start()
    search(tool, qtbot, "divine")
    qtbot.waitUntil(lambda: not tool.results.rows[0].icon(ITEM_COLUMN).isNull())

    tool = tester.start()
    search(tool, qtbot, "divine")
    qtbot.waitUntil(lambda: not tool.results.rows[0].icon(ITEM_COLUMN).isNull())

    assert server.requests.count("/d.png") == 1


def test_tries_again_to_load_a_picture_that_failed(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1, icon=f"{server.url}/d.png"))
    tool = tester.start()
    search(tool, qtbot, "divine")
    qtbot.waitUntil(lambda: "/d.png" in server.requests)
    qtbot.wait(200)
    assert tool.results.rows[0].icon(ITEM_COLUMN).isNull()

    server.add_picture("/d.png")
    tool.search_field.setText("divine orb")

    qtbot.waitUntil(lambda: not tool.results.rows[0].icon(ITEM_COLUMN).isNull())


def test_shows_no_picture_for_what_isnt_one(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.files["/d.png"] = b"not a picture"
    server.set_prices("Currency", Item("Divine Orb", 1, icon=f"{server.url}/d.png"))
    tool = tester.start()

    search(tool, qtbot, "divine")
    qtbot.waitUntil(lambda: "/d.png" in server.requests)
    qtbot.wait(200)

    assert tool.results.rows[0].icon(ITEM_COLUMN).isNull()


def test_shows_the_prices_of_the_league_the_user_plays_in(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1))
    server.set_prices("Currency", Item("Divine Orb", 2), league=STANDARD)
    tool = tester.start()
    search(tool, qtbot, "divine")

    tester.league = STANDARD

    assert rows(tool) == []
    assert tool.context.panel.title == "Economy (Standard)"
    wait_for_status(qtbot, tool, "^Fetched from poe.ninja")
    assert rows(tool) == [("Divine Orb", "2 div", "0%")]


def test_waits_for_a_search_to_load_another_league(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    tool = tester.start()
    search(tool, qtbot, "divine")
    tool.search_field.clear()

    tester.league = STANDARD
    qtbot.wait(100)

    assert server.loads == 1
    assert tool.status.text() == LOADS_WHEN_SEARCHING


def test_a_league_chosen_while_loading_wins(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1))
    server.set_prices("Currency", Item("Divine Orb", 2), league=STANDARD)
    tool = tester.start()
    tool.search_field.setText("divine")

    tester.league = STANDARD
    wait_for_status(qtbot, tool, "^Fetched from poe.ninja")
    qtbot.wait(200)

    assert rows(tool) == [("Divine Orb", "2 div", "0%")]


def test_says_when_there_are_no_prices_of_the_league(
    tester: ToolTester[Economy], qtbot: QtBot
) -> None:
    tester.league = League(id="Settlers", name="Settlers")
    tool = tester.start()

    search(tool, qtbot, "divine")

    assert tool.status.text() == "poe.ninja has no prices of Settlers."


def test_asks_for_no_more_prices_when_poe_ninja_is_down(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.failing.update(category.type for category in CATEGORIES)
    tool = tester.start()

    search(tool, qtbot, "divine")

    assert tool.status.text().startswith("Can't load prices from poe.ninja: ")
    assert len(server.requests) == 1


def test_shows_the_categories_it_could_load(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1))
    server.failing.add("Ritual")
    tool = tester.start()

    search(tool, qtbot, "divine")

    assert re.match(
        r"^Fetched from poe\.ninja at .*\. Can't load Omens: ", tool.status.text()
    )
    assert rows(tool) == [("Divine Orb", "1 div", "0%")]


def test_names_the_categories_it_cant_read(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.overviews[LEAGUE.id, "Breach"] = b"{}"
    tool = tester.start()

    search(tool, qtbot, "divine")

    assert tool.status.text().endswith(
        "Can't load Catalysts: its prices aren't what poetk expects."
    )


def test_says_when_it_cant_read_any_prices(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    for category in CATEGORIES:
        server.overviews[LEAGUE.id, category.type] = b"{}"
    tool = tester.start()

    search(tool, qtbot, "divine")

    assert tool.status.text().startswith("Can't load prices from poe.ninja: ")


@pytest.fixture
def logged(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    """What the tool logs, also information."""
    caplog.set_level(logging.INFO, logger="poetk_economy")
    return caplog


def logs(logged: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    return [(record.levelname, record.getMessage()) for record in logged.records]


def test_logs_each_load_with_its_requests(
    tester: ToolTester[Economy],
    server: NinjaServer,
    qtbot: QtBot,
    logged: pytest.LogCaptureFixture,
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1), Item("Exalted Orb", 0.01))
    tool = tester.start()

    search(tool, qtbot, "divine")

    assert logs(logged) == [
        (
            "INFO",
            f"Loaded 2 prices of {LEAGUE.name} from poe.ninja "
            f"with {len(CATEGORIES)} requests in 0.0 s.",
        )
    ]


def test_warns_of_categories_it_cant_load(
    tester: ToolTester[Economy],
    server: NinjaServer,
    qtbot: QtBot,
    logged: pytest.LogCaptureFixture,
) -> None:
    server.overviews[LEAGUE.id, "Breach"] = b"{}"
    tool = tester.start()

    search(tool, qtbot, "divine")

    ((level, message),) = logs(logged)
    assert level == "WARNING"
    assert message.endswith(
        "s. Can't load Catalysts: its prices aren't what poetk expects."
    )


def test_warns_when_poe_ninja_is_down(
    tester: ToolTester[Economy],
    server: NinjaServer,
    qtbot: QtBot,
    logged: pytest.LogCaptureFixture,
) -> None:
    server.failing.add(CATEGORIES[0].type)
    tool = tester.start()

    search(tool, qtbot, "divine")

    assert logs(logged) == [("WARNING", tool.status.text())]


def test_stops_while_loading(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    tool = tester.start()
    tool.search_field.setText("divine")

    tester.stop()
    qtbot.wait(200)

    assert tester.tool is None


def click_star(tool: Economy, row: int) -> None:
    price_list = tool.results.list
    price_list.itemClicked.emit(tool.results.rows[row], STAR_COLUMN)


def save_favorites(tester: ToolTester[Economy], *favorites: str) -> None:
    state = {"favorites": list(favorites)}
    tester.data_dir.mkdir(parents=True, exist_ok=True)
    (tester.data_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")


def test_shows_in_interactive_mode_only_without_favorites(
    tester: ToolTester[Economy],
) -> None:
    tool = tester.start()

    assert tool.favorites == []
    assert tool.context.panel.interactive_only


def test_starred_items_are_favorites_shown_while_not_searching(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1), Item("Chaos Orb", 0.05))
    tool = tester.start()
    search(tool, qtbot, "chaos")

    click_star(tool, 0)

    assert tool.favorites == ["Currency/item-1"]
    assert not tool.context.panel.interactive_only
    assert tool.results.rows[0].toolTip(STAR_COLUMN) == "Remove from favorites"
    tool.search_field.clear()
    assert rows(tool) == [("Chaos Orb", "5 ex", "0%")]
    assert tool.results.note.isHidden()


def test_clicking_a_starred_item_removes_the_favorite(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1))
    save_favorites(tester, "Currency/item-0")
    tool = tester.start()
    wait_for_status(qtbot, tool, "^Fetched from poe.ninja")
    assert tool.results.rows[0].toolTip(STAR_COLUMN) == "Remove from favorites"

    click_star(tool, 0)

    assert tool.favorites == []
    assert tool.context.panel.interactive_only
    assert rows(tool) == []
    assert tool.results.note.text() == NO_FAVORITES


def test_clicking_elsewhere_in_a_row_keeps_the_favorites(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1))
    tool = tester.start()
    search(tool, qtbot, "divine")

    tool.results.list.itemClicked.emit(tool.results.rows[0], ITEM_COLUMN)

    assert tool.favorites == []


def test_keeps_the_favorites_in_their_order_for_the_next_start(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1), Item("Chaos Orb", 0.05))
    tool = tester.start()
    search(tool, qtbot, "orb")
    click_star(tool, 1)
    click_star(tool, 0)
    tester.stop()

    tool = tester.start()

    assert tool.favorites == ["Currency/item-1", "Currency/item-0"]
    wait_for_status(qtbot, tool, "^Fetched from poe.ninja")
    assert [row[0] for row in rows(tool)] == ["Chaos Orb", "Divine Orb"]


def test_favorites_load_their_prices_at_start_and_show_while_playing(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Runes", Item("Iron Rune", 0.01), Item("Desert Rune", 0.02))
    save_favorites(tester, "Runes/item-1", "Currency/gone")
    tool = tester.start()
    tester.show()

    assert tool.status.text() == "Loading prices from poe.ninja…"
    wait_for_status(qtbot, tool, "^Fetched from poe.ninja")
    assert tester.frame(tool.context.panel).isVisible()
    assert rows(tool) == [("Desert Rune", "2 ex", "0%")]
    assert not tool.results.list.stars_visible


def test_playing_shows_the_favorites_instead_of_the_search(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1), Item("Chaos Orb", 0.05))
    save_favorites(tester, "Currency/item-0")
    tool = tester.start()
    tester.mode = OverlayMode.INTERACTIVE
    search(tool, qtbot, "chaos")
    assert tool.results.list.stars_visible

    tester.mode = OverlayMode.PASSIVE

    assert tool.search_field.text() == ""
    assert rows(tool) == [("Divine Orb", "1 div", "0%")]
    assert not tool.results.list.stars_visible


def test_loads_the_prices_of_favorites_again_once_they_are_an_hour_old(
    qapp: object,
    tmp_path: Path,
    server: NinjaServer,
    qtbot: QtBot,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(economy_tool, "CHECK_SECONDS", 0.01)
    server.set_prices("Currency", Item("Divine Orb", 1, change=0))
    tester = ToolTester(Economy, tmp_path, tool_id="economy")
    save_favorites(tester, "Currency/item-0")
    tool = tester.start()
    wait_for_status(qtbot, tool, "^Fetched from poe.ninja")
    server.set_prices("Currency", Item("Divine Orb", 1, change=5))

    clock.now += REFRESH_SECONDS

    qtbot.waitUntil(lambda: rows(tool) == [("Divine Orb", "1 div", "+5%")])
    assert server.loads == 2
    tester.stop()


def test_favorites_can_stay_out_of_passive_mode(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1))
    save_favorites(tester, "Currency/item-0")
    tester.config = EconomyConfig(favorites_while_playing=False)
    tool = tester.start()
    qtbot.wait(100)

    assert tool.context.panel.interactive_only
    assert server.requests == []

    tester.mode = OverlayMode.INTERACTIVE
    wait_for_status(qtbot, tool, "^Fetched from poe.ninja")
    assert rows(tool) == [("Divine Orb", "1 div", "0%")]


def test_showing_favorites_while_playing_keeps_the_prices(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1))
    save_favorites(tester, "Currency/item-0")
    tool = tester.start()
    wait_for_status(qtbot, tool, "^Fetched from poe.ninja")

    tester.config = EconomyConfig(favorites_while_playing=False)
    assert tool.context.panel.interactive_only
    tester.config = EconomyConfig(favorites_while_playing=True)

    assert not tool.context.panel.interactive_only
    assert rows(tool) == [("Divine Orb", "1 div", "0%")]
    assert server.loads == 1
