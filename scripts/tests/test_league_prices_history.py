import json
from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from league_prices import history as history_module
from league_prices.history import (
    CHAOS,
    DIVINE,
    EXALTED,
    FIRST_DAY,
    HISTORY_FILE,
    PriceHistory,
    day_url,
    days_after,
    download_day,
    load_latest,
    parse_day,
    update,
)

from poetk.testing import FakeNinja

DAY = date(2026, 1, 10)
MIRROR = "Metadata/Items/Currency/CurrencyDuplicate"
RUNE = "Rune"


def trades(
    *markets: Mapping[str, float], league: str = "Fate of the Vaal", day: date = DAY
) -> bytes:
    """The exchange's answer for ``day``, with how much each market traded."""
    next_hour = int(day_url(day).rpartition("/")[2]) + 3600
    return json.dumps(
        {
            "next_change_id": next_hour,
            "markets": [
                {"league": league, "volume_traded": volumes} for volumes in markets
            ],
        }
    ).encode()


def test_prices_are_the_average_of_all_trades_for_currencies() -> None:
    data = trades(
        {EXALTED: 1000, DIVINE: 10},
        {CHAOS: 100, DIVINE: 5},
        {MIRROR: 1, DIVINE: 300},
        {MIRROR: 1, EXALTED: 50_000},
        {RUNE: 4, CHAOS: 40},
    )

    assert parse_day(data, DAY) == {
        "Fate of the Vaal": {
            DIVINE: 1.0,
            EXALTED: 0.01,
            CHAOS: 0.05,
            MIRROR: 400.0,
            RUNE: 0.5,
        }
    }


def test_markets_without_trades_give_no_price() -> None:
    data = trades({EXALTED: 1000, DIVINE: 10}, {MIRROR: 0, DIVINE: 0})

    assert parse_day(data, DAY) == {"Fate of the Vaal": {DIVINE: 1.0, EXALTED: 0.01}}


def test_a_league_without_trades_of_exalted_for_divine_orbs_has_no_prices() -> None:
    assert parse_day(trades({MIRROR: 1, DIVINE: 300}), DAY) == {}


@pytest.mark.parametrize(
    "league",
    ["Standard", "Hardcore", "HC Fate of the Vaal", "My league (PL76926)"],
)
def test_leaves_out_permanent_hardcore_and_private_leagues(league: str) -> None:
    assert parse_day(trades({EXALTED: 100, DIVINE: 1}, league=league), DAY) == {}


@pytest.mark.parametrize(
    ("day", "leagues"),
    [(date(2025, 4, 3), ["Early Access"]), (date(2025, 4, 4), [])],
)
def test_early_access_is_a_league_until_the_first_challenge_league(
    day: date, leagues: list[str]
) -> None:
    data = trades({EXALTED: 100, DIVINE: 1}, league="Early Access", day=day)

    assert list(parse_day(data, day)) == leagues


def test_refuses_trades_that_arent_published_yet() -> None:
    end_of_history = trades(day=date(2026, 1, 9))

    with pytest.raises(ValueError, match="aren't published yet"):
        parse_day(end_of_history, DAY)


@pytest.mark.parametrize(
    ("now", "days"),
    [
        (datetime(2026, 1, 12, 19, 4, tzinfo=UTC), [date(2026, 1, 11)]),
        (
            datetime(2026, 1, 12, 19, 5, tzinfo=UTC),
            [date(2026, 1, 11), date(2026, 1, 12)],
        ),
        (datetime(2026, 1, 10, 20, 0, tzinfo=UTC), []),
        (datetime(2026, 1, 9, 20, 0, tzinfo=UTC), []),
    ],
)
def test_a_day_is_published_once_its_hour_is_over(
    now: datetime, days: list[date]
) -> None:
    assert days_after(DAY, now) == days


@pytest.fixture
def history() -> PriceHistory:
    """Four days of a league, with a mirror traded on the second and the last."""
    return PriceHistory.empty().with_days(
        {
            DAY: {"A": {DIVINE: 1, EXALTED: 0.01}},
            date(2026, 1, 11): {"A": {DIVINE: 1, EXALTED: 0.01, MIRROR: 300}},
            date(2026, 1, 12): {"A": {DIVINE: 1, EXALTED: 0.02}},
            date(2026, 1, 13): {"A": {DIVINE: 1, EXALTED: 0.02, MIRROR: 400}},
        }
    )


@pytest.mark.parametrize(
    ("unit", "prices"),
    [(DIVINE, [(2, 300), (4, 400)]), (EXALTED, [(2, 30_000), (4, 20_000)])],
)
def test_days_count_from_the_first_day_of_the_league(
    history: PriceHistory, unit: str, prices: list[tuple[int, float]]
) -> None:
    assert history.compare(["A"], [MIRROR], unit).rows() == [
        ("A", MIRROR, day, price) for day, price in prices
    ]
    assert history.items == {DIVINE, EXALTED, MIRROR}


@pytest.mark.parametrize(
    ("league", "item", "unit"),
    [("B", DIVINE, DIVINE), ("A", RUNE, DIVINE), ("A", DIVINE, CHAOS)],
)
def test_unknown_leagues_items_and_rates_have_no_prices(
    history: PriceHistory, league: str, item: str, unit: str
) -> None:
    assert history.compare([league], [item], unit).is_empty()


def test_the_longest_saved_history_is_the_latest(
    history: PriceHistory, tmp_path: Path
) -> None:
    # No league ran on its last day.
    longer = history.with_days({date(2026, 1, 14): {}})
    longer.save(tmp_path / "longer.parquet")
    history.save(tmp_path / "shorter.parquet")

    latest = load_latest(
        tmp_path / "shorter.parquet",
        tmp_path / "longer.parquet",
        tmp_path / "missing.parquet",
    )

    assert latest.through == date(2026, 1, 14)
    assert latest.prices.equals(history.prices.sort("league", "item", "date"))


def test_update_adds_the_missing_days() -> None:
    def download(day: date) -> bytes:
        return trades({EXALTED: day.day * 10, DIVINE: 1}, day=day)

    now = datetime(2026, 1, 13, 20, tzinfo=UTC)
    history, error = update(PriceHistory.empty(through=DAY), now, download)

    assert error is None
    assert history.through == date(2026, 1, 13)
    prices = history.compare(["Fate of the Vaal"], [DIVINE], EXALTED)["price"]
    assert [round(price) for price in prices] == [110, 120, 130]


def test_update_keeps_the_days_before_one_that_fails() -> None:
    def download(day: date) -> bytes:
        if day > DAY + timedelta(days=1):
            raise OSError("no connection")
        return trades({EXALTED: 100, DIVINE: 1}, day=day)

    now = datetime(2026, 1, 13, 20, tzinfo=UTC)
    history, error = update(PriceHistory.empty(through=DAY), now, download)

    assert error == "no connection"
    assert history.through == date(2026, 1, 11)


def test_downloads_the_trades_of_a_day(monkeypatch: pytest.MonkeyPatch) -> None:
    with FakeNinja() as server:
        monkeypatch.setattr(history_module, "EXCHANGE_URL", server.url)
        server.files["/" + day_url(DAY).rpartition("/")[2]] = b"trades"

        assert download_day(DAY) == b"trades"


def test_the_history_in_the_repository_starts_with_the_exchange() -> None:
    history = PriceHistory.load(HISTORY_FILE)

    assert history.prices["date"].min() == FIRST_DAY
    assert history.leagues[:2] == ["Early Access", "Dawn of the Hunt"]
    first_days = history.compare(history.leagues, [DIVINE], EXALTED).filter(day=1)
    assert set(first_days["league"]) == set(history.leagues)
