import json
import logging
import re
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from pytestqt.qtbot import QtBot

from poetk.leagues import League, PlayedLeague, bundled_leagues
from poetk.prices import (
    CATEGORIES,
    CURRENCY,
    Category,
    Price,
    Prices,
    PriceUnit,
    format_amount,
    format_change,
    format_prices,
    overview_url,
    parse_prices,
    price_amounts,
)
from poetk.testing import FakeNinja, NinjaItem

LEAGUE = bundled_leagues().current
STANDARD = League(id="Standard", name="Standard")

# Trimmed from poe.ninja's answers, as they were in December 2026.
CURRENCY_OVERVIEW = b"""{
  "core": {
    "items": [{"id": "divine", "name": "Divine Orb",
               "image": "https://assets.poe.ninja/poe2/items/stackablecurrency/currencymodvalues.webp",
               "category": "Currency", "detailsId": "divine-orb"}],
    "rates": {"exalted": 100.1, "chaos": 21.25},
    "primary": "divine",
    "secondary": "chaos"
  },
  "lines": [
    {"id": "alch", "primaryValue": 0.01101, "volumePrimaryValue": 233.5,
     "maxVolumeCurrency": "exalted", "maxVolumeRate": 0.9069,
     "sparkline": {"totalChange": 159.6,
                   "data": [null, null, null, null, 0, 3.79, 159.6]}},
    {"id": "divine", "primaryValue": 1, "volumePrimaryValue": 12663,
     "maxVolumeCurrency": "exalted", "maxVolumeRate": 100.1,
     "sparkline": {"totalChange": 0, "data": [0]}}
  ],
  "items": [
    {"id": "alch", "name": "Orb of Alchemy",
     "image": "https://assets.poe.ninja/poe2/items/stackablecurrency/currencyupgradetorare.webp",
     "category": "Currency", "detailsId": "orb-of-alchemy"},
    {"id": "divine", "name": "Divine Orb",
     "image": "https://assets.poe.ninja/poe2/items/stackablecurrency/currencymodvalues.webp",
     "category": "Currency", "detailsId": "divine-orb"}
  ]
}"""


ACCESSORIES = Category("UniqueAccessories", "Unique Accessories", stash=True)

ACCESSORIES_OVERVIEW = b"""{
  "core": {
    "rates": {"exalted": 365.1, "chaos": 16.96},
    "primary": "divine",
    "secondary": "chaos"
  },
  "lines": [
    {"id": 527, "itemId": "Mageblood Utility Belt", "name": "Mageblood",
     "baseType": "Utility Belt",
     "icon": "https://web.poecdn.com/gen/image/Mageblood.png",
     "category": "Belt", "primaryValue": 560.2, "listingCount": 3630,
     "corrupted": false,
     "sparkLine": {"totalChange": 42.18, "data": [0, 4.06, 42.18]}},
    {"id": 1, "itemId": "Waistgate Runemastered Heavy Belt", "name": "Waistgate",
     "baseType": "Runemastered Heavy Belt", "icon": "waistgate.png",
     "category": "Belt", "primaryValue": 0.6958, "listingCount": 83},
    {"id": 2, "itemId": "Waistgate Heavy Belt", "name": "Waistgate",
     "baseType": "Heavy Belt", "icon": "waistgate.png",
     "category": "Belt", "primaryValue": 0.00245, "listingCount": 9617}
  ]
}"""

ADAPTIVE = {PriceUnit.ADAPTIVE}


def price(
    name: str, *, divines: float = 1.0, volume: float = 1.0, id: str = ""
) -> Price:
    """A price at 100 exalted orbs and 20 chaos orbs to a divine orb."""
    return Price(
        id=id or name,
        name=name,
        category="Currency",
        icon="",
        divines=divines,
        exalted=divines * 100,
        chaos=divines * 20,
        volume=volume,
        change=None,
    )


DIVINE_ORB = price("Divine Orb", id="Currency/divine")
EXALTED_ORB = price("Exalted Orb", divines=0.01, id="Currency/exalted")


def overview(core: dict[str, Any], lines: list[Any], items: list[Any]) -> bytes:
    return json.dumps({"core": core, "lines": lines, "items": items}).encode()


def test_the_overview_address_names_the_leagues_id_and_the_category() -> None:
    league = League(id="Conquerors of Wraeclast", name="Conquerors")

    url = overview_url(league, Category("Ritual", "Omens"))

    assert url.endswith(
        "/economy/exchange/current/overview?league=Conquerors+of+Wraeclast&type=Ritual"
    )


def test_the_overview_address_of_items_in_stashes_is_another() -> None:
    url = overview_url(STANDARD, ACCESSORIES)

    assert url.endswith(
        "/economy/stash/current/item/overview?league=Standard&type=UniqueAccessories"
    )


def test_categories_are_poe_ninjas_pages() -> None:
    titles = {category.type: category.title for category in CATEGORIES}

    assert len(titles) == 24
    assert sum(category.stash for category in CATEGORIES) == 9
    assert titles["Ritual"] == "Omens"
    assert titles["Breach"] == "Catalysts"


def test_reads_the_prices_of_a_category() -> None:
    prices = parse_prices(CURRENCY_OVERVIEW, CURRENCY)

    assert replace(prices[0], exalted=None, chaos=None) == Price(
        id="Currency/alch",
        name="Orb of Alchemy",
        category="Currency",
        icon="https://assets.poe.ninja/poe2/items/stackablecurrency/currencyupgradetorare.webp",
        divines=0.01101,
        exalted=None,
        chaos=None,
        volume=233.5,
        change=159.6,
        history=(None, None, None, None, 0, 3.79, 159.6),
    )
    assert prices[0].exalted == pytest.approx(0.01101 * 100.1)
    assert prices[0].chaos == pytest.approx(0.01101 * 21.25)
    assert prices[1].name == "Divine Orb"


def test_reads_the_prices_of_items_in_stashes() -> None:
    mageblood, *_others = parse_prices(ACCESSORIES_OVERVIEW, ACCESSORIES)

    assert replace(mageblood, exalted=None, chaos=None) == Price(
        id="UniqueAccessories/Mageblood Utility Belt",
        name="Mageblood",
        category="Unique Accessories",
        icon="https://web.poecdn.com/gen/image/Mageblood.png",
        divines=560.2,
        exalted=None,
        chaos=None,
        volume=0,
        change=42.18,
        history=(0, 4.06, 42.18),
        listings=3630,
    )
    assert mageblood.item_name == "Mageblood"
    assert mageblood.exalted == pytest.approx(560.2 * 365.1)
    assert mageblood.chaos == pytest.approx(560.2 * 16.96)


def test_items_in_stashes_that_share_a_name_show_their_base() -> None:
    names = [price.name for price in parse_prices(ACCESSORIES_OVERVIEW, ACCESSORIES)]

    assert names == [
        "Mageblood",
        "Waistgate (Runemastered Heavy Belt)",
        "Waistgate (Heavy Belt)",
    ]


def test_items_in_stashes_show_their_variant() -> None:
    line = {
        "itemId": "Ritual Tablet Ritual Tablet Rare",
        "name": "Ritual Tablet",
        "baseType": "Ritual Tablet",
        "variant": "Rare",
        "icon": "tablet.png",
        "primaryValue": 0.6,
    }
    core = {"primary": "divine", "rates": {}}
    data = json.dumps({"core": core, "lines": [line]}).encode()

    (tablet,) = parse_prices(
        data, Category("PrecursorTablets", "Precursor Tablets", stash=True)
    )

    assert tablet.name == "Ritual Tablet (Rare)"
    assert tablet.item_name == "Ritual Tablet"
    assert tablet.change is None
    assert tablet.history == ()


def test_an_item_can_have_more_listings_than_poe_ninja_counted() -> None:
    line = {
        "itemId": "Mageblood Utility Belt",
        "name": "Mageblood",
        "baseType": "Utility Belt",
        "icon": "mageblood.png",
        "primaryValue": 560.2,
        "listingCount": 10000,
    }
    lines = [line, line | {"listedWithin": "3hours"}]
    core = {"primary": "divine", "rates": {}}
    data = json.dumps({"core": core, "lines": lines}).encode()

    counted, uncounted = parse_prices(data, ACCESSORIES)

    assert not counted.has_more_listings
    assert uncounted.has_more_listings


def test_prices_take_the_title_of_their_category() -> None:
    (alchemy, _divine) = parse_prices(CURRENCY_OVERVIEW, Category("Currency", "Orbs"))

    assert alchemy.category == "Orbs"


def test_skips_lines_without_their_item() -> None:
    data = overview(
        {"primary": "divine", "rates": {}},
        [{"id": "lost", "primaryValue": 2}],
        [],
    )

    assert parse_prices(data, CURRENCY) == []


def test_prices_may_lack_rates_for_other_currencies_and_a_change() -> None:
    data = overview(
        {"primary": "divine", "rates": {}},
        [{"id": "rune", "primaryValue": 2}],
        [{"id": "rune", "name": "Rune", "image": "rune.webp"}],
    )

    (rune,) = parse_prices(data, CURRENCY)

    assert rune.exalted is None
    assert rune.chaos is None
    assert rune.change is None
    assert rune.history == ()
    assert rune.volume == 0


def test_a_category_without_prices_has_none() -> None:
    data = overview({"primary": "chaos", "rates": {}}, [], [])

    assert parse_prices(data, CURRENCY) == []


def test_prices_in_another_currency_are_a_value_error() -> None:
    data = overview(
        {"primary": "chaos", "rates": {}},
        [{"id": "rune", "primaryValue": 2}],
        [{"id": "rune", "name": "Rune", "image": "rune.webp"}],
    )

    with pytest.raises(ValueError, match="chaos"):
        parse_prices(data, CURRENCY)


@pytest.mark.parametrize(
    "data", [b"", b"{}", b'{"core": {}, "lines": [], "items": []}']
)
def test_prices_it_cant_read_are_a_value_error(data: bytes) -> None:
    with pytest.raises(ValueError):
        parse_prices(data, CURRENCY)


@pytest.mark.parametrize(
    ("divines", "shown"),
    [
        (12663, "12,663 div"),
        (150.4, "150 div"),
        (12.346, "12.35 div"),
        (1.5, "1.5 div"),
        (1, "1 div"),
        (0.5, "50 ex"),
        (0.01101, "1.1 ex"),
        (0.000041, "0.0041 ex"),
    ],
)
def test_prices_show_adaptively_in_divine_orbs_from_one_up_else_in_exalted_orbs(
    divines: float, shown: str
) -> None:
    assert format_prices(price("Item", divines=divines), ADAPTIVE) == [shown]


@pytest.mark.parametrize(
    ("units", "shown"),
    [
        ({PriceUnit.DIVINE}, ["1.5 div"]),
        ({PriceUnit.EXALTED}, ["150 ex"]),
        ({PriceUnit.CHAOS}, ["30 chaos"]),
        ({PriceUnit.CHAOS, PriceUnit.EXALTED}, ["150 ex", "30 chaos"]),
        (set(PriceUnit), ["1.5 div", "150 ex", "30 chaos"]),
    ],
)
def test_prices_show_in_each_chosen_currency_in_order(
    units: set[PriceUnit], shown: list[str]
) -> None:
    assert format_prices(price("Item", divines=1.5), units) == shown


def test_prices_show_in_a_currency_once() -> None:
    units = {PriceUnit.ADAPTIVE, PriceUnit.DIVINE}

    assert format_prices(price("Item", divines=1.5), units) == ["1.5 div"]


def test_prices_show_adaptively_without_a_unit() -> None:
    assert format_prices(price("Item", divines=1.5), set()) == ["1.5 div"]


@pytest.mark.parametrize(
    ("units", "shown"),
    [
        (ADAPTIVE, ["100 ex"]),
        ({PriceUnit.DIVINE}, ["100 ex"]),
        ({PriceUnit.DIVINE, PriceUnit.CHAOS}, ["20 chaos"]),
        (set(PriceUnit), ["100 ex", "20 chaos"]),
    ],
)
def test_a_divine_orb_isnt_priced_in_divine_orbs(
    units: set[PriceUnit], shown: list[str]
) -> None:
    assert format_prices(DIVINE_ORB, units) == shown


def test_an_exalted_orb_shows_adaptively_in_divine_orbs() -> None:
    assert format_prices(EXALTED_ORB, ADAPTIVE) == ["0.01 div"]


def test_prices_without_a_rate_for_a_currency_show_adaptively() -> None:
    cheap = Price("rune", "Rune", "Runes", "", 0.25, None, None, 0, None)

    assert format_prices(cheap, {PriceUnit.EXALTED}) == ["0.25 div"]


def test_a_divine_orb_without_rates_shows_in_divine_orbs() -> None:
    lonely = replace(DIVINE_ORB, exalted=None, chaos=None)

    assert format_prices(lonely, set(PriceUnit)) == ["1 div"]


def test_price_amounts_are_in_the_currencies_that_prices_show_in() -> None:
    amounts = price_amounts(price("Item", divines=0.5), {PriceUnit.ADAPTIVE})

    assert amounts == [(50, PriceUnit.EXALTED)]


@pytest.mark.parametrize(("value", "shown"), [(0, "0"), (0.123, "0.12"), (2.0, "2")])
def test_amounts_show_the_decimals_that_matter(value: float, shown: str) -> None:
    assert format_amount(value) == shown


@pytest.mark.parametrize(
    ("change", "shown"),
    [
        (None, ""),
        (0, "0%"),
        (0.4, "0%"),
        (-0.4, "0%"),
        (159.6, "+160%"),
        (-65.99, "-66%"),
    ],
)
def test_changes_show_as_whole_percents(change: float | None, shown: str) -> None:
    assert format_change(change) == shown


def test_a_price_times_a_count_is_what_they_are_worth_together() -> None:
    assert replace(EXALTED_ORB, chaos=None).times(3) == replace(
        EXALTED_ORB, divines=0.03, exalted=3.0, chaos=None
    )


@dataclass
class FakeClock:
    now: float = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def ninja() -> Iterator[FakeNinja]:
    with FakeNinja() as ninja:
        ninja.set_prices("Currency", NinjaItem("Divine Orb", 1))
        yield ninja


@pytest.fixture
def played() -> PlayedLeague:
    return PlayedLeague()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def prices(
    qapp: object,
    tmp_path: Path,
    ninja: FakeNinja,
    played: PlayedLeague,
    clock: FakeClock,
) -> Iterator[Prices]:
    prices = Prices(played, tmp_path, api_url=ninja.url, clock=clock)
    yield prices
    prices.close()


def load(prices: Prices, qtbot: QtBot) -> None:
    """Load the prices if they're due, and wait until they did."""
    prices.update()
    qtbot.waitUntil(lambda: not prices.loading)


def test_load_only_when_asked(prices: Prices, ninja: FakeNinja, qtbot: QtBot) -> None:
    qtbot.wait(100)

    assert ninja.requests == []
    assert prices.all == []
    assert prices.fetched_at is None


def test_load_every_category_one_after_the_other_as_poetk(
    prices: Prices, ninja: FakeNinja, qtbot: QtBot
) -> None:
    ninja.delay = 0.01

    load(prices, qtbot)

    types = [parse_qs(urlsplit(path).query)["type"][0] for path in ninja.requests]
    assert types == [category.type for category in CATEGORIES]
    assert ninja.most_at_once == 1
    assert all(agent.startswith("poetk/") for agent in ninja.user_agents)
    assert [price.name for price in prices.all] == ["Divine Orb"]
    assert prices.fetched_at is not None


def test_tell_poe_ninja_whom_to_contact(
    prices: Prices, ninja: FakeNinja, qtbot: QtBot
) -> None:
    load(prices, qtbot)

    assert all(re.fullmatch(r"poetk/\S+ \(\S+\)", a) for a in ninja.user_agents)


def test_find_the_price_of_an_item_by_its_name(
    prices: Prices, ninja: FakeNinja, qtbot: QtBot
) -> None:
    ninja.set_prices("Ritual", NinjaItem("Omen of Light", 0.5))

    load(prices, qtbot)

    found = prices.find("Omen of Light")
    assert found is not None
    assert found.category == "Omens"
    assert prices.find("Mirror of Kalandra") is None


def test_tell_when_they_start_to_load_each_category_and_end(
    prices: Prices, ninja: FakeNinja, qtbot: QtBot
) -> None:
    ninja.set_prices("Ritual", NinjaItem("Omen of Light", 0.5))
    changes: list[tuple[bool, int]] = []
    prices.on_changed(lambda: changes.append((prices.loading, len(prices.all))))

    load(prices, qtbot)

    assert changes[0] == (True, 0)
    assert len(changes) == 1 + len(CATEGORIES) + 1
    assert (True, 2) in changes
    assert changes[-1] == (False, 2)


def test_load_again_once_they_are_an_hour_old(
    prices: Prices, ninja: FakeNinja, qtbot: QtBot, clock: FakeClock
) -> None:
    load(prices, qtbot)

    clock.now += Prices.REFRESH_SECONDS - 1
    prices.update()
    assert not prices.loading

    clock.now += 1
    load(prices, qtbot)
    assert ninja.loads == 2


def test_load_once_while_they_load(
    prices: Prices, ninja: FakeNinja, qtbot: QtBot
) -> None:
    prices.update()
    prices.update()
    qtbot.waitUntil(lambda: not prices.loading)

    assert ninja.loads == 1


def test_try_again_a_minute_after_a_category_failed(
    prices: Prices, ninja: FakeNinja, qtbot: QtBot, clock: FakeClock
) -> None:
    ninja.failing.add("Ritual")
    load(prices, qtbot)
    assert list(prices.problems) == [Category("Ritual", "Omens")]

    clock.now += Prices.RETRY_SECONDS
    ninja.failing.clear()
    load(prices, qtbot)

    assert ninja.loads == 2
    assert prices.problems == {}


def test_ask_for_no_more_when_poe_ninja_is_down(
    prices: Prices, ninja: FakeNinja, qtbot: QtBot, logged: pytest.LogCaptureFixture
) -> None:
    ninja.failing.add(CURRENCY.type)

    load(prices, qtbot)

    assert len(ninja.requests) == 1
    assert prices.error is not None
    assert logs(logged) == [
        ("WARNING", f"Can't load prices from poe.ninja: {prices.error}.")
    ]


def test_keep_the_prices_while_poe_ninja_is_down(
    prices: Prices, ninja: FakeNinja, qtbot: QtBot, clock: FakeClock
) -> None:
    load(prices, qtbot)
    ninja.failing.add(CURRENCY.type)

    clock.now += Prices.REFRESH_SECONDS
    load(prices, qtbot)

    assert prices.error is not None
    assert [price.name for price in prices.all] == ["Divine Orb"]


def test_name_the_categories_they_cant_read(
    prices: Prices, ninja: FakeNinja, qtbot: QtBot
) -> None:
    ninja.overviews[LEAGUE.id, "Breach"] = b"{}"

    load(prices, qtbot)

    assert prices.problems == {
        Category("Breach", "Catalysts"): "its prices aren't what poetk expects"
    }
    assert prices.error is None


def test_fail_when_they_cant_read_any(
    prices: Prices, ninja: FakeNinja, qtbot: QtBot
) -> None:
    for category in CATEGORIES:
        ninja.overviews[LEAGUE.id, category.type] = b"{}"

    load(prices, qtbot)

    assert prices.error == "its prices aren't what poetk expects"
    assert prices.fetched_at is None


@pytest.fixture
def logged(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    """What the prices log, also information."""
    caplog.set_level(logging.INFO, logger="poetk.prices")
    return caplog


def logs(logged: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    return [(record.levelname, record.getMessage()) for record in logged.records]


def test_log_each_load_with_its_requests(
    prices: Prices, qtbot: QtBot, logged: pytest.LogCaptureFixture
) -> None:
    load(prices, qtbot)

    assert logs(logged) == [
        (
            "INFO",
            f"Loaded 1 prices of {LEAGUE.name} from poe.ninja "
            f"with {len(CATEGORIES)} requests in 0.0 s.",
        )
    ]


def test_warn_of_categories_they_cant_load(
    prices: Prices, ninja: FakeNinja, qtbot: QtBot, logged: pytest.LogCaptureFixture
) -> None:
    ninja.overviews[LEAGUE.id, "Breach"] = b"{}"

    load(prices, qtbot)

    ((level, message),) = logs(logged)
    assert level == "WARNING"
    assert message.endswith(
        "s. Can't load Catalysts: its prices aren't what poetk expects."
    )


def test_are_of_the_league_the_user_plays_in(
    prices: Prices, ninja: FakeNinja, played: PlayedLeague, qtbot: QtBot
) -> None:
    ninja.set_prices("Currency", NinjaItem("Divine Orb", 2), league=STANDARD)
    load(prices, qtbot)
    changes: list[int] = []
    prices.on_changed(lambda: changes.append(len(prices.all)))

    played.league = STANDARD

    assert changes == [0]
    assert prices.league == STANDARD
    assert prices.fetched_at is None
    load(prices, qtbot)
    found = prices.find("Divine Orb")
    assert found is not None
    assert found.divines == 2


def test_a_league_chosen_while_loading_wins(
    prices: Prices, ninja: FakeNinja, played: PlayedLeague, qtbot: QtBot
) -> None:
    ninja.set_prices("Currency", NinjaItem("Divine Orb", 2), league=STANDARD)
    ninja.delay = 0.01
    prices.update()

    played.league = STANDARD
    load(prices, qtbot)
    qtbot.wait(100)

    assert [price.divines for price in prices.all] == [2]


def test_a_failure_of_the_league_before_doesnt_count(
    prices: Prices, ninja: FakeNinja, played: PlayedLeague, qtbot: QtBot
) -> None:
    ninja.failing.add(CURRENCY.type)
    ninja.delay = 0.05
    prices.update()

    played.league = STANDARD
    qtbot.waitUntil(lambda: len(ninja.requests) == 1)
    qtbot.wait(200)

    assert prices.error is None


def test_close_cancels_the_downloads(
    qapp: object, tmp_path: Path, ninja: FakeNinja, played: PlayedLeague, qtbot: QtBot
) -> None:
    prices = Prices(played, tmp_path, api_url=ninja.url)
    prices.update()

    prices.close()
    played.league = STANDARD
    qtbot.wait(100)

    assert prices.all == []
    assert not prices.loading
