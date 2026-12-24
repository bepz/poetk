from collections.abc import Iterator
from pathlib import Path

import pytest
from poetk_runic_remnant.custom_values import (
    CombinationPicker,
    CustomValue,
    CustomValueRow,
    CustomValuesEditor,
    CustomValuesTable,
    RunicRemnantConfig,
    combination_names,
    in_divines,
)
from poetk_runic_remnant.tool import RunicRemnant
from pydantic import ValidationError
from PySide6.QtWidgets import QVBoxLayout, QWidget
from pytestqt.qtbot import QtBot

from poetk import EditorContext, Prices, PriceUnit
from poetk.testing import FakeNinja, NinjaItem, ToolTester

ALCHEMY = "3SlotOrbofAlchemy1"
UNIQUE_BOOTS = "3SlotUniqueBoots1"


@pytest.fixture
def table(qtbot: QtBot) -> CustomValuesTable:
    return custom_values_table(
        qtbot, [CustomValue(combination=ALCHEMY, amount=2, currency=PriceUnit.DIVINE)]
    )


def custom_values_table(qtbot: QtBot, values: list[CustomValue]) -> CustomValuesTable:
    editor = CustomValuesEditor().create(
        values, optional=False, context=EditorContext()
    )
    assert isinstance(editor.widget, CustomValuesTable)
    assert list(editor.buttons) == [editor.widget.add]
    qtbot.addWidget(editor.widget)
    return editor.widget


def names(table: CustomValuesTable) -> list[str]:
    """The names of the combinations that show as text."""
    items = [table.table.item(row, 0) for row in range(table.table.rowCount())]
    return [item.text() for item in items if item is not None]


def new_row(table: CustomValuesTable) -> tuple[CustomValueRow, CombinationPicker]:
    table.add.click()
    row = table.rows[-1]
    assert row.picker is not None
    return row, row.picker


def test_lists_combinations_by_what_they_make_then_how_many() -> None:
    combinations = list(combination_names().values())

    assert combinations.index("1x Chaos Orb") < combinations.index("10x Chaos Orb")
    assert combinations.index("10x Chaos Orb") < combinations.index("1x Divine Orb")


def test_shows_the_custom_values_in_a_table(table: CustomValuesTable) -> None:
    assert names(table) == ["1x Orb of Alchemy"]
    assert not table.table.isHidden()
    assert table.empty.isHidden()


def test_takes_no_more_height_than_its_rows_on_a_taller_page(qtbot: QtBot) -> None:
    value = CustomValue(combination=ALCHEMY, amount=2, currency=PriceUnit.DIVINE)
    table = CustomValuesTable(combination_names(), [value])
    page = QWidget()
    qtbot.addWidget(page)
    layout = QVBoxLayout(page)
    layout.addWidget(table)
    layout.addStretch()
    page.resize(600, 1000)
    page.show()

    assert table.height() == table.sizeHint().height()


def test_edits_custom_values_in_place(table: CustomValuesTable) -> None:
    (row,) = table.rows

    row.amount.setValue(3.5)

    assert table.values == [
        {"combination": ALCHEMY, "amount": 3.5, "currency": PriceUnit.DIVINE}
    ]


def test_adds_a_custom_value_in_exalted_orbs(table: CustomValuesTable) -> None:
    row, picker = new_row(table)

    picker.setEditText("Unique Boots")
    row.amount.setValue(4)

    assert table.values[-1] == {
        "combination": UNIQUE_BOOTS,
        "amount": 4,
        "currency": PriceUnit.EXALTED,
    }


def test_shows_the_combination_as_text_once_chosen_from_the_list(
    table: CustomValuesTable,
) -> None:
    row, picker = new_row(table)

    picker.setCurrentIndex(picker.findData(UNIQUE_BOOTS))

    assert row.picker is None
    assert names(table) == ["1x Orb of Alchemy", "Unique Boots"]


def test_shows_the_combination_as_text_once_its_name_is_typed(
    table: CustomValuesTable,
) -> None:
    _row, picker = new_row(table)
    picker.setEditText("unique boots")
    line_edit = picker.lineEdit()
    assert line_edit is not None

    line_edit.editingFinished.emit()

    assert names(table) == ["1x Orb of Alchemy", "Unique Boots"]


def test_keeps_searching_while_the_text_is_no_combination(
    table: CustomValuesTable,
) -> None:
    row, picker = new_row(table)
    picker.setEditText("boo")
    line_edit = picker.lineEdit()
    assert line_edit is not None

    line_edit.editingFinished.emit()

    assert row.picker is picker
    assert table.values[-1]["combination"] == "boo"


def test_leaves_out_custom_values_without_a_combination(
    table: CustomValuesTable,
) -> None:
    new_row(table)

    assert len(table.values) == 1


def test_deletes_a_custom_value(table: CustomValuesTable) -> None:
    (row,) = table.rows

    row.delete.click()

    assert table.values == []
    assert table.table.isHidden()


def test_says_what_custom_values_are_for_without_any(qtbot: QtBot) -> None:
    table = custom_values_table(qtbot, [])

    assert not table.empty.isHidden()
    assert table.table.isHidden()

    table.add.click()

    assert table.empty.isHidden()


def test_shows_the_id_of_a_combination_it_doesnt_know(qtbot: QtBot) -> None:
    gone = CustomValue.model_construct(
        combination="Gone", amount=1, currency=PriceUnit.EXALTED
    )

    table = custom_values_table(qtbot, [gone])

    assert names(table) == ["Gone"]


def test_finds_combinations_by_any_part_of_their_name(qtbot: QtBot) -> None:
    picker = CombinationPicker(combination_names())
    qtbot.addWidget(picker)
    completer = picker.completer()
    assert completer is not None

    completer.setCompletionPrefix("boots")

    assert completer.currentCompletion() == "Unique Boots"


@pytest.mark.parametrize(
    ("values", "problem"),
    [
        ([{"combination": "Unique Shoes", "amount": 1}], "no combination"),
        ([{"combination": ALCHEMY, "amount": 1, "currency": "adaptive"}], "can't be"),
        ([{"combination": ALCHEMY, "amount": 1}] * 2, "more than one custom value"),
    ],
)
def test_tells_what_is_wrong_with_custom_values(
    values: list[dict[str, object]], problem: str
) -> None:
    with pytest.raises(ValidationError, match=problem):
        RunicRemnantConfig.model_validate({"custom_values": values})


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
def test_custom_values_are_worth_divine_orbs_at_poe_ninjas_rates(
    prices: Prices, amount: float, currency: PriceUnit, divines: float | None
) -> None:
    value = CustomValue(combination=ALCHEMY, amount=amount, currency=currency)

    assert in_divines(value, prices) == pytest.approx(divines)
