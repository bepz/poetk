from collections.abc import Iterator
from pathlib import Path

import pytest
from poetk_runic_remnant.own_prices import (
    CombinationPicker,
    OwnPrice,
    OwnPricesEditor,
    OwnPricesList,
    RunicRemnantConfig,
    combination_names,
    in_divines,
)
from poetk_runic_remnant.tool import RunicRemnant
from pydantic import ValidationError
from pytestqt.qtbot import QtBot

from poetk import EditorContext, Prices, PriceUnit
from poetk.testing import FakeNinja, NinjaItem, ToolTester

ALCHEMY = "3SlotOrbofAlchemy1"
UNIQUE_BOOTS = "3SlotUniqueBoots1"


@pytest.fixture
def prices_list(qtbot: QtBot) -> OwnPricesList:
    current = [OwnPrice(combination=ALCHEMY, amount=2, currency=PriceUnit.DIVINE)]
    editor = OwnPricesEditor().create(current, optional=False, context=EditorContext())
    assert isinstance(editor.widget, OwnPricesList)
    qtbot.addWidget(editor.widget)
    return editor.widget


def test_lists_combinations_by_what_they_make_then_how_many() -> None:
    names = list(combination_names().values())

    assert names.index("1x Chaos Orb") < names.index("10x Chaos Orb")
    assert names.index("10x Chaos Orb") < names.index("1x Divine Orb")


def test_edits_the_prices_that_you_set(prices_list: OwnPricesList) -> None:
    (row,) = prices_list.rows

    row.amount.setValue(3.5)

    assert prices_list.values == [
        {"combination": ALCHEMY, "amount": 3.5, "currency": PriceUnit.DIVINE}
    ]


def test_adds_a_price_in_exalted_orbs(prices_list: OwnPricesList) -> None:
    prices_list.add.click()
    row = prices_list.rows[-1]

    row.picker.setEditText("Unique Boots")
    row.amount.setValue(4)

    assert prices_list.values[-1] == {
        "combination": UNIQUE_BOOTS,
        "amount": 4,
        "currency": PriceUnit.EXALTED,
    }


def test_leaves_out_prices_without_a_combination(prices_list: OwnPricesList) -> None:
    prices_list.add.click()

    assert len(prices_list.values) == 1


def test_deletes_a_price(prices_list: OwnPricesList) -> None:
    (row,) = prices_list.rows

    row.delete.click()

    assert prices_list.values == []


def test_finds_combinations_by_any_part_of_their_name(qtbot: QtBot) -> None:
    picker = CombinationPicker(combination_names())
    qtbot.addWidget(picker)
    completer = picker.completer()
    assert completer is not None

    completer.setCompletionPrefix("boots")

    assert completer.currentCompletion() == "Unique Boots"


def test_keeps_a_price_of_a_combination_it_doesnt_know(qtbot: QtBot) -> None:
    picker = CombinationPicker(combination_names())
    qtbot.addWidget(picker)

    picker.combination = "Gone"

    assert picker.combination == "Gone"


@pytest.mark.parametrize(
    ("prices", "problem"),
    [
        ([{"combination": "Unique Shoes", "amount": 1}], "no combination"),
        ([{"combination": ALCHEMY, "amount": 1, "currency": "adaptive"}], "can't be"),
        ([{"combination": ALCHEMY, "amount": 1}] * 2, "more than one price"),
    ],
)
def test_tells_what_is_wrong_with_prices(
    prices: list[dict[str, object]], problem: str
) -> None:
    with pytest.raises(ValidationError, match=problem):
        RunicRemnantConfig.model_validate({"own_prices": prices})


@pytest.fixture
def prices(qapp: object, tmp_path: Path, qtbot: QtBot) -> Iterator[Prices]:
    with FakeNinja() as ninja:
        ninja.set_prices("Currency", NinjaItem("Exalted Orb", 0.01))
        tester = ToolTester(RunicRemnant, tmp_path, ninja=ninja)
        prices = tester.start().context.prices
        prices.update()
        qtbot.waitUntil(lambda: not prices.loading)
        yield prices
        tester.stop()


@pytest.mark.parametrize(
    ("amount", "currency", "divines"),
    [
        (2, PriceUnit.DIVINE, 2),
        (50, PriceUnit.EXALTED, 0.5),
        (50, PriceUnit.CHAOS, None),
    ],
)
def test_your_prices_are_worth_divine_orbs_at_poe_ninjas_rates(
    prices: Prices, amount: float, currency: PriceUnit, divines: float | None
) -> None:
    price = OwnPrice(combination=ALCHEMY, amount=amount, currency=currency)

    assert in_divines(price, prices) == pytest.approx(divines)
