from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from league_prices import history as history_module
from league_prices import history_loader
from league_prices.history import DIVINE, EXALTED, PriceHistory
from league_prices.window import LeaguePricesWindow
from pytestqt.qtbot import QtBot

from poetk.testing import FakeNinja


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeNinja]:
    """A server in place of the exchange's, which has no history."""
    with FakeNinja() as server:
        monkeypatch.setattr(history_module, "EXCHANGE_URL", server.url)
        yield server


@pytest.fixture
def open_window(
    qtbot: QtBot, tmp_path: Path, server: FakeNinja, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Callable[[date], LeaguePricesWindow]]:
    """Opens the window with a history up to a day."""
    windows: list[LeaguePricesWindow] = []

    def open_window(through: date) -> LeaguePricesWindow:
        history = PriceHistory()
        history.add(through, {"Fate of the Vaal": {DIVINE: 1.0, EXALTED: 0.01}})
        monkeypatch.setattr(history_loader, "load_bundled_history", lambda: history)
        window = LeaguePricesWindow(tmp_path)
        qtbot.addWidget(window)
        windows.append(window)
        return window

    yield open_window
    for window in windows:
        window.stop()


def today() -> date:
    return datetime.now(UTC).date()


def test_shows_the_prices_and_says_up_to_when(
    open_window: Callable[[date], LeaguePricesWindow],
) -> None:
    window = open_window(today())

    lines = window.comparison.chart.lines
    assert [line.name for line in lines] == ["Fate of the Vaal"]
    assert window.status.text() == f"Prices up to {today():%d %B %Y}."


def test_loads_newer_days_when_it_opens(
    open_window: Callable[[date], LeaguePricesWindow], qtbot: QtBot
) -> None:
    window = open_window(today() - timedelta(days=2))

    assert " Loading " in window.status.text()
    # The server has no history.
    qtbot.waitUntil(lambda: "Can't load newer ones" in window.status.text())


def test_remembers_the_choice(
    open_window: Callable[[date], LeaguePricesWindow],
) -> None:
    window = open_window(today())
    window.comparison.logarithmic.click()

    assert open_window(today()).comparison.choice.logarithmic
