import json
from collections.abc import Mapping
from datetime import UTC, date, datetime

import pytest
from league_prices.history import (
    CHAOS,
    DIVINE,
    EXALTED,
    FIRST_DAY,
    LeagueHistory,
    PriceHistory,
    day_url,
    days_after,
    load_bundled_history,
    parse_day,
)

from poetk import PriceUnit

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


def test_days_count_from_the_first_day_of_the_league() -> None:
    history = PriceHistory()
    history.add(DAY, {"A": {DIVINE: 1, EXALTED: 0.01}})
    history.add(date(2026, 1, 11), {"A": {DIVINE: 1, EXALTED: 0.01, MIRROR: 300}})
    history.add(date(2026, 1, 12), {"A": {DIVINE: 1, EXALTED: 0.02}})
    history.add(date(2026, 1, 13), {"A": {DIVINE: 1, EXALTED: 0.02, MIRROR: 400}})

    assert history.leagues["A"].first_day == DAY
    assert history.through == date(2026, 1, 13)
    assert history.items == {DIVINE, EXALTED, MIRROR}
    assert history.series("A", MIRROR, PriceUnit.DIVINE) == [(2, 300), (4, 400)]
    assert history.series("A", MIRROR, PriceUnit.EXALTED) == [(2, 30_000), (4, 20_000)]


def test_unknown_leagues_items_and_rates_have_no_series() -> None:
    history = PriceHistory(
        leagues={"A": LeagueHistory(first_day=DAY, prices={DIVINE: [1.0]})}
    )

    assert history.series("B", DIVINE, PriceUnit.DIVINE) == []
    assert history.series("A", MIRROR, PriceUnit.DIVINE) == []
    assert history.series("A", DIVINE, PriceUnit.CHAOS) == []


def test_the_shipped_history_starts_with_the_exchange() -> None:
    history = load_bundled_history()

    leagues = list(history.leagues.values())
    assert leagues[0].first_day == FIRST_DAY
    assert leagues == sorted(leagues, key=lambda league: league.first_day)
    for name in history.leagues:
        assert history.series(name, DIVINE, PriceUnit.EXALTED)[0][0] == 1
