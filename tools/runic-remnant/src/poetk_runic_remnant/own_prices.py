"""Prices that the user sets for combinations, in the tool's options."""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any

from pydantic import BaseModel, Field, field_validator
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QComboBox,
    QCompleter,
    QDoubleSpinBox,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from poetk import (
    Editor,
    EditorContext,
    OptionEditor,
    Prices,
    PriceUnit,
    game_data,
    icon_button,
)
from poetk_runic_remnant.combinations import combination_name

ICONS = Path(__file__).with_name("icons")


@dataclass(frozen=True)
class CurrencyItem:
    """A currency that prices are in, as an item."""

    id: str
    """Its id in the game, for its picture."""
    name: str
    """Its name, as poe.ninja has it."""


CURRENCY_ITEMS: Mapping[PriceUnit, CurrencyItem] = {
    PriceUnit.DIVINE: CurrencyItem(
        "Metadata/Items/Currency/CurrencyModValues", "Divine Orb"
    ),
    PriceUnit.EXALTED: CurrencyItem(
        "Metadata/Items/Currency/CurrencyAddModToRare", "Exalted Orb"
    ),
    PriceUnit.CHAOS: CurrencyItem(
        "Metadata/Items/Currency/CurrencyRerollRare", "Chaos Orb"
    ),
}


def currency_picture(currency: PriceUnit) -> Path:
    """The picture of ``currency``, one of `CURRENCY_ITEMS`."""
    picture = game_data.picture(CURRENCY_ITEMS[currency].id)
    assert picture is not None, "poetk ships the pictures of currencies"
    return picture


class OwnPrice(BaseModel):
    """What the user says a combination is worth."""

    combination: str = Field(description="The id of the runeshape combination.")
    amount: float = Field(ge=0)
    currency: PriceUnit = PriceUnit.EXALTED
    """One of `CURRENCY_ITEMS`."""

    @field_validator("combination")
    @classmethod
    def _is_known(cls, combination: str) -> str:
        if combination not in game_data.runeshapes():
            raise ValueError(f"there's no combination “{combination}”")
        return combination

    @field_validator("currency")
    @classmethod
    def _is_a_currency(cls, currency: PriceUnit) -> PriceUnit:
        if currency not in CURRENCY_ITEMS:
            raise ValueError(f"prices can't be in “{currency.value}”")
        return currency


def in_divines(price: OwnPrice, prices: Prices) -> float | None:
    """What ``price`` is in divine orbs, unless poe.ninja's rates aren't loaded."""
    if price.currency is PriceUnit.DIVINE:
        return price.amount
    currency = prices.find(CURRENCY_ITEMS[price.currency].name)
    return None if currency is None else price.amount * currency.divines


def combination_names() -> dict[str, str]:
    """The names of all combinations by their id, ordered by what they make."""

    def order(runeshape: game_data.Runeshape) -> tuple[str, int]:
        made = (
            runeshape.reward.name if runeshape.reward else combination_name(runeshape)
        )
        return made.casefold(), runeshape.count

    runeshapes = sorted(game_data.runeshapes().values(), key=order)
    return {runeshape.id: combination_name(runeshape) for runeshape in runeshapes}


class CombinationPicker(QComboBox):
    """Chooses a combination by its name. Typing lists those it is part of."""

    def __init__(self, names: Mapping[str, str]) -> None:
        """List the combinations of ``names``, by their id."""
        super().__init__()
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        for combination, name in names.items():
            self.addItem(name, combination)
        completer = QCompleter(self.model(), self)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.setCompleter(completer)
        line_edit = self.lineEdit()
        assert line_edit is not None  # The picker is editable.
        line_edit.setPlaceholderText("Search combinations")
        self.setCurrentIndex(-1)

    @property
    def combination(self) -> str:
        """The id of the chosen combination, else the text typed, if any."""
        index = self.findText(self.currentText(), Qt.MatchFlag.MatchFixedString)
        return self.currentText() if index < 0 else self.itemData(index)

    @combination.setter
    def combination(self, combination: str) -> None:
        if self.findData(combination) < 0:
            self.insertItem(0, combination, combination)
        self.setCurrentIndex(self.findData(combination))


class OwnPriceRow(QWidget):
    """Edits one price: the combination, its amount, and its currency."""

    delete_requested = Signal()
    """The user clicked the bin."""

    def __init__(self, names: Mapping[str, str], price: OwnPrice | None) -> None:
        """Edit ``price``, or a new one, for one of the combinations of ``names``."""
        super().__init__()
        self.picker = CombinationPicker(names)
        self.amount = QDoubleSpinBox()
        self.amount.setRange(0, 1e6)
        self.amount.setDecimals(2)
        self.currency = QComboBox()
        for currency, item in CURRENCY_ITEMS.items():
            self.currency.addItem(
                QIcon(str(currency_picture(currency))), item.name, currency
            )
        self.delete = icon_button(ICONS / "delete.svg", "Delete price")
        self.delete.clicked.connect(self.delete_requested)
        if price is not None:
            self.picker.combination = price.combination
            self.amount.setValue(price.amount)
        currency = PriceUnit.EXALTED if price is None else price.currency
        self.currency.setCurrentIndex(self.currency.findData(currency))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.picker, stretch=1)
        layout.addWidget(self.amount)
        layout.addWidget(self.currency)
        layout.addWidget(self.delete)

    @property
    def values(self) -> dict[str, Any] | None:
        """The price as the user set it, to validate as an `OwnPrice`, if any."""
        if not self.picker.combination:
            return None
        return {
            "combination": self.picker.combination,
            "amount": self.amount.value(),
            "currency": self.currency.currentData(),
        }


class OwnPricesList(QWidget):
    """Edits the user's prices, with a row for each, and adds and deletes them."""

    def __init__(self, names: Mapping[str, str], prices: Sequence[OwnPrice]) -> None:
        """Show ``prices``, of the combinations of ``names``."""
        super().__init__()
        self._names = names
        self.rows: list[OwnPriceRow] = []
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self.add = QPushButton("Add price")
        self.add.clicked.connect(lambda: self.add_row(None).picker.setFocus())
        self._layout.addWidget(self.add, alignment=Qt.AlignmentFlag.AlignLeft)
        for price in prices:
            self.add_row(price)

    def add_row(self, price: OwnPrice | None) -> OwnPriceRow:
        """Add a row for ``price``, or for a new price, above the button."""
        row = OwnPriceRow(self._names, price)
        row.delete_requested.connect(lambda: self._delete(row))
        self.rows.append(row)
        self._layout.insertWidget(len(self.rows) - 1, row)
        return row

    @property
    def values(self) -> list[dict[str, Any]]:
        """The prices as the user set them, leaving out rows without a combination."""
        return [values for row in self.rows if (values := row.values) is not None]

    def _delete(self, row: OwnPriceRow) -> None:
        self.rows.remove(row)
        row.deleteLater()


class OwnPricesEditor(OptionEditor):
    """Edits the user's prices of combinations, see `OwnPricesList`."""

    def create(self, current: Any, optional: bool, context: EditorContext) -> Editor:
        """An `OwnPricesList` with the prices of ``current``."""
        editor = OwnPricesList(combination_names(), current)
        return Editor(editor, lambda: editor.values)


OwnPrices = Annotated[list[OwnPrice], OwnPricesEditor()]
"""The user's prices of combinations, as an option."""


class RunicRemnantConfig(BaseModel):
    """Options of the Runic Remnant Calculator."""

    own_prices: OwnPrices = Field(
        default_factory=list,
        title="Your prices",
        description="What combinations are worth to you. They show instead of "
        "poe.ninja's prices, also for combinations that poe.ninja doesn't "
        "price, like unique items.",
    )

    @field_validator("own_prices")
    @classmethod
    def _once_each(cls, prices: list[OwnPrice]) -> list[OwnPrice]:
        counts = Counter(price.combination for price in prices)
        twice = [combination for combination, count in counts.items() if count > 1]
        if twice:
            raise ValueError(f"{combination_names()[twice[0]]} has more than one price")
        return prices
