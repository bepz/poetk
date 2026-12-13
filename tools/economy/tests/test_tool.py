import json
import re
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import entry_points
from pathlib import Path
from typing import Any, override
from urllib.parse import parse_qs, urlsplit

import pytest
from poetk_economy import ninja
from poetk_economy.ninja import CATEGORIES
from poetk_economy.panel import MAX_RESULTS
from poetk_economy.tool import Economy, EconomyConfig
from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QColor, QImage, QImageWriter
from pytestqt.qtbot import QtBot

from poetk import OverlayMode
from poetk.testing import ToolTester

LEAGUE = "Conquerors of Wraeclast"


def league(name: str, *, indexed: bool = True, hardcore: bool = False) -> Any:
    return {"name": name, "hardcore": hardcore, "indexed": indexed}


def leagues(*economy_leagues: Any) -> bytes:
    return json.dumps({"economyLeagues": list(economy_leagues)}).encode()


@dataclass(frozen=True)
class Item:
    """An item and its price, for an overview."""

    name: str
    divines: float
    change: float | None = 0
    icon: str = "http://127.0.0.1:1/none.png"


def overview(*items: Item) -> bytes:
    """poe.ninja's prices of a category, with 100 exalted orbs to a divine orb."""
    ids = [f"item-{number}" for number in range(len(items))]
    data = {
        "core": {"rates": {"exalted": 100.0}, "primary": "divine"},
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
    leagues: bytes = field(default_factory=lambda: leagues(league(LEAGUE)))
    overviews: dict[tuple[str, str], bytes] = field(default_factory=dict)
    files: dict[str, bytes] = field(default_factory=dict)
    """Other files, like pictures, by their path."""
    failing: set[str] = field(default_factory=set)
    """Paths, or category types, that fail with a server error."""
    requests: list[str] = field(default_factory=list)
    user_agents: list[str] = field(default_factory=list)

    def set_prices(
        self, category_type: str, *items: Item, league: str = LEAGUE
    ) -> None:
        self.overviews[league, category_type] = overview(*items)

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
        if parts.path == "/data/index-state":
            return 200, self.leagues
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
        ninja_server.requests.append(self.path)
        ninja_server.user_agents.append(self.headers.get("User-Agent", ""))
        status, body = ninja_server.answer(self.path)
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
    threading.Thread(target=http_server.serve_forever, daemon=True).start()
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


def wait_for_status(qtbot: QtBot, tool: Economy, pattern: str) -> None:
    qtbot.waitUntil(lambda: re.search(pattern, tool.status.text()) is not None)


def start(tester: ToolTester[Economy], qtbot: QtBot) -> Economy:
    """Start the tool, and wait until it loaded the prices."""
    tool = tester.start()
    wait_for_status(qtbot, tool, "on poe.ninja|Can't|no league")
    return tool


def rows(tool: Economy) -> list[tuple[str, str, str]]:
    return [
        (row.name.text(), row.price.text(), row.change.text())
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
    tool = start(tester, qtbot)

    tool.search_field.setText("of")

    assert rows(tool) == [
        ("Orb of Alchemy", "1.1 ex", "0%"),
        ("Omen of Light", "50 ex", "+12%"),
    ]
    assert tool.results.rows[1].name.toolTip() == "Omens\nTraded: 10 div a day"


def test_says_which_league_and_when_the_prices_are_from(
    tester: ToolTester[Economy], qtbot: QtBot
) -> None:
    tool = tester.start()

    assert tool.status.text() == "Loading prices from poe.ninja…"
    wait_for_status(qtbot, tool, rf"^{LEAGUE} on poe\.ninja, \d\d:\d\d\.$")


def test_asks_poe_ninja_for_every_category_as_poetk(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    start(tester, qtbot)

    types = {
        parse_qs(urlsplit(path).query).get("type", [""])[0] for path in server.requests
    }
    assert types >= {category.type for category in CATEGORIES}
    assert all(agent.startswith("poetk-economy/") for agent in server.user_agents)


def test_shows_results_only_while_searching(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1))
    tool = start(tester, qtbot)
    assert tool.results.isHidden()

    tool.search_field.setText("divine")
    assert not tool.results.isHidden()
    assert tool.results.note.isHidden()

    tool.search_field.clear()
    assert tool.results.isHidden()


def test_says_when_nothing_matches(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1))
    tool = start(tester, qtbot)

    tool.search_field.setText("mirror")

    assert rows(tool) == []
    assert tool.results.note.text() == "Nothing on the exchange matches “mirror”."


def test_shows_the_best_matches_and_how_many_more_there_are(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    runes = [Item(f"Rune {number}", 1) for number in range(MAX_RESULTS + 3)]
    server.set_prices("Runes", *runes)
    tool = start(tester, qtbot)

    tool.search_field.setText("rune")

    assert len(tool.results.rows) == MAX_RESULTS
    assert tool.results.note.text() == "3 more. Type more to find them."


def test_searching_is_for_interactive_mode(
    tester: ToolTester[Economy], qtbot: QtBot
) -> None:
    tool = start(tester, qtbot)
    tester.show()

    tester.mode = OverlayMode.PASSIVE
    assert not tool.search_field.isVisible()

    tester.mode = OverlayMode.INTERACTIVE
    assert tool.search_field.isVisible()


def test_shows_the_pictures_of_the_items(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices(
        "Currency", Item("Divine Orb", 1, icon=server.add_picture("/d.png"))
    )
    tool = start(tester, qtbot)

    tool.search_field.setText("divine")
    qtbot.waitUntil(lambda: not tool.results.rows[0].icon.pixmap().isNull())

    tool.search_field.setText("divine orb")
    assert not tool.results.rows[0].icon.pixmap().isNull()


def test_each_item_shows_its_own_picture(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices(
        "Currency",
        Item("Divine Orb", 1, icon=server.add_picture("/d.png")),
        Item("Divine Orb Shard", 0.1, icon=f"{server.url}/missing.png"),
    )
    tool = start(tester, qtbot)

    tool.search_field.setText("divine")
    divine, shard = tool.results.rows
    qtbot.waitUntil(lambda: not divine.icon.pixmap().isNull())

    assert shard.icon.pixmap().isNull()


def test_keeps_the_pictures_for_the_next_start(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices(
        "Currency", Item("Divine Orb", 1, icon=server.add_picture("/d.png"))
    )
    tool = start(tester, qtbot)
    tool.search_field.setText("divine")
    qtbot.waitUntil(lambda: not tool.results.rows[0].icon.pixmap().isNull())

    tool = start(tester, qtbot)
    tool.search_field.setText("divine")
    qtbot.waitUntil(lambda: not tool.results.rows[0].icon.pixmap().isNull())

    assert server.requests.count("/d.png") == 1


def test_tries_again_to_load_a_picture_that_failed(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1, icon=f"{server.url}/d.png"))
    tool = start(tester, qtbot)
    tool.search_field.setText("divine")
    qtbot.waitUntil(lambda: "/d.png" in server.requests)
    qtbot.wait(200)
    assert tool.results.rows[0].icon.pixmap().isNull()

    server.add_picture("/d.png")
    tool.search_field.setText("divine orb")

    qtbot.waitUntil(lambda: not tool.results.rows[0].icon.pixmap().isNull())


def test_shows_no_picture_for_what_isnt_one(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.files["/d.png"] = b"not a picture"
    server.set_prices("Currency", Item("Divine Orb", 1, icon=f"{server.url}/d.png"))
    tool = start(tester, qtbot)

    tool.search_field.setText("divine")
    qtbot.waitUntil(lambda: "/d.png" in server.requests)
    qtbot.wait(200)

    assert tool.results.rows[0].icon.pixmap().isNull()


def test_loads_the_prices_again(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1, change=0))
    tool = start(tester, qtbot)
    tool.search_field.setText("divine")

    server.set_prices("Currency", Item("Divine Orb", 1, change=5))
    tool.refresh()

    assert rows(tool) == [("Divine Orb", "1 div", "0%")]
    qtbot.waitUntil(lambda: rows(tool) == [("Divine Orb", "1 div", "+5%")])


def test_shows_the_prices_of_the_league_in_the_options(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.leagues = leagues(league(LEAGUE), league("Standard"))
    server.set_prices("Currency", Item("Divine Orb", 1))
    server.set_prices("Currency", Item("Divine Orb", 2), league="Standard")
    tool = start(tester, qtbot)
    tool.search_field.setText("divine")

    tester.config = EconomyConfig(league="standard")

    wait_for_status(qtbot, tool, "^Standard on poe.ninja")
    assert rows(tool) == [("Divine Orb", "2 div", "0%")]


def test_a_league_chosen_while_loading_wins(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.leagues = leagues(league(LEAGUE), league("Standard"))
    server.set_prices("Currency", Item("Divine Orb", 1))
    server.set_prices("Currency", Item("Divine Orb", 2), league="Standard")
    tool = tester.start()

    tester.config = EconomyConfig(league="Standard")
    wait_for_status(qtbot, tool, "^Standard on poe.ninja")
    qtbot.wait(200)

    tool.search_field.setText("divine")
    assert rows(tool) == [("Divine Orb", "2 div", "0%")]


def test_names_the_leagues_if_the_one_in_the_options_isnt_there(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.leagues = leagues(league(LEAGUE), league("Standard"))
    tester.config = EconomyConfig(league="Settlers")

    tool = start(tester, qtbot)

    assert tool.status.text() == (
        f"poe.ninja has no league named Settlers. Its leagues: {LEAGUE}, Standard."
    )


def test_asks_for_a_league_if_there_is_no_current_one(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.leagues = leagues(league("Standard", indexed=False))

    tool = start(tester, qtbot)

    assert tool.status.text() == (
        "poe.ninja collects no league's prices now. Choose a league in the options."
    )


def test_says_when_it_cant_load_the_leagues(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.failing.add("/data/index-state")

    tool = start(tester, qtbot)

    assert tool.status.text().startswith("Can't load prices from poe.ninja: ")


def test_says_when_it_cant_read_the_leagues(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.leagues = b"<html>Maintenance</html>"

    tool = start(tester, qtbot)

    assert tool.status.text() == (
        "Can't load prices from poe.ninja: "
        "its list of leagues isn't what poetk expects."
    )


def test_shows_the_categories_it_could_load(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.set_prices("Currency", Item("Divine Orb", 1))
    server.failing.add("Ritual")
    tool = start(tester, qtbot)

    tool.search_field.setText("divine")

    assert re.match(
        rf"^{LEAGUE} on poe\.ninja, .*\. Can't load Omens: ", tool.status.text()
    )
    assert rows(tool) == [("Divine Orb", "1 div", "0%")]


def test_names_the_categories_it_cant_read(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.overviews[LEAGUE, "Breach"] = b"{}"

    tool = start(tester, qtbot)

    assert tool.status.text().endswith(
        "Can't load Catalysts: its prices aren't what poetk expects."
    )


def test_says_when_it_cant_load_any_prices(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    server.failing.update(category.type for category in CATEGORIES)

    tool = start(tester, qtbot)

    assert tool.status.text().startswith("Can't load prices from poe.ninja: ")


def test_stops_while_loading(
    tester: ToolTester[Economy], server: NinjaServer, qtbot: QtBot
) -> None:
    tester.start()

    tester.stop()
    qtbot.wait(200)

    assert tester.tool is None
