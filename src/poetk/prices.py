"""The prices of items on poe.ninja, which poetk shares.

They come from these endpoints of poe.ninja's public API, see
https://poe.ninja/docs/api, for Path of Exile 2:
``economy/exchange/current/overview?league=…&type=…`` has the prices of one
category of the currency exchange, and
``economy/stash/current/item/overview?league=…&type=…`` those of one category
of items that players list in their stashes, like unique jewels. Both are in
divine orbs. ``league`` is the id of a `League`.

poe.ninja asks clients to respect its cache headers, and to keep the number
of requests low: its PoE 2 prices change about once an hour. So poetk loads
them once for all tools, see `Prices`, which tools get as
`ToolContext.prices`.
"""

import logging
import time
from collections import Counter
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import Enum
from functools import partial
from pathlib import Path
from typing import ClassVar
from urllib.parse import urlencode

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from poetk._handlers import Handlers
from poetk.downloader import Downloader
from poetk.leagues import League, PlayedLeague

logger = logging.getLogger(__name__)

API_URL = "https://poe.ninja/poe2/api"


@dataclass(frozen=True)
class Category:
    """A category of items on poe.ninja, like Omens."""

    type: str
    """How the API calls it, like ``Ritual``."""
    title: str
    """How poe.ninja's pages call it, like *Omens*."""
    stash: bool = False
    """Whether players list its items in their stashes, like unique items,
    instead of trading them on the currency exchange."""


CURRENCY = Category("Currency", "Currency")
"""The category of the currencies that poe.ninja prices items in."""

CATEGORIES = (
    CURRENCY,
    Category("Fragments", "Fragments"),
    Category("Abyss", "Abyssal Bones"),
    Category("UncutGems", "Uncut Gems"),
    Category("LineageSupportGems", "Lineage Gems"),
    Category("Essences", "Essences"),
    Category("SoulCores", "Soul Cores"),
    Category("Idols", "Idols"),
    Category("Runes", "Runes"),
    Category("Ritual", "Omens"),
    Category("Expedition", "Expedition"),
    Category("Delirium", "Liquid Emotions"),
    Category("Breach", "Catalysts"),
    Category("Verisium", "Verisium"),
    Category("Forgemarks", "Forgemarks & Bloodmarks"),
    Category("UniqueWeapons", "Unique Weapons", stash=True),
    Category("UniqueArmours", "Unique Armours", stash=True),
    Category("UniqueAccessories", "Unique Accessories", stash=True),
    Category("UniqueFlasks", "Unique Flasks", stash=True),
    Category("UniqueCharms", "Unique Charms", stash=True),
    Category("UniqueJewels", "Unique Jewels", stash=True),
    Category("UniqueSanctumRelics", "Unique Relics", stash=True),
    Category("UniqueTablets", "Unique Tablets", stash=True),
    Category("PrecursorTablets", "Precursor Tablets", stash=True),
)
"""The categories of poe.ninja: those of the exchange, then those of stashes,
both in the order of its API's docs."""


def overview_url(league: League, category: Category, api_url: str = API_URL) -> str:
    """Where poe.ninja has the prices of ``category`` in ``league``.

    ``api_url`` is where poe.ninja's API is, unless it is another one, like
    `poetk.testing.FakeNinja`.
    """
    query = urlencode({"league": league.id, "type": category.type})
    source = "stash/current/item" if category.stash else "exchange/current"
    return f"{api_url}/economy/{source}/overview?{query}"


class _Response(BaseModel):
    """Part of an answer of the API, which names its fields in camelCase."""

    model_config = ConfigDict(alias_generator=to_camel)


class _Item(_Response):
    id: str
    name: str
    image: str


class _Sparkline(_Response):
    total_change: float | None = Field(
        default=None, description="The change over the last 7 days, in percent."
    )
    data: list[float | None] = Field(
        default_factory=list,
        description="The change since the first day of the 7 with a price, "
        "in percent, for each day: None for days before it.",
    )


class _Line(_Response):
    id: str
    primary_value: float
    volume_primary_value: float = 0
    sparkline: _Sparkline | None = None


class _Core(_Response):
    primary: str
    rates: dict[str, float]


class _Overview(_Response):
    core: _Core
    lines: list[_Line]
    items: list[_Item]


class _StashLine(_Response):
    item_id: str
    name: str
    base_type: str
    variant: str | None = Field(
        default=None, description="Tells items of one name apart, like Rare."
    )
    icon: str
    primary_value: float
    listing_count: int = 0
    listed_within: str | None = Field(
        default=None,
        description="Only sent if there are more listings than `listing_count`.",
    )
    spark_line: _Sparkline | None = None


class _StashOverview(_Response):
    core: _Core
    lines: list[_StashLine]


@dataclass(frozen=True)
class Price:
    """What an item is worth on poe.ninja."""

    id: str
    """Identifies the item: its category's type and poe.ninja's id of it,
    like ``Currency/alch``."""
    name: str
    """Its name, with what tells it apart from others of that name, like
    ``Ritual Tablet (Rare)``."""
    category: str
    """The title of its category, like *Omens*."""
    icon: str
    """The address of its picture."""
    divines: float
    exalted: float | None
    """Its value in exalted orbs, unless poe.ninja sent no rate for them."""
    chaos: float | None
    """Its value in chaos orbs, unless poe.ninja sent no rate for them."""
    volume: float
    """How much of it was traded lately, in divine orbs, on the exchange."""
    change: float | None
    """How much its value changed over the last 7 days, in percent."""
    history: tuple[float | None, ...] = ()
    """How much its value changed by each of the last 7 days, in percent of
    the first day with a value; `None` for days without one."""
    listings: int | None = None
    """How many of it players list in their stashes, or `None` for an item of
    the exchange."""
    has_more_listings: bool = False
    """Whether players list more of it than `listings`, which is then only a
    minimum."""
    detail: str | None = None
    """What tells it apart from others of its name, in brackets at the end of
    `name`, like ``Rare``."""

    @property
    def item_name(self) -> str:
        """Its name alone, without its `detail`, like ``Ritual Tablet``."""
        return self.name.removesuffix(f" ({self.detail})")

    def times(self, count: float) -> Price:
        """What ``count`` of the item are worth together."""
        return replace(
            self,
            divines=self.divines * count,
            exalted=_convert(count, self.exalted),
            chaos=_convert(count, self.chaos),
        )


def parse_prices(data: bytes, category: Category) -> list[Price]:
    """The prices in ``category``, from poe.ninja's answer to `overview_url`.

    Raises:
        ValueError: If ``data`` isn't such an answer, or its prices aren't in
            divine orbs.
    """
    if category.stash:
        return _stash_prices(_StashOverview.model_validate_json(data), category)
    return _exchange_prices(_Overview.model_validate_json(data), category)


def _exchange_prices(overview: _Overview, category: Category) -> list[Price]:
    _check_currency(overview)
    rates = overview.core.rates
    items = {item.id: item for item in overview.items}
    return [
        Price(
            id=f"{category.type}/{item.id}",
            name=item.name,
            category=category.title,
            icon=item.image,
            divines=line.primary_value,
            exalted=_convert(line.primary_value, rates.get("exalted")),
            chaos=_convert(line.primary_value, rates.get("chaos")),
            volume=line.volume_primary_value,
            change=line.sparkline.total_change if line.sparkline else None,
            history=tuple(line.sparkline.data) if line.sparkline else (),
        )
        for line in overview.lines
        if (item := items.get(line.id)) is not None
    ]


def _stash_prices(overview: _StashOverview, category: Category) -> list[Price]:
    _check_currency(overview)
    rates = overview.core.rates
    counts = Counter(line.name for line in overview.lines)
    return [
        _stash_price(line, category, rates, shares_name=counts[line.name] > 1)
        for line in overview.lines
    ]


def _stash_price(
    line: _StashLine,
    category: Category,
    rates: Mapping[str, float],
    *,
    shares_name: bool,
) -> Price:
    detail = line.variant or (line.base_type if shares_name else None)
    return Price(
        id=f"{category.type}/{line.item_id}",
        name=f"{line.name} ({detail})" if detail else line.name,
        category=category.title,
        icon=line.icon,
        divines=line.primary_value,
        exalted=_convert(line.primary_value, rates.get("exalted")),
        chaos=_convert(line.primary_value, rates.get("chaos")),
        volume=0,
        change=line.spark_line.total_change if line.spark_line else None,
        history=tuple(line.spark_line.data) if line.spark_line else (),
        listings=line.listing_count,
        has_more_listings=line.listed_within is not None,
        detail=detail,
    )


def _check_currency(overview: _Overview | _StashOverview) -> None:
    if overview.lines and overview.core.primary != "divine":
        raise ValueError(f"Prices are in {overview.core.primary}, not divine orbs.")


def _convert(divines: float, rate: float | None) -> float | None:
    return None if rate is None else divines * rate


class PriceUnit(Enum):
    """What prices show in: a currency, or the one that suits each price."""

    ADAPTIVE = "adaptive"
    """Divine orbs from one divine up, else exalted orbs."""
    DIVINE = "divine"
    EXALTED = "exalted"
    CHAOS = "chaos"


_ABBREVIATIONS = {
    PriceUnit.DIVINE: "div",
    PriceUnit.EXALTED: "ex",
    PriceUnit.CHAOS: "chaos",
}


def format_prices(price: Price, units: Collection[PriceUnit]) -> list[str]:
    """``price`` in each of ``units``, like ``["1.5 div", "160 ex"]``.

    They are the amounts of `price_amounts`, with their currencies.
    """
    return [
        f"{format_amount(amount)} {_ABBREVIATIONS[currency]}"
        for amount, currency in price_amounts(price, units)
    ]


def price_amounts(
    price: Price, units: Collection[PriceUnit]
) -> list[tuple[float, PriceUnit]]:
    """``price`` in each of ``units``, like ``[(1.5, DIVINE), (160, EXALTED)]``.

    They come in the order of `PriceUnit`, each currency once, and never
    `PriceUnit.ADAPTIVE`: it becomes the currency that suits ``price``. An
    item isn't priced in itself: a divine orb shows in exalted orbs, also
    adaptively. Neither is it priced in a currency poe.ninja sent no rate
    for. If that leaves none of ``units``, ``price`` shows adaptively.
    """
    amounts = _amounts(price) or {PriceUnit.DIVINE: price.divines}
    adaptive = _adaptive(price.divines, amounts)
    wanted = [adaptive if unit is PriceUnit.ADAPTIVE else unit for unit in units]
    currencies = [currency for currency in amounts if currency in wanted] or [adaptive]
    return [(amounts[currency], currency) for currency in currencies]


def _amounts(price: Price) -> dict[PriceUnit, float]:
    """``price`` in each currency it can show in, in the order of `PriceUnit`.

    Those are the currencies poe.ninja sent a rate for, except the item itself.
    """
    amounts = {
        PriceUnit.DIVINE: price.divines,
        PriceUnit.EXALTED: price.exalted,
        PriceUnit.CHAOS: price.chaos,
    }
    return {
        currency: amount
        for currency, amount in amounts.items()
        if amount is not None and price.id != f"{CURRENCY.type}/{currency.value}"
    }


def _adaptive(divines: float, amounts: Mapping[PriceUnit, float]) -> PriceUnit:
    """The currency of ``amounts`` to show a price of ``divines`` in.

    That's divine orbs from one divine up, else exalted orbs, if ``amounts``
    has them.
    """
    if divines >= 1:
        order = (PriceUnit.DIVINE, PriceUnit.EXALTED)
    else:
        order = (PriceUnit.EXALTED, PriceUnit.DIVINE)
    return next((unit for unit in order if unit in amounts), next(iter(amounts)))


def format_amount(value: float) -> str:
    """``value`` with the decimals that matter, like ``12,663``, ``1.1``, ``0.011``."""
    if value >= 100:
        return f"{value:,.0f}"
    if value >= 1:
        return f"{value:.2f}".rstrip("0").rstrip(".")
    return f"{value:.2g}"


def format_change(change: float | None) -> str:
    """The change over 7 days, like ``+12%``, or nothing if it's unknown."""
    if change is None:
        return ""
    if round(change) == 0:
        return "0%"
    return f"{change:+.0f}%"


@dataclass
class _Load:
    """A load of the prices of every category, one after the other."""

    league: League
    started: float
    requests: int = 0
    problems: dict[Category, str] = field(default_factory=dict)
    """Why categories didn't load, by category."""


class Prices:
    """The prices of the league that the user plays in, on poe.ninja.

    poetk shares them between all tools, so that poe.ninja gets few requests:
    they load only when a tool asks for them with `update`, one category after
    the other, and again only once they are as old as poe.ninja's own. When
    the user chooses another league, they are gone until a tool asks again.
    """

    REFRESH_SECONDS: ClassVar[float] = 60 * 60
    """poe.ninja updates the prices of PoE 2 about this often."""

    RETRY_SECONDS: ClassVar[float] = 60
    """How long after a failed load the prices may load again."""

    def __init__(
        self,
        league: PlayedLeague,
        cache_dir: Path,
        *,
        api_url: str = API_URL,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Follow ``league``, and keep poe.ninja's answers in ``cache_dir``.

        Args:
            league: The league that the user plays in.
            cache_dir: Where to keep poe.ninja's answers, which it allows to
                keep for a while.
            api_url: Where poe.ninja's API is, unless it is another one, like
                `poetk.testing.FakeNinja`.
            clock: Decides when the prices load again, in seconds.
        """
        self._league = league
        self._clock = clock
        self._api_url = api_url
        self._downloader = Downloader(cache_dir)
        self._changed = Handlers[()]()
        self._by_category: dict[Category, list[Price]] = {}
        self._load: _Load | None = None
        self._due = 0.0
        self._fetched_at: datetime | None = None
        self._problems: Mapping[Category, str] = {}
        self._error: str | None = None
        self._stop_following = league.on_changed(self._change_league)

    @property
    def league(self) -> League:
        """The league that the prices are of."""
        return self._league.league

    @property
    def all(self) -> list[Price]:
        """The prices loaded, of every category."""
        return [price for prices in self._by_category.values() for price in prices]

    def find(self, name: str) -> Price | None:
        """The price of the item named ``name`` in English, if there is one."""
        return next((price for price in self.all if price.name == name), None)

    @property
    def loading(self) -> bool:
        """Whether the prices are loading now."""
        return self._load is not None

    @property
    def fetched_at(self) -> datetime | None:
        """When the prices last loaded, if they did."""
        return self._fetched_at

    @property
    def problems(self) -> Mapping[Category, str]:
        """Why categories didn't load the last time, by category."""
        return self._problems

    @property
    def error(self) -> str | None:
        """Why no prices loaded the last time, if none did."""
        return self._error

    def update(self) -> None:
        """Load the prices, unless they are loading or still up to date.

        They are up to date for an hour after they loaded, or for a minute
        after they failed to load.
        """
        if self.loading or self._clock() < self._due:
            return
        load = _Load(league=self.league, started=self._clock())
        self._load = load
        self._changed.call()
        self._load_categories(load, list(CATEGORIES))

    def on_changed(self, handler: Callable[[], None]) -> Callable[[], None]:
        """Call ``handler`` whenever what `Prices` has changes.

        That's when they start to load, when each category loaded, when
        they're done, and when they're gone because the user chose another
        league.

        Returns:
            A function that removes the handler.
        """
        return self._changed.add(handler)

    def close(self) -> None:
        """Cancel the downloads, and stop following the league."""
        self._load = None
        self._stop_following()
        self._downloader.close()

    def _change_league(self, league: League) -> None:
        self._load = None  # What still loads is of the league before.
        self._due = 0.0
        self._by_category.clear()
        self._fetched_at = None
        self._problems = {}
        self._error = None
        self._changed.call()

    def _load_categories(self, load: _Load, categories: list[Category]) -> None:
        """Load the prices of the first of ``categories``, then of the others."""
        if not categories:
            self._finish(load)
            return
        category, *others = categories
        load.requests += 1
        self._downloader.get(
            overview_url(load.league, category, self._api_url),
            partial(self._got_prices, load, category, others),
            partial(self._download_failed, load, category, others),
        )

    def _got_prices(
        self, load: _Load, category: Category, others: list[Category], data: bytes
    ) -> None:
        if load is not self._load:
            return
        try:
            self._by_category[category] = parse_prices(data, category)
        except ValueError:
            load.problems[category] = "its prices aren't what poetk expects"
        else:
            self._changed.call()
        self._load_categories(load, others)

    def _download_failed(
        self, load: _Load, category: Category, others: list[Category], error: str
    ) -> None:
        if load is not self._load:
            return
        if load.requests > 1:
            load.problems[category] = error
            self._load_categories(load, others)
            return
        # poe.ninja is probably down, so don't ask it for every other category.
        logger.warning("Can't load prices from poe.ninja: %s.", error)
        self._end(load, error=error)

    def _finish(self, load: _Load) -> None:
        self._log(load)
        if len(load.problems) == len(CATEGORIES):
            self._end(load, error=next(iter(load.problems.values())))
            return
        self._fetched_at = datetime.now()
        self._end(load, error=None)

    def _end(self, load: _Load, *, error: str | None) -> None:
        self._load = None
        self._due = self._clock() + (
            self.RETRY_SECONDS if error or load.problems else self.REFRESH_SECONDS
        )
        self._problems = load.problems
        self._error = error
        self._changed.call()

    def _log(self, load: _Load) -> None:
        seconds = self._clock() - load.started
        loaded = (
            f"Loaded {len(self.all)} prices of {load.league.name} from poe.ninja "
            f"with {load.requests} requests in {seconds:.1f} s."
        )
        if not load.problems:
            logger.info(loaded)
            return
        titles = ", ".join(category.title for category in load.problems)
        error = next(iter(load.problems.values()))
        logger.warning("%s Can't load %s: %s.", loaded, titles, error)
