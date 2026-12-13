"""The widgets of the Economy panel."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import override

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHeaderView,
    QLabel,
    QSizePolicy,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from poetk import theme
from poetk_economy.graph import HISTORY_ROLE, GraphDelegate
from poetk_economy.ninja import Price, format_amount, format_change, format_price

ICON = Path(__file__).with_name("icons") / "economy.svg"
"""Shown on the button of the minimized panel."""

COLUMNS = ("Item", "Price", "7 days", "")
"""The last column has the graph of the last 7 days."""

_GRAPH_COLUMN = 3

LIST_WIDTH = 380
"""How wide the list is, until the user resizes the panel."""

VISIBLE_ROWS = 12
"""How many results show before the list scrolls, in a panel of its own size."""

MAX_RESULTS = 50
"""More aren't worth looking through, or loading the pictures of: the user
types more instead."""

ITEM_ICON_SIZE = 24

_URL_ROLE = Qt.ItemDataRole.UserRole
"""Where a row keeps the address of its item's picture."""

_RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


def _list_style(colors: theme.Theme) -> str:
    accent = colors.accent
    return f"""
QTreeWidget {{
    background: transparent;
    alternate-background-color: {theme.translucent(accent, 22)};
    color: {colors.text};
    border: none;
    outline: 0;
}}
QTreeWidget::item {{ padding: 2px 4px; }}
QTreeWidget::item:hover {{ background-color: {theme.translucent(accent, 50)}; }}
QHeaderView::section {{
    background: transparent;
    color: {colors.dim};
    border: none;
    border-bottom: 1px solid {theme.translucent(accent, 100)};
    padding: 2px 4px;
}}
"""


class PriceList(QTreeWidget):
    """Prices in rows: each item's picture and name, its price and its change.

    It's as tall as its rows, up to `VISIBLE_ROWS`; more scroll. In a panel
    the user made larger, it fills the space it gets.
    """

    def __init__(self) -> None:
        """Create an empty list."""
        super().__init__()
        self.setColumnCount(len(COLUMNS))
        self.setHeaderLabels(COLUMNS)
        header = self.headerItem()
        for column in (1, 2):
            header.setTextAlignment(column, _RIGHT)
        header.setToolTip(2, "Change over the last 7 days")
        self.setItemDelegateForColumn(_GRAPH_COLUMN, GraphDelegate(self))
        self.header().setStretchLastSection(False)
        self.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in (1, 2, _GRAPH_COLUMN):
            self.header().setSectionResizeMode(
                column, QHeaderView.ResizeMode.ResizeToContents
            )
        self.setRootIsDecorated(False)
        self.setIndentation(0)
        self.setUniformRowHeights(True)
        self.setAlternatingRowColors(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setIconSize(QSize(ITEM_ICON_SIZE, ITEM_ICON_SIZE))
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        theme.style(self, _list_style)
        self._rows: list[QTreeWidgetItem] = []

    @property
    def rows(self) -> list[QTreeWidgetItem]:
        """The rows, in order."""
        return list(self._rows)

    def show_prices(self, prices: Sequence[Price]) -> None:
        """Show a row for each of ``prices``, in order."""
        self.clear()
        self._rows.clear()
        for price in prices:
            row = QTreeWidgetItem(
                [price.name, format_price(price), format_change(price.change)]
            )
            row.setData(0, _URL_ROLE, price.icon)
            row.setToolTip(
                0, f"{price.category}\nTraded: {format_amount(price.volume)} div"
            )
            row.setTextAlignment(1, _RIGHT)
            row.setTextAlignment(2, _RIGHT)
            row.setData(_GRAPH_COLUMN, HISTORY_ROLE, list(price.history))
            self.addTopLevelItem(row)
            self._rows.append(row)
        self.updateGeometry()

    @override
    def sizeHint(self) -> QSize:
        """`LIST_WIDTH` wide, and as tall as the rows, up to `VISIBLE_ROWS`."""
        rows = min(self.topLevelItemCount(), VISIBLE_ROWS)
        row_height = self.sizeHintForRow(0) if rows else 0
        height = self.header().sizeHint().height() + rows * row_height
        return QSize(LIST_WIDTH, height + 2 * self.frameWidth())

    @override
    def minimumSizeHint(self) -> QSize:
        """A small box, or less for few rows."""
        height = min(self.sizeHint().height(), theme.MIN_TEXT_HEIGHT)
        return QSize(theme.MIN_TEXT_WIDTH, height)


class Results(QWidget):
    """The prices found, and a note when nothing matched or not all show."""

    def __init__(self) -> None:
        """Create the view, showing no prices yet."""
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.list = PriceList()
        layout.addWidget(self.list)
        self.note = QLabel()
        """Says when nothing matched, or how many matches don't show."""
        theme.style_dim(self.note)
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.hide()

    @property
    def rows(self) -> list[QTreeWidgetItem]:
        """The rows shown, best match first."""
        return self.list.rows

    @property
    def urls(self) -> list[str]:
        """The addresses of the pictures of the items shown."""
        return [row.data(0, _URL_ROLE) for row in self.rows]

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
        self.list.show_prices(prices[:MAX_RESULTS])
        for row in self.rows:
            pixmap = icons.get(row.data(0, _URL_ROLE))
            if pixmap is not None:
                row.setIcon(0, QIcon(pixmap))
        hidden = len(prices) - len(self.rows)
        if not prices:
            self.note.setText(f"Nothing on the exchange matches “{query}”.")
        elif hidden:
            self.note.setText(f"{hidden} more. Type more to find them.")
        else:
            self.note.clear()
        self.list.setVisible(bool(prices))
        self.note.setVisible(bool(self.note.text()))
        self.setVisible(bool(query))

    def set_icon(self, url: str, pixmap: QPixmap) -> None:
        """Show ``pixmap`` in the rows of the items whose picture is at ``url``."""
        icon = QIcon(pixmap)
        for row in self.rows:
            if row.data(0, _URL_ROLE) == url:
                row.setIcon(0, icon)
