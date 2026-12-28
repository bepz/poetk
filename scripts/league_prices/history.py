"""The prices of items on each day of past leagues, and of those that run now.

poe.ninja's API only has the prices of today. Its prices come from the history
of the game's currency exchange, which Grinding Gear Games publishes for every
hour since the exchange exists, see
https://www.pathofexile.com/developer/docs/reference#currencyexchange. poe.ninja
asks tools to use that where they can, so the prices here come from it too.

One hour a day is enough to see how prices develop, and keeps the downloads
few. The hour is just before leagues usually start, so that the first price is
from the end of a league's first day.

The past is in ``history.parquet`` next to this module, which
``scripts/update_price_history.py`` updates. `update` adds the days since then.
"""

import gzip
import re
import urllib.request
from collections import defaultdict
from collections.abc import Callable, Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from importlib.metadata import version
from pathlib import Path

import polars as pl
from pydantic import BaseModel

from poetk import bundled_leagues

HISTORY_FILE = Path(__file__).with_name("history.parquet")

EXCHANGE_URL = "https://web.poecdn.com/api/currency-exchange/poe2"
USER_AGENT = f"poetk-league-prices/{version('poetk')}"
TIMEOUT_SECONDS = 60
DOWNLOADS_AT_ONCE = 4

FIRST_DAY = date(2024, 12, 7)
"""The first day of the exchange in Path of Exile 2."""

HOUR = 18
"""The hour of each day whose trades give the day's prices, in UTC."""

DIVINE = "Metadata/Items/Currency/CurrencyModValues"
EXALTED = "Metadata/Items/Currency/CurrencyAddModToRare"
CHAOS = "Metadata/Items/Currency/CurrencyRerollRare"

EARLY_ACCESS = "Early Access"
EARLY_ACCESS_END = date(2025, 4, 4)
"""When the first challenge league started. Before, everyone played in what is
now the permanent league *Early Access*, so it counts as a league until then."""

_PRIVATE_LEAGUE = re.compile(r"\(PL\d+\)$")
_HARDCORE_PREFIX = "HC "

_THROUGH = "through"
"""The key of the file's metadata that names the last day."""

type DayPrices = dict[str, dict[str, float]]
"""The prices of a day in divine orbs, by the league and the item's id."""

SCHEMA = pl.Schema(
    {"league": pl.String, "item": pl.String, "date": pl.Date, "price": pl.Float64}
)
"""A row for each day on which an item was traded, with its price in divine orbs."""


@dataclass(frozen=True)
class PriceHistory:
    """The prices of all leagues, day by day."""

    prices: pl.DataFrame
    """The prices, see `SCHEMA`."""

    through: date
    """The last day it has, which has no prices if no league ran."""

    @classmethod
    def empty(cls, through: date = FIRST_DAY - timedelta(days=1)) -> PriceHistory:
        """A history without prices, that goes on after ``through``."""
        return cls(pl.DataFrame(schema=SCHEMA), through)

    @classmethod
    def load(cls, file: Path) -> PriceHistory:
        """The history that `save` wrote to ``file``."""
        through = pl.read_parquet_metadata(file)[_THROUGH]
        return cls(pl.read_parquet(file), date.fromisoformat(through))

    def save(self, file: Path) -> None:
        """Write the history to ``file``, replacing it once it's complete."""
        file.parent.mkdir(parents=True, exist_ok=True)
        unfinished = file.with_name(file.name + ".tmp")
        self.prices.sort("league", "item", "date").write_parquet(
            unfinished,
            compression_level=19,
            metadata={_THROUGH: self.through.isoformat()},
        )
        unfinished.replace(file)

    def with_days(self, days: Mapping[date, DayPrices]) -> PriceHistory:
        """This history and the prices of ``days``, which come after `through`."""
        rows = [
            (league, item, day, price)
            for day, leagues in days.items()
            for league, prices in leagues.items()
            for item, price in prices.items()
        ]
        new = pl.DataFrame(rows, schema=SCHEMA, orient="row")
        return PriceHistory(
            pl.concat([self.prices, new]), max(days, default=self.through)
        )

    @property
    def leagues(self) -> list[str]:
        """The names of all leagues, the oldest first."""
        starts = self.prices.group_by("league").agg(pl.col("date").min())
        return starts.sort("date")["league"].to_list()

    @property
    def items(self) -> set[str]:
        """The ids of all items that have a price in any league."""
        return set(self.prices["item"].unique())

    def compare(
        self, leagues: Sequence[str], items: Sequence[str], unit: str
    ) -> pl.DataFrame:
        """The prices of ``items`` on each day of ``leagues``.

        The columns are ``league``, ``item``, ``day``, which is 1 on a league's
        first day, and ``price`` in the currency with the id ``unit``. Days
        without a price are left out.
        """
        prices = self.prices.lazy().filter(pl.col("league").is_in(leagues))
        starts = prices.group_by("league").agg(start=pl.col("date").min())
        rates = prices.filter(pl.col("item") == unit).select(
            "league", "date", rate="price"
        )
        return (
            prices.filter(pl.col("item").is_in(items))
            .join(rates, on=["league", "date"])
            .join(starts, on="league")
            .select(
                "league",
                "item",
                day=(pl.col("date") - pl.col("start")).dt.total_days() + 1,
                price=pl.col("price") / pl.col("rate"),
            )
            .sort("league", "item", "day")
            .collect()
        )


def load_latest(*files: Path) -> PriceHistory:
    """The history that goes on for longest of those ``files`` that exist."""
    histories = [PriceHistory.load(file) for file in files if file.exists()]
    return max(histories, key=lambda history: history.through)


def download_day(day: date) -> bytes:
    """The exchange's trades for the prices of ``day``."""
    headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"}
    request = urllib.request.Request(day_url(day), headers=headers)
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        data = response.read()
        is_compressed = response.headers.get("Content-Encoding") == "gzip"
    return gzip.decompress(data) if is_compressed else data


def update(
    history: PriceHistory,
    now: datetime,
    download: Callable[[date], bytes] = download_day,
) -> tuple[PriceHistory, str | None]:
    """Add the days since ``history`` ends, up to the first that fails to load.

    Args:
        history: What to add the days to.
        now: The time now, which says which days are published.
        download: Gets the exchange's answer for a day.

    Returns:
        The longer history, and what went wrong, if anything did.
    """

    def load(day: date) -> DayPrices:
        return parse_day(download(day), day)

    days = days_after(history.through, now)
    loaded: dict[date, DayPrices] = {}
    error = None
    with ThreadPoolExecutor(DOWNLOADS_AT_ONCE) as pool:
        try:
            for day, prices in zip(days, pool.map(load, days), strict=True):
                loaded[day] = prices
        except (OSError, ValueError) as failure:
            pool.shutdown(cancel_futures=True)
            error = str(failure)
    return history.with_days(loaded), error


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
