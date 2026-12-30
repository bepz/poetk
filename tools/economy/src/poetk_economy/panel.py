"""The widgets of the Economy panel."""

from collections.abc import Callable, Collection, Mapping, Sequence
from pathlib import Path
from typing import Any, override

from PySide6.QtCore import QSize, Qt, Signal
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

from poetk import (
    Price,
    PriceUnit,
    format_amount,
    format_change,
    format_prices,
    theme,
)
from poetk_economy.graph import HISTORY_ROLE, GraphDelegate

ICONS = Path(__file__).with_name("icons")

ICON = ICONS / "economy.svg"
"""Shown on the button of the minimized panel."""

STAR_ICON = ICONS / "star.svg"
FILLED_STAR_ICON = ICONS / "star-filled.svg"

COLUMNS = ("", "Item", "Price", "7 days", "")
"""The first column has the stars, the last the graph of the last 7 days."""

STAR_COLUMN, ITEM_COLUMN, PRICE_COLUMN, CHANGE_COLUMN, GRAPH_COLUMN = range(
    len(COLUMNS)
)

_SORT_VALUES: Mapping[int, Callable[[Price], Any]] = {
    ITEM_COLUMN: lambda price: price.name.casefold(),
    PRICE_COLUMN: lambda price: price.divines,
    CHANGE_COLUMN: lambda price: price.change,
}
"""What the columns sort by. Those that are missing can't be sorted."""

_SORT_ARROWS = {
    Qt.SortOrder.AscendingOrder: "▲",
    Qt.SortOrder.DescendingOrder: "▼",
}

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

_ID_ROLE = Qt.ItemDataRole.UserRole
"""Where a row keeps the id of its item, in the star's column."""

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
QHeaderView {{ background: transparent; border: none; }}
QTreeWidget::item {{ padding: 2px 4px; }}
QTreeWidget::item:hover {{ background-color: {theme.translucent(accent, 50)}; }}
QHeaderView::section {{
    background: transparent;
    color: {colors.dim};
    border: none;
    border-bottom: 1px solid {theme.translucent(accent, 100)};
    padding: 2px 4px;
}}
QHeaderView::section:hover {{ color: {colors.text}; }}
"""


def _supply(price: Price) -> str:
    """How much of the item players trade or list."""
    if price.listings is None:
        return f"Traded: {format_amount(price.volume)} div"
    more = "+" if price.has_more_listings else ""
    return f"Listed: {price.listings:,}{more}"


class PriceList(QTreeWidget):
    """Prices in rows: each item's star, picture and name, price and change.

    A price in more than one currency has a line for each.

    A filled star marks a favorite. Clicking a star sends `star_clicked`
    with the item's id.

    Clicking the header of a column sorts by it: ascending, then descending, then
    not at all anymore. That sends `sort_changed`, for `sort` to be used again.

    It's as tall as its first `VISIBLE_ROWS` rows; more scroll. In a panel
    the user made larger, it fills the space it gets.
    """

    star_clicked = Signal(str)
    sort_changed = Signal()

    def __init__(self) -> None:
        """Create an empty list."""
        super().__init__()
        self.setColumnCount(len(COLUMNS))
        self.setHeaderLabels(COLUMNS)
        header = self.headerItem()
        for column in (PRICE_COLUMN, CHANGE_COLUMN):
            header.setTextAlignment(column, _RIGHT)
        header.setToolTip(CHANGE_COLUMN, "Change over the last 7 days")
        self.setItemDelegateForColumn(GRAPH_COLUMN, GraphDelegate(self))
        self.header().setStretchLastSection(False)
        self.header().setSectionsClickable(True)
        self.header().sectionClicked.connect(self._header_clicked)
        self.header().setSectionResizeMode(ITEM_COLUMN, QHeaderView.ResizeMode.Stretch)
        for column in (STAR_COLUMN, PRICE_COLUMN, CHANGE_COLUMN, GRAPH_COLUMN):
            self.header().setSectionResizeMode(
                column, QHeaderView.ResizeMode.ResizeToContents
            )
        self.setRootIsDecorated(False)
        self.setIndentation(0)
        self.setAlternatingRowColors(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setIconSize(QSize(ITEM_ICON_SIZE, ITEM_ICON_SIZE))
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        theme.style(self, _list_style)
        self._rows: list[QTreeWidgetItem] = []
        self._sort_column: int | None = None
        self._sort_order = Qt.SortOrder.AscendingOrder
        self._star = theme.icon(STAR_ICON)
        self._filled_star = theme.icon(FILLED_STAR_ICON)
        self.itemClicked.connect(self._clicked)

    @property
    def rows(self) -> list[QTreeWidgetItem]:
        """The rows, in order."""
        return list(self._rows)

    def show_prices(
        self,
        prices: Sequence[Price],
        favorites: Collection[str],
        units: Collection[PriceUnit],
    ) -> None:
        """Show a row for each of ``prices``, in order.

        The items whose ids are in ``favorites`` get a filled star. The prices
        show in ``units``, see `format_prices`.
        """
        self.clear()
        self._rows.clear()
        for price in prices:
            shown = "\n".join(format_prices(price, units))
            row = QTreeWidgetItem(["", price.name, shown, format_change(price.change)])
            row.setData(STAR_COLUMN, _ID_ROLE, price.id)
            self._show_star(row, favorite=price.id in favorites)
            row.setData(ITEM_COLUMN, _URL_ROLE, price.icon)
            row.setToolTip(ITEM_COLUMN, f"{price.category}\n{_supply(price)}")
            row.setTextAlignment(PRICE_COLUMN, _RIGHT)
            row.setTextAlignment(CHANGE_COLUMN, _RIGHT)
            row.setData(GRAPH_COLUMN, HISTORY_ROLE, list(price.history))
            self.addTopLevelItem(row)
            self._rows.append(row)
        self.updateGeometry()

    def sort(self, prices: Sequence[Price]) -> Sequence[Price]:
        """``prices`` in the order that the user chose, or as they are if in none.

        Those without a value in the column come last.
        """
        if self._sort_column is None:
            return prices
        value = _SORT_VALUES[self._sort_column]
        descending = self._sort_order is Qt.SortOrder.DescendingOrder
        known = [price for price in prices if value(price) is not None]
        unknown = [price for price in prices if value(price) is None]
        return [*sorted(known, key=value, reverse=descending), *unknown]

    def _header_clicked(self, column: int) -> None:
        if column not in _SORT_VALUES:
            return
        if column != self._sort_column:
            self._sort_column = column
            self._sort_order = Qt.SortOrder.AscendingOrder
        elif self._sort_order is Qt.SortOrder.AscendingOrder:
            self._sort_order = Qt.SortOrder.DescendingOrder
        else:
            self._sort_column = None
        self._show_sort_arrow()
        self.sort_changed.emit()

    def _show_sort_arrow(self) -> None:
        titles = list(COLUMNS)
        if self._sort_column is not None:
            titles[self._sort_column] += f" {_SORT_ARROWS[self._sort_order]}"
        self.setHeaderLabels(titles)

    @property
    def stars_visible(self) -> bool:
        """Whether the stars show, so the user can choose favorites."""
        return not self.isColumnHidden(STAR_COLUMN)

    @stars_visible.setter
    def stars_visible(self, visible: bool) -> None:
        self.setColumnHidden(STAR_COLUMN, not visible)

    def _show_star(self, row: QTreeWidgetItem, *, favorite: bool) -> None:
        row.setIcon(STAR_COLUMN, self._filled_star if favorite else self._star)
        tip = "Remove from favorites" if favorite else "Add to favorites"
        row.setToolTip(STAR_COLUMN, tip)

    def _clicked(self, row: QTreeWidgetItem, column: int) -> None:
        if column == STAR_COLUMN:
            self.star_clicked.emit(row.data(STAR_COLUMN, _ID_ROLE))

    @override
    def sizeHint(self) -> QSize:
        """`LIST_WIDTH` wide, and as tall as the first `VISIBLE_ROWS` rows."""
        rows = self._rows[:VISIBLE_ROWS]
        height = self.header().sizeHint().height()
        height += sum(self.rowHeight(self.indexFromItem(row)) for row in rows)
        return QSize(LIST_WIDTH, height + 2 * self.frameWidth())

    @override
    def minimumSizeHint(self) -> QSize:
        """A small box, or less for few rows."""
        height = min(self.sizeHint().height(), theme.MIN_TEXT_HEIGHT)
        return QSize(theme.MIN_TEXT_WIDTH, height)


class Results(QWidget):
    """A list of prices, and a note when it's empty or not all show."""

    def __init__(self) -> None:
        """Create the view, showing no prices yet."""
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.list = PriceList()
        layout.addWidget(self.list)
        self.note = QLabel()
        """Says why the list is empty, or how many prices don't show."""
        theme.style_dim(self.note)
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.hide()

    @property
    def rows(self) -> list[QTreeWidgetItem]:
        """The rows shown, in order."""
        return self.list.rows

    @property
    def urls(self) -> list[str]:
        """The addresses of the pictures of the items shown."""
        return [row.data(ITEM_COLUMN, _URL_ROLE) for row in self.rows]

    def show_prices(
        self,
        prices: Sequence[Price],
        icons: Mapping[str, QPixmap],
        *,
        favorites: Collection[str],
        units: Collection[PriceUnit],
        if_empty: str,
    ) -> None:
        """Show the first `MAX_RESULTS` of ``prices``, in the order the user chose.

        Args:
            prices: What to show, in the order to use if the user chose none.
            icons: The pictures loaded so far, by their address. Rows whose
                picture isn't loaded yet get it from `set_icon`.
            favorites: The ids of the user's favorite items, which get a
                filled star.
            units: What the prices show in, see `format_prices`.
            if_empty: The note to show if there are no ``prices``. Without
                prices and a note, the view hides.
        """
        self.list.show_prices(self.list.sort(prices)[:MAX_RESULTS], favorites, units)
        for row in self.rows:
            pixmap = icons.get(row.data(ITEM_COLUMN, _URL_ROLE))
            if pixmap is not None:
                row.setIcon(ITEM_COLUMN, QIcon(pixmap))
        hidden = len(prices) - len(self.rows)
        if not prices:
            self.note.setText(if_empty)
        elif hidden:
            self.note.setText(f"{hidden} more. Type more to find them.")
        else:
            self.note.clear()
        self.list.setVisible(bool(prices))
        self.note.setVisible(bool(self.note.text()))
        self.setVisible(bool(prices or if_empty))

    def set_icon(self, url: str, pixmap: QPixmap) -> None:
        """Show ``pixmap`` in the rows of the items whose picture is at ``url``."""
        icon = QIcon(pixmap)
        for row in self.rows:
            if row.data(ITEM_COLUMN, _URL_ROLE) == url:
                row.setIcon(ITEM_COLUMN, icon)
