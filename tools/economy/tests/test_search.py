import pytest
from poetk_economy.search import search

from poetk import Price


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


@pytest.mark.parametrize(
    ("query", "names"),
    [
        ("aug|trans", ["Orb of Augmentation", "Orb of Transmutation"]),
        ("^exalted", ["Exalted Orb"]),
        ("orb !exalted", ["Orb of Augmentation", "Orb of Transmutation"]),
        ('"exalted orb"', ["Exalted Orb", "Greater Exalted Orb"]),
        ('"orb of', ["Orb of Augmentation", "Orb of Transmutation"]),
        ('!"orb of" orb', ["Exalted Orb", "Greater Exalted Orb"]),
        ("ted orb$", ["Exalted Orb", "Greater Exalted Orb"]),
    ],
)
def test_words_are_regular_expressions_as_in_the_game(
    query: str, names: list[str]
) -> None:
    prices = [
        price("Orb of Augmentation", volume=3),
        price("Orb of Transmutation", volume=2),
        price("Exalted Orb", volume=1),
        price("Greater Exalted Orb", volume=0.5),
    ]

    found = search(prices, query)

    assert [found.name for found in found] == names


def test_a_word_that_isnt_an_expression_is_plain_text() -> None:
    prices = [price("Orb (broken)"), price("Orb")]

    found = search(prices, "orb (")

    assert [found.name for found in found] == ["Orb (broken)"]


@pytest.mark.parametrize("query", ["", "   ", '""'])
def test_an_empty_search_finds_nothing(query: str) -> None:
    assert search([price("Divine Orb")], query) == []
