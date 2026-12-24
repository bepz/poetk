"""Custom values: what the user says combinations are worth, in the options."""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any

from pydantic import BaseModel, Field, field_validator
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QCompleter,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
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
    theme,
)
from poetk_runic_remnant.combinations import combination_name

ICONS = Path(__file__).with_name("icons")

NO_CUSTOM_VALUES = (
    "No custom values yet. Click + to add one, such as for a unique item that "
    "poe.ninja doesn't price."
)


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


class CustomValue(BaseModel):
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


def in_divines(value: CustomValue, prices: Prices) -> float | None:
    """What ``value`` is in divine orbs, unless poe.ninja's rates aren't loaded."""
    if value.currency is PriceUnit.DIVINE:
        return value.amount
    currency = prices.find(CURRENCY_ITEMS[value.currency].name)
    return None if currency is None else value.amount * currency.divines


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


class CustomValueRow:
    """The cells of one custom value in a `CustomValuesTable`.

    A new one starts with a `CombinationPicker`. Once the user chose the
    combination, it shows as text.
    """

    def __init__(self, names: Mapping[str, str], value: CustomValue | None) -> None:
        """Edit ``value``, or a new one, for one of the combinations of ``names``."""
        self.combination = None if value is None else value.combination
        """The id of the combination, once it's chosen."""
        self.picker = CombinationPicker(names) if value is None else None
        """Chooses the combination, until it's chosen."""
        self.amount = QDoubleSpinBox()
        self.amount.setRange(0, 1e6)
        self.amount.setDecimals(2)
        self.currency = QComboBox()
        for currency, item in CURRENCY_ITEMS.items():
            picture = QIcon(str(currency_picture(currency)))
            self.currency.addItem(picture, item.name, currency)
        currency = PriceUnit.EXALTED if value is None else value.currency
        self.currency.setCurrentIndex(self.currency.findData(currency))
        if value is not None:
            self.amount.setValue(value.amount)
        self.value = QWidget()
        cells = QHBoxLayout(self.value)
        cells.setContentsMargins(2, 1, 2, 1)
        cells.addWidget(self.amount)
        cells.addWidget(self.currency)
        self.delete = icon_button(ICONS / "delete.svg", "Delete custom value")

    @property
    def values(self) -> dict[str, Any] | None:
        """The value as the user set it, to validate as a `CustomValue`, if any.

        Its combination is the text the user typed while it isn't chosen.
        """
        combination = self.combination
        if combination is None and self.picker is not None:
            combination = self.picker.combination
        if not combination:
            return None
        return {
            "combination": combination,
            "amount": self.amount.value(),
            "currency": self.currency.currentData(),
        }


class CustomValuesTable(QWidget):
    """Edits the custom values in a table, and adds and deletes them.

    Without any, it says what they are for instead. `add` adds one, and
    shows beside the option's heading.
    """

    def __init__(self, names: Mapping[str, str], values: Sequence[CustomValue]) -> None:
        """Show ``values``, of the combinations of ``names``."""
        super().__init__()
        self._names = names
        self.rows: list[CustomValueRow] = []
        self.add = icon_button(ICONS / "new.svg", "Add custom value")
        self.add.clicked.connect(self._add_new)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Combination", "Value", ""])
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # As high as its rows, see _fit, so a taller page doesn't stretch it.
        self.table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        header = self.table.horizontalHeader()
        header.setHighlightSections(False)
        header.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hint = QLabel(NO_CUSTOM_VALUES)
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        theme.style_dim(hint)
        self.empty = QFrame()
        self.empty.setFrameShape(QFrame.Shape.StyledPanel)
        empty = QVBoxLayout(self.empty)
        empty.setContentsMargins(24, 18, 24, 18)
        empty.addWidget(hint)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.table)
        layout.addWidget(self.empty)
        for value in values:
            self._add_row(value)
        self._fit()

    @property
    def values(self) -> list[dict[str, Any]]:
        """The values as the user set them, leaving out rows without a combination."""
        return [values for row in self.rows if (values := row.values) is not None]

    def _add_new(self) -> None:
        row = self._add_row(None)
        assert row.picker is not None  # A new row starts with a picker.
        row.picker.setFocus()

    def _add_row(self, value: CustomValue | None) -> CustomValueRow:
        row = CustomValueRow(self._names, value)
        index = len(self.rows)
        self.rows.append(row)
        self.table.insertRow(index)
        if row.picker is None:
            self.table.setItem(index, 0, self._name(row))
        else:
            picker = row.picker
            picker.currentIndexChanged.connect(lambda: self._choose(row))
            line_edit = picker.lineEdit()
            assert line_edit is not None  # The picker is editable.
            line_edit.editingFinished.connect(lambda: self._choose(row))
            self.table.setCellWidget(index, 0, picker)
        self.table.setCellWidget(index, 1, row.value)
        self.table.setCellWidget(index, 2, row.delete)
        row.delete.clicked.connect(lambda: self._delete(row))
        self._fit()
        return row

    def _choose(self, row: CustomValueRow) -> None:
        """Show the combination of ``row`` as text, once the user chose one."""
        if row.picker is None or row.picker.combination not in self._names:
            return
        row.combination = row.picker.combination
        row.picker = None
        index = self.rows.index(row)
        self.table.removeCellWidget(index, 0)
        self.table.setItem(index, 0, self._name(row))

    def _name(self, row: CustomValueRow) -> QTableWidgetItem:
        combination = row.combination or ""
        item = QTableWidgetItem(self._names.get(combination, combination))
        item.setFlags(Qt.ItemFlag.ItemIsEnabled)
        return item

    def _delete(self, row: CustomValueRow) -> None:
        self.table.removeRow(self.rows.index(row))
        self.rows.remove(row)
        self._fit()

    def _fit(self) -> None:
        """Show the table as high as its rows, or what it's for without rows."""
        self.table.setVisible(bool(self.rows))
        self.empty.setVisible(not self.rows)
        self.table.resizeRowsToContents()
        rows = sum(self.table.rowHeight(row) for row in range(len(self.rows)))
        header = self.table.horizontalHeader().sizeHint().height()
        self.table.setFixedHeight(header + rows + 2 * self.table.frameWidth())


class CustomValuesEditor(OptionEditor):
    """Edits the custom values of combinations, see `CustomValuesTable`."""

    section = True

    def create(self, current: Any, optional: bool, context: EditorContext) -> Editor:
        """A `CustomValuesTable` with the values of ``current``."""
        editor = CustomValuesTable(combination_names(), current)
        return Editor(editor, lambda: editor.values, buttons=[editor.add])


CustomValues = Annotated[list[CustomValue], CustomValuesEditor()]
"""The custom values of combinations, as an option."""


class RunicRemnantConfig(BaseModel):
    """Options of the Runic Remnant Checker."""

    custom_values: CustomValues = Field(
        default_factory=list,
        title="Custom values",
        description="What combinations are worth to you. They show instead of "
        "poe.ninja's prices, also for combinations that poe.ninja doesn't "
        "price, like unique items.",
    )

    @field_validator("custom_values")
    @classmethod
    def _once_each(cls, values: list[CustomValue]) -> list[CustomValue]:
        counts = Counter(value.combination for value in values)
        twice = [combination for combination, count in counts.items() if count > 1]
        if twice:
            name = combination_names()[twice[0]]
            raise ValueError(f"{name} has more than one custom value")
        return values
