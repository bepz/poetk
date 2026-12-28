from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from league_notebook import app
from league_prices import history as history_module
from league_prices.choice import Choice, data_dir
from league_prices.history import DIVINE, EXALTED, PriceHistory

from poetk import PriceUnit, StateFile

TODAY = datetime.now(UTC).date()
LEAGUES = ["Oldest", "Older", "Old", "New"]


@pytest.fixture(autouse=True)
def data_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Four leagues, whose prices go on until yesterday, and no connection."""
    monkeypatch.setenv("APPDATA", str(tmp_path))
    file = tmp_path / "history.parquet"
    days = {
        TODAY - timedelta(days=9 - number): {league: {DIVINE: 1.0, EXALTED: 0.01}}
        for number, league in enumerate(LEAGUES)
    }
    PriceHistory.empty().with_days(days).save(file)
    monkeypatch.setattr(history_module, "HISTORY_FILE", file)
    monkeypatch.setattr(history_module, "EXCHANGE_URL", "http://127.0.0.1:9")


def run() -> Mapping[str, Any]:
    """What the notebook's cells define."""
    _outputs, definitions = app.run()
    return definitions


def save(choice: Choice) -> None:
    StateFile(data_dir() / "choice.json", Choice).save(choice)


def test_compares_the_divine_orb_in_the_latest_leagues_at_first() -> None:
    prices = run()["prices"]

    assert set(prices["league"]) == {"Older", "Old", "New"}
    assert set(prices["item"]) == {"Divine Orb"}
    assert set(prices["price"]) == {100}


def test_remembers_the_choice() -> None:
    choice = Choice(
        leagues=["Oldest"],
        items=[EXALTED],
        unit=PriceUnit.DIVINE,
        logarithmic=True,
    )
    save(choice)

    assert run()["choice"] == choice


def test_says_when_nothing_has_prices() -> None:
    save(Choice(leagues=[]))

    assert "Choose leagues" in run()["graph"].text


def test_says_when_newer_prices_dont_load() -> None:
    assert "Can't load newer ones" in run()["status"]


def test_keeps_new_days(monkeypatch: pytest.MonkeyPatch) -> None:
    def update(history: PriceHistory, now: datetime) -> tuple[PriceHistory, None]:
        return history.with_days({TODAY: {}}), None

    monkeypatch.setattr(history_module, "update", update)

    assert run()["status"] == f"Prices up to {TODAY:%d %B %Y}."
    assert _saved_through() == TODAY


def _saved_through() -> date:
    return PriceHistory.load(data_dir() / "history.parquet").through
