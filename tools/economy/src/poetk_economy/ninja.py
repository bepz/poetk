"""The prices on poe.ninja's currency exchange: what its API sends, and search.

These are the endpoints of poe.ninja's public API, see
https://poe.ninja/docs/api, for Path of Exile 2:

- ``economy/leagues`` lists the leagues, the current challenge league first.
- ``economy/exchange/current/overview?league=…&type=…`` has the prices of
  one category, in divine orbs. ``league`` is a league's id.

poe.ninja asks clients to respect its cache headers, and to keep the number
of requests low: its PoE 2 prices change about once an hour.
"""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from urllib.parse import urlencode

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
from pydantic.alias_generators import to_camel

API_URL = "https://poe.ninja/poe2/api"


@dataclass(frozen=True)
class Category:
    """A category of the currency exchange, like Omens."""

    type: str
    """How the API calls it, like ``Ritual``."""
    title: str
    """How poe.ninja's pages call it, like *Omens*."""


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
)
"""The categories of poe.ninja's exchange, in the order of its pages."""


def leagues_url() -> str:
    """Where poe.ninja lists its leagues."""
    return f"{API_URL}/economy/leagues"


def overview_url(league: League, category: Category) -> str:
    """Where poe.ninja has the prices of ``category`` in ``league``."""
    query = urlencode({"league": league.id, "type": category.type})
    return f"{API_URL}/economy/exchange/current/overview?{query}"


class _Response(BaseModel):
    """Part of an answer of the API, which names its fields in camelCase."""

    model_config = ConfigDict(alias_generator=to_camel)


class League(_Response):
    """A league on poe.ninja."""

    id: str = Field(description="Names the league in requests for its prices.")
    name: str


_Leagues = TypeAdapter(list[League])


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


@dataclass(frozen=True)
class Price:
    """What an item is worth on the exchange."""

    id: str
    """Identifies the item: its category's type and poe.ninja's id of it,
    like ``Currency/alch``."""
    name: str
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
    """How much of it was traded lately, in divine orbs."""
    change: float | None
    """How much its value changed over the last 7 days, in percent."""
    history: tuple[float | None, ...] = ()
    """How much its value changed by each of the last 7 days, in percent of
    the first day with a value; `None` for days without one."""


def parse_leagues(data: bytes) -> list[League]:
    """The leagues poe.ninja has prices for, from its answer to `leagues_url`.

    Raises:
        ValueError: If ``data`` isn't such an answer.
    """
    return _Leagues.validate_json(data)


def choose_league(leagues: Sequence[League], wanted: str | None) -> League | None:
    """The league named ``wanted``, or the current league if it's ``None``.

    Names and ids match regardless of case. The current league is the first
    that poe.ninja lists, which is the challenge league while one runs.
    """
    if wanted is None:
        return leagues[0] if leagues else None
    wanted = wanted.strip().casefold()
    return next(
        (
            league
            for league in leagues
            if wanted in (league.name.casefold(), league.id.casefold())
        ),
        None,
    )


def parse_prices(data: bytes, category: Category) -> list[Price]:
    """The prices in ``category``, from poe.ninja's answer to `overview_url`.

    Raises:
        ValueError: If ``data`` isn't such an answer, or its prices aren't in
            divine orbs.
    """
    overview = _Overview.model_validate_json(data)
    if overview.lines and overview.core.primary != "divine":
        raise ValueError(f"Prices are in {overview.core.primary}, not divine orbs.")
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


def _convert(divines: float, rate: float | None) -> float | None:
    return None if rate is None else divines * rate


def search(prices: Iterable[Price], query: str) -> list[Price]:
    """The prices of the items whose names contain every word of ``query``.

    The best matches come first: the item named ``query``, then names that
    start with it, then the others. Among equal matches, what is traded more
    comes first. An empty ``query`` matches nothing.
    """
    query = " ".join(query.casefold().split())
    words = query.split()
    if not words:
        return []
    found = [price for price in prices if _contains(price.name.casefold(), words)]

    def rank(price: Price) -> tuple[bool, bool, float]:
        name = price.name.casefold()
        return name != query, not name.startswith(query), -price.volume

    return sorted(found, key=rank)


def _contains(name: str, words: Sequence[str]) -> bool:
    return all(word in name for word in words)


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

    They come in the order of `PriceUnit`, each currency once. An item isn't
    priced in itself: a divine orb shows in exalted orbs, also adaptively.
    Neither is it priced in a currency poe.ninja sent no rate for. If that
    leaves none of ``units``, ``price`` shows adaptively.
    """
    amounts = _amounts(price) or {PriceUnit.DIVINE: price.divines}
    adaptive = _adaptive(price.divines, amounts)
    wanted = [adaptive if unit is PriceUnit.ADAPTIVE else unit for unit in units]
    currencies = [currency for currency in amounts if currency in wanted] or [adaptive]
    return [
        f"{format_amount(amounts[currency])} {_ABBREVIATIONS[currency]}"
        for currency in currencies
    ]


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
