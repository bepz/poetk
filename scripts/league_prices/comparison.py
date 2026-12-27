"""Compares the prices of items in different leagues, day by day."""

from collections.abc import Mapping, Sequence

from pydantic import BaseModel, Field
from PySide6.QtCore import QPointF, QSignalBlocker, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from league_prices.chart import HINT, ChartLine, PriceChart
from league_prices.history import DIVINE, PriceHistory
from poetk import PriceUnit, game_data, theme

COLORS = (
    "#338ced",
    "#e76624",
    "#00a888",
    "#d28e05",
    "#e24d8b",
    "#0aac23",
    "#9887ef",
    "#eb6263",
)
"""The colors of lines. In this order, also color-blind people can tell
neighbors apart."""

DASHES: tuple[tuple[float, ...], ...] = (
    (),
    (4, 2),
    (1, 1.5),
    (6, 2, 1, 2),
    (9, 3),
    (4, 2, 1, 2, 1, 2),
)
"""How the lines of the items differ when the colors tell the leagues apart."""

MAX_ITEMS = len(DASHES)
"""How many items the user can compare at once."""

DEFAULT_LEAGUES = 3
"""How many of the latest leagues show until the user chooses."""

UNITS: Mapping[PriceUnit, tuple[str, str]] = {
    PriceUnit.EXALTED: ("Exalted Orbs", "ex"),
    PriceUnit.DIVINE: ("Divine Orbs", "div"),
    PriceUnit.CHAOS: ("Chaos Orbs", "chaos"),
}
"""The currencies to choose from, with their names and abbreviations."""

LIST_WIDTH = 260
MAX_LEAGUE_ROWS = 8
"""How many leagues show before their list scrolls."""

SWATCH_SIZE = QSize(26, 12)

_ID_ROLE = Qt.ItemDataRole.UserRole
_CHECKED = Qt.CheckState.Checked
_UNCHECKED = Qt.CheckState.Unchecked


class ComparisonChoice(BaseModel):
    """What the user compares."""

    leagues: list[str] | None = Field(
        default=None, description="Their names, or None for the latest ones."
    )
    items: list[str] = Field(
        default_factory=lambda: [DIVINE], description="The ids of the items."
    )
    unit: PriceUnit = PriceUnit.EXALTED
    logarithmic: bool = False


def _swatch(color: str, dashes: tuple[float, ...]) -> QIcon:
    """A piece of the line that is drawn in ``color`` with ``dashes``."""
    pixmap = QPixmap(SWATCH_SIZE * 2)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setPen(ChartLine("", color, dashes, ()).pen)
    middle = SWATCH_SIZE.height() / 2
    painter.drawLine(QPointF(0, middle), QPointF(SWATCH_SIZE.width(), middle))
    painter.end()
    return QIcon(pixmap)


class LeagueComparison(QWidget):
    """A chart of prices, with the leagues and items to choose from beside it.

    The lists are the chart's legend too: each chosen league and item has a
    piece of its line. The colors tell the leagues apart and the dashes the
    items, but with a single league, the colors tell the items apart.
    """

    choice_changed = Signal()

    def __init__(self, choice: ComparisonChoice) -> None:
        """Show ``choice``, once there is a history, see `show_history`."""
        super().__init__()
        self._history = PriceHistory()
        self._leagues = choice.leagues
        self._names = {id: item.name for id, item in game_data.traded_items().items()}
        known = [item for item in choice.items if item in self._names][:MAX_ITEMS]
        self._item_slots = {item: slot for slot, item in enumerate(known)}

        self.leagues = self._list()
        self.leagues.itemChanged.connect(self._toggle_league)
        self.item_filter = QLineEdit()
        self.item_filter.setPlaceholderText("Find items")
        self.item_filter.setClearButtonEnabled(True)
        self.item_filter.textChanged.connect(lambda: self._list_items())
        self.items_heading = QLabel()
        self.items = self._list()
        self.items.itemChanged.connect(self._toggle_item)

        self.unit = QComboBox()
        for unit, (name, _abbreviation) in UNITS.items():
            self.unit.addItem(name, unit)
        self.unit.setCurrentIndex(max(0, self.unit.findData(choice.unit)))
        self.unit.currentIndexChanged.connect(lambda: self._choose())
        self.logarithmic = QCheckBox("Logarithmic")
        self.logarithmic.setToolTip(
            "Equal distances are equal factors, so cheap and expensive items fit "
            "into one graph."
        )
        self.logarithmic.setChecked(choice.logarithmic)
        self.logarithmic.toggled.connect(lambda: self._choose())
        self.all_days = QPushButton("All days")
        self.all_days.setToolTip("Undo the zoom")
        self.chart = PriceChart()
        self.all_days.clicked.connect(lambda: self.chart.show_all_days())
        self._lay_out()

    def _lay_out(self) -> None:
        leagues_heading = QLabel("Leagues")
        for heading in (leagues_heading, self.items_heading):
            theme.style_heading(heading)
        lists = QVBoxLayout()
        lists.addWidget(leagues_heading)
        lists.addWidget(self.leagues)
        lists.addWidget(self.items_heading)
        lists.addWidget(self.item_filter)
        lists.addWidget(self.items, stretch=1)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Prices in"))
        controls.addWidget(self.unit)
        controls.addWidget(self.logarithmic)
        controls.addStretch(1)
        controls.addWidget(self.all_days)
        hint = QLabel(HINT)
        theme.style_dim(hint)
        hint.setWordWrap(True)
        graph = QVBoxLayout()
        graph.addLayout(controls)
        graph.addWidget(self.chart, stretch=1)
        graph.addWidget(hint)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(lists)
        layout.addLayout(graph, stretch=1)

    def _list(self) -> QListWidget:
        view = QListWidget()
        view.setFixedWidth(LIST_WIDTH)
        view.setIconSize(SWATCH_SIZE)
        view.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        return view

    @property
    def choice(self) -> ComparisonChoice:
        """What the user compares now."""
        return ComparisonChoice(
            leagues=self._leagues,
            items=list(self._item_slots),
            unit=self.unit.currentData(),
            logarithmic=self.logarithmic.isChecked(),
        )

    def show_history(self, history: PriceHistory) -> None:
        """Compare the prices in ``history``, also after days were added to it."""
        self._history = history
        self._list_leagues()
        self._list_items()
        self._show_lines()
        self._fit_leagues()

    def _fit_leagues(self) -> None:
        """Make the list of leagues as tall as its rows."""
        rows = min(self.leagues.count(), MAX_LEAGUE_ROWS)
        heights = [self.leagues.sizeHintForRow(row) for row in range(rows)]
        self.leagues.setFixedHeight(sum(heights) + 2 * self.leagues.frameWidth())

    @property
    def _chosen_leagues(self) -> list[str]:
        """The names of the chosen leagues that the history has, the oldest first."""
        known = list(self._history.leagues)
        if self._leagues is None:
            return known[-DEFAULT_LEAGUES:]
        return [league for league in known if league in self._leagues]

    def _list_leagues(self) -> None:
        chosen = self._chosen_leagues
        with QSignalBlocker(self.leagues):
            self.leagues.clear()
            for league in reversed(self._history.leagues):
                self._add_row(self.leagues, league, league, checked=league in chosen)

    def _list_items(self) -> None:
        """List the chosen items, then the others that match the filter, by name."""
        words = self.item_filter.text().casefold().split()
        others = [
            item
            for item in self._history.items - self._item_slots.keys()
            if item in self._names
            and all(word in self._names[item].casefold() for word in words)
        ]
        others.sort(key=lambda item: self._names[item].casefold())
        scrolled_to = self.items.verticalScrollBar().value()
        with QSignalBlocker(self.items):
            self.items.clear()
            for item in self._item_slots:
                self._add_row(self.items, self._names[item], item, checked=True)
            for item in others:
                self._add_row(self.items, self._names[item], item, checked=False)
        self.items.verticalScrollBar().setValue(scrolled_to)
        self._show_legend()

    def _add_row(self, view: QListWidget, name: str, id: str, *, checked: bool) -> None:
        row = QListWidgetItem(name)
        row.setData(_ID_ROLE, id)
        row.setToolTip(name)
        row.setCheckState(_CHECKED if checked else _UNCHECKED)
        view.addItem(row)

    def _toggle_league(self, row: QListWidgetItem) -> None:
        chosen = set(self._chosen_leagues) ^ {row.data(_ID_ROLE)}
        self._leagues = [name for name in self._history.leagues if name in chosen]
        self._choose()

    def _toggle_item(self, row: QListWidgetItem) -> None:
        item = row.data(_ID_ROLE)
        if item in self._item_slots:
            del self._item_slots[item]
        else:
            # The other items keep their look.
            used = self._item_slots.values()
            self._item_slots[item] = min(set(range(MAX_ITEMS)) - set(used))
        self._choose()

    def _choose(self) -> None:
        self._show_lines()
        self.choice_changed.emit()

    def _show_lines(self) -> None:
        leagues = self._chosen_leagues
        unit: PriceUnit = self.unit.currentData()
        lines = [
            ChartLine(
                self._line_name(league, item, leagues),
                *self._look(league, item),
                self._history.series(league, item, unit),
            )
            for item in self._item_slots
            for league in leagues
        ]
        _name, abbreviation = UNITS[unit]
        self.chart.show_lines(
            lines, unit=abbreviation, logarithmic=self.logarithmic.isChecked()
        )
        self._show_legend()

    def _line_name(self, league: str, item: str, leagues: Sequence[str]) -> str:
        """Names the line by what tells it apart from the others."""
        if len(self._item_slots) == 1:
            return league
        if len(leagues) == 1:
            return self._names[item]
        return f"{self._names[item]}, {league}"

    def _look(self, league: str, item: str) -> tuple[str, tuple[float, ...]]:
        """The color and the dashes of a line."""
        slot = self._item_slots[item]
        if len(self._chosen_leagues) == 1:
            return COLORS[slot], ()
        return self._league_color(league), DASHES[slot]

    def _league_color(self, league: str) -> str:
        """The color of ``league``, which it keeps whatever else the user chooses."""
        return COLORS[list(self._history.leagues).index(league) % len(COLORS)]

    def _show_legend(self) -> None:
        """Show how the lines look in the lists, and whether more items fit."""
        leagues = self._chosen_leagues
        one_league = len(leagues) == 1
        dim = QColor(theme.current().dim).name()
        with QSignalBlocker(self.leagues):
            for row in self.rows(self.leagues):
                league = row.data(_ID_ROLE)
                shows_color = league in leagues and not one_league
                color = self._league_color(league)
                row.setIcon(_swatch(color, ()) if shows_color else QIcon())
        full = len(self._item_slots) == MAX_ITEMS
        self.items_heading.setText(f"Items ({len(self._item_slots)} of {MAX_ITEMS})")
        with QSignalBlocker(self.items):
            for row in self.rows(self.items):
                slot = self._item_slots.get(row.data(_ID_ROLE))
                if slot is None:
                    row.setIcon(QIcon())
                    enabled = (
                        Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable
                    )
                    row.setFlags(Qt.ItemFlag.NoItemFlags if full else enabled)
                elif one_league:
                    row.setIcon(_swatch(COLORS[slot], ()))
                else:
                    row.setIcon(_swatch(dim, DASHES[slot]))

    def rows(self, view: QListWidget) -> list[QListWidgetItem]:
        """The rows of ``view``, one of the two lists, in order."""
        return [view.item(number) for number in range(view.count())]
