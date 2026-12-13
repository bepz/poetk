"""The prices on poe.ninja's currency exchange: what its API sends, and search.

poe.ninja doesn't document its API. These are the requests its own economy
pages make for Path of Exile 2:

- ``data/index-state`` lists the leagues.
- ``economy/exchange/current/overview?league=…&type=…`` has the prices of
  one category, in divine orbs. ``league`` is the league's name, not the
  slug in poe.ninja's page addresses, which gets an empty answer.

poe.ninja's CDN keeps both for 30 minutes.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from urllib.parse import urlencode

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

API_URL = "https://poe.ninja/poe2/api"


@dataclass(frozen=True)
class Category:
    """A category of the currency exchange, like Omens."""

    type: str
    """How the API calls it, like ``Ritual``."""
    title: str
    """How poe.ninja's pages call it, like *Omens*."""


CATEGORIES = (
    Category("Currency", "Currency"),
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
    return f"{API_URL}/data/index-state"


def overview_url(league: str, category: Category) -> str:
    """Where poe.ninja has the prices of ``category`` in ``league``."""
    query = urlencode({"league": league, "type": category.type})
    return f"{API_URL}/economy/exchange/current/overview?{query}"


class _Response(BaseModel):
    """Part of an answer of the API, which names its fields in camelCase."""

    model_config = ConfigDict(alias_generator=to_camel)


class League(_Response):
    """A league on poe.ninja."""

    name: str
    hardcore: bool = False
    indexed: bool = Field(
        default=False, description="Whether poe.ninja collects its prices now."
    )


class _IndexState(_Response):
    economy_leagues: list[League]


class _Item(_Response):
    id: str
    name: str
    image: str


class _Sparkline(_Response):
    total_change: float | None = Field(
        default=None, description="The change over the last 7 days, in percent."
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

    name: str
    category: str
    """The title of its category, like *Omens*."""
    icon: str
    """The address of its picture."""
    divines: float
    exalted: float | None
    """Its value in exalted orbs, unless poe.ninja sent no rate for them."""
    volume: float
    """How much of it was traded on the last day, in divine orbs."""
    change: float | None
    """How much its value changed over the last 7 days, in percent."""


def parse_leagues(data: bytes) -> list[League]:
    """The leagues poe.ninja has prices for, from its answer to `leagues_url`.

    Raises:
        ValueError: If ``data`` isn't such an answer.
    """
    return _IndexState.model_validate_json(data).economy_leagues


def choose_league(leagues: Sequence[League], wanted: str | None) -> League | None:
    """The league named ``wanted``, or the current league if it's ``None``.

    Names match regardless of case. The current league is the first softcore
    league that poe.ninja collects prices for, which is the challenge league
    while one runs.
    """
    if wanted is None:
        current = (league for league in leagues if league.indexed)
        return next((league for league in current if not league.hardcore), None)
    wanted = wanted.strip().casefold()
    return next(
        (league for league in leagues if league.name.casefold() == wanted), None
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
    exalted_rate = overview.core.rates.get("exalted")
    items = {item.id: item for item in overview.items}
    return [
        Price(
            name=item.name,
            category=category.title,
            icon=item.image,
            divines=line.primary_value,
            exalted=None if exalted_rate is None else line.primary_value * exalted_rate,
            volume=line.volume_primary_value,
            change=line.sparkline.total_change if line.sparkline else None,
        )
        for line in overview.lines
        if (item := items.get(line.id)) is not None
    ]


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


def format_price(price: Price) -> str:
    """``price`` as poe.ninja shows it: in divine orbs from one up, else exalted."""
    if price.divines >= 1 or price.exalted is None:
        return f"{format_amount(price.divines)} div"
    return f"{format_amount(price.exalted)} ex"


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
