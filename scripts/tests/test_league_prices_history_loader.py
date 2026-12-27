import json
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from league_prices import history as history_module
from league_prices import history_loader
from league_prices.history import DIVINE, EXALTED, PriceHistory, day_url
from league_prices.history_loader import HistoryLoader
from pytestqt.qtbot import QtBot

from poetk import PriceUnit
from poetk.testing import FakeNinja

SHIPPED_THROUGH = date(2026, 1, 10)
NOW = datetime(2026, 1, 12, 20, tzinfo=UTC)
DAYS = [date(2026, 1, 11), date(2026, 1, 12)]


def path(day: date) -> str:
    return "/" + day_url(day).rpartition("/")[2]


def trades(day: date, exalted: float) -> bytes:
    """The exchange's answer for ``day``, with ``exalted`` orbs to a divine orb."""
    volumes = {EXALTED: exalted, DIVINE: 1}
    return json.dumps(
        {
            "next_change_id": int(path(day)[1:]) + 3600,
            "markets": [{"league": "Fate of the Vaal", "volume_traded": volumes}],
        }
    ).encode()


@pytest.fixture
def exchange(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeNinja]:
    """Publishes the exchange's history for the test."""
    with FakeNinja() as server:
        monkeypatch.setattr(history_module, "EXCHANGE_URL", server.url)
        for number, day in enumerate(DAYS, 1):
            server.files[path(day)] = trades(day, 100 * number)
        yield server


@pytest.fixture
def loader(
    qapp: object, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[HistoryLoader]:
    monkeypatch.setattr(
        history_loader,
        "load_bundled_history",
        lambda: PriceHistory(through=SHIPPED_THROUGH),
    )
    loader = HistoryLoader(tmp_path, lambda: None, clock=lambda: NOW)
    yield loader
    loader.close()


def load(loader: HistoryLoader, qtbot: QtBot) -> None:
    loader.update()
    qtbot.waitUntil(lambda: loader.missing_days == 0)


def divine_prices(loader: HistoryLoader) -> list[tuple[int, float]]:
    return loader.history.series("Fate of the Vaal", DIVINE, PriceUnit.EXALTED)


def test_loads_the_days_since_the_shipped_history_one_by_one(
    loader: HistoryLoader, exchange: FakeNinja, qtbot: QtBot
) -> None:
    loader.update()
    loader.update()
    assert loader.missing_days == 2
    qtbot.waitUntil(lambda: loader.missing_days == 0)

    assert divine_prices(loader) == [(1, 100), (2, 200)]
    assert exchange.requests == [path(day) for day in DAYS]
    assert exchange.most_at_once == 1


def test_keeps_the_days_it_loaded(
    loader: HistoryLoader, exchange: FakeNinja, qtbot: QtBot, tmp_path: Path
) -> None:
    load(loader, qtbot)
    load(loader, qtbot)
    after_restart = HistoryLoader(tmp_path, lambda: None, clock=lambda: NOW)
    after_restart.update()

    assert divine_prices(after_restart) == [(1, 100), (2, 200)]
    assert len(exchange.requests) == 2
    after_restart.close()


def test_loads_the_missing_days_again_after_an_error(
    loader: HistoryLoader, exchange: FakeNinja, qtbot: QtBot
) -> None:
    exchange.failing.add(path(DAYS[1]))
    load(loader, qtbot)
    assert loader.error is not None
    assert divine_prices(loader) == [(1, 100)]

    exchange.failing.clear()
    load(loader, qtbot)

    assert loader.error is None
    assert divine_prices(loader) == [(1, 100), (2, 200)]


def test_says_when_the_answer_isnt_the_history(
    loader: HistoryLoader, exchange: FakeNinja, qtbot: QtBot
) -> None:
    exchange.files[path(DAYS[0])] = b"<html>"

    load(loader, qtbot)

    assert loader.error == "the exchange's history isn't what poetk expects"


def test_the_clock_is_the_time_now(qapp: object, tmp_path: Path) -> None:
    assert history_loader._utc_now().tzinfo is UTC
