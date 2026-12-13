import json
from dataclasses import replace
from typing import Any

import pytest
from poetk_economy.ninja import (
    CATEGORIES,
    Category,
    League,
    Price,
    choose_league,
    format_amount,
    format_change,
    format_price,
    overview_url,
    parse_leagues,
    parse_prices,
    search,
)

CURRENCY = Category("Currency", "Currency")

# Trimmed from poe.ninja's answers, as they were in December 2026.
INDEX_STATE = b"""{
  "economyLeagues": [
    {"name": "Conquerors of Wraeclast", "url": "conquerorsofwraeclast",
     "displayName": "Conquerors of Wraeclast", "hardcore": false,
     "indexed": true, "isPrivate": false},
    {"name": "HC Conquerors of Wraeclast", "url": "conquerorsofwraeclasthc",
     "displayName": "HC Conquerors of Wraeclast", "hardcore": true,
     "indexed": false, "isPrivate": false},
    {"name": "Standard", "url": "standard", "displayName": "Standard",
     "hardcore": false, "indexed": false, "isPrivate": false}
  ],
  "oldEconomyLeagues": [],
  "buildLeagues": [],
  "oldBuildLeagues": []
}"""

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


def price(name: str, *, divines: float = 1.0, volume: float = 1.0) -> Price:
    return Price(
        name=name,
        category="Currency",
        icon="",
        divines=divines,
        exalted=divines * 100,
        volume=volume,
        change=None,
    )


def overview(core: dict[str, Any], lines: list[Any], items: list[Any]) -> bytes:
    return json.dumps({"core": core, "lines": lines, "items": items}).encode()


def test_reads_the_leagues() -> None:
    leagues = parse_leagues(INDEX_STATE)

    assert leagues[0] == League(name="Conquerors of Wraeclast", indexed=True)
    assert leagues[1] == League(name="HC Conquerors of Wraeclast", hardcore=True)
    assert [league.name for league in leagues][2:] == ["Standard"]


@pytest.mark.parametrize("data", [b"", b"[]", b'{"buildLeagues": []}'])
def test_leagues_it_cant_read_are_a_value_error(data: bytes) -> None:
    with pytest.raises(ValueError):
        parse_leagues(data)


def test_the_current_league_is_the_first_softcore_league_with_prices() -> None:
    leagues = [
        League(name="Standard"),
        League(name="HC Conquerors of Wraeclast", hardcore=True, indexed=True),
        League(name="Conquerors of Wraeclast", indexed=True),
    ]

    league = choose_league(leagues, None)

    assert league is not None
    assert league.name == "Conquerors of Wraeclast"


def test_there_may_be_no_current_league() -> None:
    assert choose_league([League(name="Standard")], None) is None


@pytest.mark.parametrize("wanted", ["Standard", "standard", " STANDARD "])
def test_chooses_a_league_by_its_name(wanted: str) -> None:
    leagues = [
        League(name="Conquerors of Wraeclast", indexed=True),
        League(name="Standard"),
    ]

    assert choose_league(leagues, wanted) == League(name="Standard")


def test_an_unknown_league_is_none() -> None:
    assert choose_league([League(name="Standard")], "Settlers") is None


def test_the_overview_address_names_the_league_and_category() -> None:
    url = overview_url("Conquerors of Wraeclast", Category("Ritual", "Omens"))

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

    assert replace(prices[0], exalted=None) == Price(
        name="Orb of Alchemy",
        category="Currency",
        icon="https://assets.poe.ninja/poe2/items/stackablecurrency/currencyupgradetorare.webp",
        divines=0.01101,
        exalted=None,
        volume=233.5,
        change=159.6,
    )
    assert prices[0].exalted == pytest.approx(0.01101 * 100.1)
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


def test_prices_may_lack_a_rate_for_exalted_orbs_and_a_change() -> None:
    data = overview(
        {"primary": "divine", "rates": {}},
        [{"id": "rune", "primaryValue": 2}],
        [{"id": "rune", "name": "Rune", "image": "rune.webp"}],
    )

    (rune,) = parse_prices(data, CURRENCY)

    assert rune.exalted is None
    assert rune.change is None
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
def test_prices_show_in_divine_orbs_from_one_up_else_in_exalted_orbs(
    divines: float, shown: str
) -> None:
    assert format_price(price("Item", divines=divines)) == shown


def test_prices_without_a_rate_for_exalted_orbs_show_in_divine_orbs() -> None:
    cheap = Price("Rune", "Runes", "", 0.25, None, 0, None)

    assert format_price(cheap) == "0.25 div"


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
