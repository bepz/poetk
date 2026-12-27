"""The prices of items on each day of past leagues, and of those that run now.

poe.ninja's API only has the prices of today. Its prices come from the history
of the game's currency exchange, which Grinding Gear Games publishes for every
hour since the exchange exists, see
https://www.pathofexile.com/developer/docs/reference#currencyexchange. poe.ninja
asks tools to use that where they can, so the prices here come from it too.

One hour a day is enough to see how prices develop, and keeps the downloads
few. The hour is just before leagues usually start, so that the first price is
from the end of a league's first day.

The past is in ``history.json.gz`` next to this module, which
``scripts/update_price_history.py`` updates. `HistoryLoader` gets the days since
then.
"""

import gzip
import re
from collections import defaultdict
from collections.abc import Iterator, Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from pydantic import BaseModel, Field

from poetk import PriceUnit, bundled_leagues

HISTORY_FILE = Path(__file__).with_name("history.json.gz")

EXCHANGE_URL = "https://web.poecdn.com/api/currency-exchange/poe2"

FIRST_DAY = date(2024, 12, 7)
"""The first day of the exchange in Path of Exile 2."""

HOUR = 18
"""The hour of each day whose trades give the day's prices, in UTC."""

DIVINE = "Metadata/Items/Currency/CurrencyModValues"
EXALTED = "Metadata/Items/Currency/CurrencyAddModToRare"
CHAOS = "Metadata/Items/Currency/CurrencyRerollRare"

UNIT_ITEMS: Mapping[PriceUnit, str] = {
    PriceUnit.EXALTED: EXALTED,
    PriceUnit.DIVINE: DIVINE,
    PriceUnit.CHAOS: CHAOS,
}
"""The ids of the currencies that prices can show in."""

EARLY_ACCESS = "Early Access"
EARLY_ACCESS_END = date(2025, 4, 4)
"""When the first challenge league started. Before, everyone played in what is
now the permanent league *Early Access*, so it counts as a league until then."""

_PRIVATE_LEAGUE = re.compile(r"\(PL\d+\)$")
_HARDCORE_PREFIX = "HC "

type DayPrices = dict[str, dict[str, float]]
"""The prices of a day in divine orbs, by the league and the item's id."""


class LeagueHistory(BaseModel):
    """The prices of a league on each of its days."""

    first_day: date
    prices: dict[str, list[float | None]] = Field(
        default_factory=dict,
        description="The prices in divine orbs by the item's id, from the first "
        "day on: None for days without trades. Days after the last trade are "
        "left out.",
    )


class PriceHistory(BaseModel):
    """The prices of all leagues, day by day."""

    through: date = Field(
        default=FIRST_DAY - timedelta(days=1), description="The last day it has."
    )
    leagues: dict[str, LeagueHistory] = Field(
        default_factory=dict, description="By name, the oldest league first."
    )

    def add(self, day: date, prices: DayPrices) -> None:
        """Add the ``prices`` of ``day``, which comes after `through`."""
        for name, league_prices in prices.items():
            league = self.leagues.setdefault(name, LeagueHistory(first_day=day))
            index = (day - league.first_day).days
            for item, price in league_prices.items():
                known = league.prices.setdefault(item, [])
                known.extend([None] * (index - len(known)))
                known.append(price)
        self.through = day

    @property
    def items(self) -> set[str]:
        """The ids of all items that have a price in any league."""
        return {item for league in self.leagues.values() for item in league.prices}

    def series(
        self, league: str, item: str, unit: PriceUnit
    ) -> list[tuple[int, float]]:
        """The days of ``league`` with a price of ``item``, and the price in ``unit``.

        The league's first day is 1. It is empty for an unknown league or item.
        """
        history = self.leagues.get(league)
        if history is None:
            return []
        prices = history.prices.get(item, [])
        rates = history.prices.get(UNIT_ITEMS[unit], [])
        return [
            (day, price / rate)
            for day, (price, rate) in enumerate(zip(prices, rates, strict=False), 1)
            if price is not None and rate is not None
        ]


def load_bundled_history() -> PriceHistory:
    """The history that comes with the code."""
    return PriceHistory.model_validate_json(gzip.decompress(HISTORY_FILE.read_bytes()))


def day_url(day: date) -> str:
    """Where the exchange's trades are that give the prices of ``day``."""
    return f"{EXCHANGE_URL}/{int(_sample_start(day).timestamp())}"


def days_after(day: date, now: datetime) -> list[date]:
    """The days after ``day`` whose trades are published by ``now``."""
    last = now.astimezone(UTC).date()
    if now < _sample_start(last) + timedelta(hours=1, minutes=5):
        last -= timedelta(days=1)
    return [day + timedelta(days=n) for n in range(1, (last - day).days + 1)]


def _sample_start(day: date) -> datetime:
    return datetime.combine(day, time(HOUR), UTC)


class _Market(BaseModel):
    """What was traded between two items in an hour."""

    league: str
    volume_traded: dict[str, float]


class _Trades(BaseModel):
    next_change_id: int
    markets: list[_Market]


def parse_day(data: bytes, day: date) -> DayPrices:
    """The prices of ``day``, from the exchange's answer to `day_url`.

    Leaves out private, hardcore and permanent leagues.

    Raises:
        ValueError: If ``data`` isn't such an answer, or the trades of ``day``
            aren't published yet.
    """
    trades = _Trades.model_validate_json(data)
    if trades.next_change_id <= _sample_start(day).timestamp():
        raise ValueError(f"The trades of {day} aren't published yet.")
    markets: defaultdict[str, list[Mapping[str, float]]] = defaultdict(list)
    for market in trades.markets:
        if _is_compared(market.league, day):
            markets[market.league].append(market.volume_traded)
    prices = {league: _prices(volumes) for league, volumes in markets.items()}
    return {league: found for league, found in prices.items() if found}


def _is_compared(league: str, day: date) -> bool:
    if league == EARLY_ACCESS:
        return day < EARLY_ACCESS_END
    known = bundled_leagues().league(league)
    is_permanent = known is not None and known.is_permanent
    is_hardcore = league.startswith(_HARDCORE_PREFIX)
    return not (is_permanent or is_hardcore or _PRIVATE_LEAGUE.search(league))


def _prices(markets: Sequence[Mapping[str, float]]) -> dict[str, float]:
    """What items were traded for on average, in divine orbs.

    Counts the trades for divine, exalted and chaos orbs, as nearly all are.
    Without trades of exalted for divine orbs, nothing has a price.
    """
    exalted = _average_price(markets, EXALTED, {DIVINE: 1.0})
    if exalted is None:
        return {}
    currencies = {DIVINE: 1.0, EXALTED: exalted}
    chaos = _average_price(markets, CHAOS, currencies)
    if chaos is not None:
        currencies[CHAOS] = chaos
    paid: defaultdict[str, float] = defaultdict(float)
    sold: defaultdict[str, float] = defaultdict(float)
    for item, count, currency, amount in _sales(markets):
        if currency in currencies and item not in currencies:
            paid[item] += amount * currencies[currency]
            sold[item] += count
    items = {item: paid[item] / sold[item] for item in paid}
    return {item: _rounded(price) for item, price in (currencies | items).items()}


def _average_price(
    markets: Sequence[Mapping[str, float]], item: str, currencies: Mapping[str, float]
) -> float | None:
    """What ``item`` was traded for, in the unit of the values of ``currencies``."""
    paid = sold = 0.0
    for traded, count, currency, amount in _sales(markets):
        if traded == item and currency in currencies:
            paid += amount * currencies[currency]
            sold += count
    return paid / sold if sold else None


def _sales(
    markets: Sequence[Mapping[str, float]],
) -> Iterator[tuple[str, float, str, float]]:
    """Each item with how many were sold, for which other item, and how many of it.

    Every market comes twice, as each of its two items is sold for the other.
    """
    for volumes in markets:
        (first, first_count), (second, second_count) = volumes.items()
        if first_count and second_count:
            yield first, first_count, second, second_count
            yield second, second_count, first, first_count


def _rounded(price: float) -> float:
    """``price`` with 4 digits, which is more precise than the trades are."""
    return float(f"{price:.4g}")
