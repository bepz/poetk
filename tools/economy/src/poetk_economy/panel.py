"""The widgets of the Economy panel."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QGridLayout, QLabel, QVBoxLayout, QWidget

from poetk import theme
from poetk_economy.ninja import Price, format_amount, format_change, format_price

ICON = Path(__file__).with_name("icons") / "economy.svg"
"""Shown on the button of the minimized panel."""

MAX_RESULTS = 12
"""More results don't fit well on the overlay: the user types more instead."""

ITEM_ICON_SIZE = 24


@dataclass(frozen=True)
class ResultRow:
    """The labels that show one price."""

    url: str
    """The address of the item's picture."""
    icon: QLabel
    name: QLabel
    price: QLabel
    change: QLabel


class Results(QWidget):
    """Prices found, one row per item: its picture, name, price and change."""

    def __init__(self) -> None:
        """Create the view, showing no prices yet."""
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        rows = QWidget()
        self._grid = QGridLayout(rows)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setColumnStretch(1, 1)
        layout.addWidget(rows)
        self.note = QLabel()
        """Says when nothing matched, or how many matches aren't shown."""
        theme.style_dim(self.note)
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.rows: list[ResultRow] = []
        """The rows shown, best match first."""
        self.hide()

    def show_prices(
        self, prices: Sequence[Price], icons: Mapping[str, QPixmap], *, query: str
    ) -> None:
        """Show the first `MAX_RESULTS` of ``prices``, which match ``query``.

        Args:
            prices: What the search found, best match first.
            icons: The pictures loaded so far, by their address. Rows whose
                picture isn't loaded yet get it from `set_icon`.
            query: What the user searched for; empty hides the view.
        """
        self._clear()
        for row, price in enumerate(prices[:MAX_RESULTS]):
            self.rows.append(self._add_row(row, price))
            if price.icon in icons:
                self.set_icon(price.icon, icons[price.icon])
        hidden = len(prices) - len(self.rows)
        if not prices:
            self.note.setText(f"Nothing on the exchange matches “{query}”.")
        elif hidden:
            self.note.setText(f"{hidden} more. Type more to find them.")
        else:
            self.note.clear()
        self.note.setVisible(bool(self.note.text()))
        self.setVisible(bool(query))

    def set_icon(self, url: str, pixmap: QPixmap) -> None:
        """Show ``pixmap`` in the rows of the items whose picture is at ``url``."""
        scaled = pixmap.scaled(
            ITEM_ICON_SIZE,
            ITEM_ICON_SIZE,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        for row in self.rows:
            if row.url == url:
                row.icon.setPixmap(scaled)

    def _add_row(self, row: int, price: Price) -> ResultRow:
        icon = QLabel()
        icon.setFixedSize(ITEM_ICON_SIZE, ITEM_ICON_SIZE)
        name = QLabel(price.name)
        name.setToolTip(
            f"{price.category}\nTraded: {format_amount(price.volume)} div a day"
        )
        value = QLabel(format_price(price))
        value.setAlignment(Qt.AlignmentFlag.AlignRight)
        change = QLabel(format_change(price.change))
        change.setAlignment(Qt.AlignmentFlag.AlignRight)
        change.setToolTip("Change over 7 days")
        theme.style_dim(change)
        for column, widget in enumerate((icon, name, value, change)):
            self._grid.addWidget(widget, row, column, Qt.AlignmentFlag.AlignVCenter)
        return ResultRow(price.icon, icon, name, value, change)

    def _clear(self) -> None:
        for row in self.rows:
            for widget in (row.icon, row.name, row.price, row.change):
                self._grid.removeWidget(widget)
                widget.hide()
                widget.deleteLater()
        self.rows.clear()
