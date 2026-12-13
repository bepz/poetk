import json
from dataclasses import replace
from typing import Any

import pytest
from poetk_economy.ninja import (
    CATEGORIES,
    CURRENCY,
    Category,
    League,
    Price,
    PriceUnit,
    choose_league,
    format_amount,
    format_change,
    format_prices,
    overview_url,
    parse_leagues,
    parse_prices,
    search,
)

# Trimmed from poe.ninja's answers, as they were in December 2026.
LEAGUES = b"""[
  {"id": "Conquerors of Wraeclast", "name": "Conquerors of Wraeclast"},
  {"id": "HC Conquerors of Wraeclast", "name": "HC Conquerors of Wraeclast"},
  {"id": "Standard", "name": "Standard"}
]"""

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


def league(name: str, id: str | None = None) -> League:
    return League(id=id or name, name=name)


def test_reads_the_leagues() -> None:
    leagues = parse_leagues(LEAGUES)

    assert leagues == [
        league("Conquerors of Wraeclast"),
        league("HC Conquerors of Wraeclast"),
        league("Standard"),
    ]


@pytest.mark.parametrize("data", [b"", b"{}", b'[{"name": "Standard"}]'])
def test_leagues_it_cant_read_are_a_value_error(data: bytes) -> None:
    with pytest.raises(ValueError):
        parse_leagues(data)


def test_the_current_league_is_the_first() -> None:
    leagues = [league("Conquerors of Wraeclast"), league("Standard")]

    assert choose_league(leagues, None) == league("Conquerors of Wraeclast")


def test_there_is_no_current_league_without_leagues() -> None:
    assert choose_league([], None) is None


@pytest.mark.parametrize("wanted", ["Standard", "standard", " STANDARD ", "std"])
def test_chooses_a_league_by_its_name_or_id(wanted: str) -> None:
    leagues = [league("Conquerors of Wraeclast"), league("Standard", id="Std")]

    assert choose_league(leagues, wanted) == league("Standard", id="Std")


def test_an_unknown_league_is_none() -> None:
    assert choose_league([league("Standard")], "Settlers") is None


def test_the_overview_address_names_the_leagues_id_and_the_category() -> None:
    conquerors = league("Conquerors of Wraeclast", id="Conquerors of Wraeclast")

    url = overview_url(conquerors, Category("Ritual", "Omens"))

    assert url.endswith(
        "/economy/exchange/current/overview?league=Conquerors+of+Wraeclast&type=Ritual"
    )


def test_categories_are_poe_ninjas_exchange_pages() -> None:
    titles = {category.type: category.title for category in CATEGORIES}

    assert len(titles) == 15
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


def test_finds_names_that_contain_every_word() -> None:
    prices = [
        price("Greater Essence of Haste"),
        price("Essence of the Body"),
        price("Greater Essence of the Body"),
    ]

    found = search(prices, "ess  GREATER")

    assert [found.name for found in found] == [
        "Greater Essence of Haste",
        "Greater Essence of the Body",
    ]


def test_the_exact_name_comes_first_then_names_that_start_with_it() -> None:
    prices = [
        price("Perfect Exalted Orb", volume=50),
        price("Exalted Orb", volume=1),
        price("Greater Exalted Orb", volume=10),
        price("Exalted Orb Shard", volume=5),
    ]

    found = search(prices, "exalted orb")

    assert [found.name for found in found] == [
        "Exalted Orb",
        "Exalted Orb Shard",
        "Perfect Exalted Orb",
        "Greater Exalted Orb",
    ]


@pytest.mark.parametrize("query", ["", "   "])
def test_an_empty_search_finds_nothing(query: str) -> None:
    assert search([price("Divine Orb")], query) == []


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
