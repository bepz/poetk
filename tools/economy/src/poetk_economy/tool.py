"""The Economy tool: searches the prices of poe.ninja's currency exchange."""

import logging
import time
from collections.abc import Callable
from datetime import datetime
from functools import partial
from typing import Annotated

from pydantic import BaseModel, Field
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLineEdit

from poetk import Placeholder, Tool, theme
from poetk_economy.downloader import Downloader
from poetk_economy.ninja import (
    CATEGORIES,
    Category,
    League,
    Price,
    choose_league,
    leagues_url,
    overview_url,
    parse_leagues,
    parse_prices,
    search,
)
from poetk_economy.panel import ICON, Results

logger = logging.getLogger(__name__)

REFRESH_SECONDS = 60 * 60
"""poe.ninja updates the prices of PoE 2 about this often."""

RETRY_SECONDS = 60
"""How long after a failed load a search may try again."""

CACHE_FOLDER_NAME = "cache"
"""Where downloads are kept, in the tool's data folder."""

LOADS_WHEN_SEARCHING = "Prices load from poe.ninja when you search."

clock = time.monotonic
"""The clock that decides when prices load again. Tests replace it."""


class EconomyConfig(BaseModel):
    """Options of the Economy tool."""

    league: Annotated[str | None, Placeholder("Current league")] = Field(
        default=None,
        title="League",
        description="The league whose prices to show, by its name on poe.ninja, "
        "like Standard. Leave empty for the current challenge league.",
    )


class Economy(Tool[EconomyConfig]):
    """Searches the prices of poe.ninja's currency exchange.

    poe.ninja asks its users to keep their requests few. So the prices load
    only when the user searches, one category after the other, and again
    only once they are as old as poe.ninja's own.
    """

    name = "Economy"
    config_model = EconomyConfig

    def start(self) -> None:
        """Show the search. The prices load on the first search."""
        self._downloader = Downloader(self.context.data_dir / CACHE_FOLDER_NAME)
        self._prices: dict[Category, list[Price]] = {}
        self._league_id: str | None = None
        self._refreshes = 0
        self._loading = False
        self._refresh_due = 0.0
        self._requests = 0
        """How many requests the current load sent to poe.ninja."""
        self._load_started = 0.0
        self._problems: dict[Category, str] = {}
        self._icons: dict[str, QPixmap] = {}
        self._loading_icons: set[str] = set()

        panel = self.context.panel
        panel.icon = ICON
        self.search_field = QLineEdit()
        self.search_field.setPlaceholderText("Search the exchange")
        self.search_field.setClearButtonEnabled(True)
        self.search_field.textChanged.connect(lambda: self._search())
        panel.add_widget(self.search_field)
        panel.set_interactive_only(self.search_field)
        self.results = Results()
        panel.add_widget(self.results)
        self.status = panel.add_label(LOADS_WHEN_SEARCHING)
        self.status.setWordWrap(True)
        theme.style_dim(self.status)

        self.context.on_config_changed(lambda _config: self._change_league())

    def stop(self) -> None:
        """Cancel the downloads."""
        self._downloader.close()

    @property
    def prices(self) -> list[Price]:
        """The prices loaded, of every category."""
        return [price for prices in self._prices.values() for price in prices]

    def refresh(self) -> None:
        """Load the prices again from poe.ninja."""
        self._refreshes += 1
        self._loading = True
        self._requests = 1
        self._load_started = clock()
        if not self._prices:
            self.status.setText("Loading prices from poe.ninja…")
        self._downloader.get(
            leagues_url(),
            self._for_this_refresh(self._got_leagues),
            self._for_this_refresh(self._leagues_failed),
        )

    def _search(self) -> None:
        searching = bool(self.search_field.text().strip())
        if searching and not self._loading and clock() >= self._refresh_due:
            self.refresh()
        self._show_results()

    def _change_league(self) -> None:
        self._refreshes += 1  # What still loads is of the league before.
        self._loading = False
        self._refresh_due = 0.0
        self._league_id = None
        self._prices.clear()
        self.context.panel.title = self.name
        self.status.setText(LOADS_WHEN_SEARCHING)
        self._search()

    def _for_this_refresh[T](self, handler: Callable[[T], None]) -> Callable[[T], None]:
        """``handler``, which does nothing once a newer refresh started."""
        refresh = self._refreshes

        def call(argument: T) -> None:
            if refresh == self._refreshes:
                handler(argument)

        return call

    def _finish(self, *, failed: bool) -> None:
        self._loading = False
        self._refresh_due = clock() + (RETRY_SECONDS if failed else REFRESH_SECONDS)

    def _got_leagues(self, data: bytes) -> None:
        try:
            leagues = parse_leagues(data)
        except ValueError:
            self._leagues_failed("its list of leagues isn't what poetk expects")
            return
        wanted = self.context.config.league
        league = choose_league(leagues, wanted)
        if league is None:
            self._no_league(wanted, leagues)
            self._finish(failed=True)
            return
        if league.id != self._league_id:
            self._prices.clear()
            self._show_results()
        self._league_id = league.id
        self.context.panel.title = f"{self.name} ({league.name})"
        self._problems.clear()
        self._load_prices(league, list(CATEGORIES))

    def _no_league(self, wanted: str | None, leagues: list[League]) -> None:
        if wanted is None:
            problem = "poe.ninja lists no leagues now."
        else:
            names = ", ".join(league.name for league in leagues)
            problem = f"poe.ninja has no league named {wanted}. Its leagues: {names}."
        self.status.setText(problem)
        logger.warning(problem)

    def _leagues_failed(self, error: str) -> None:
        self.status.setText(f"Can't load prices from poe.ninja: {error}.")
        logger.warning("Can't load the leagues from poe.ninja: %s.", error)
        self._finish(failed=True)

    def _load_prices(self, league: League, categories: list[Category]) -> None:
        """Load the prices of the first of ``categories``, then of the others."""
        if not categories:
            self._finish(failed=bool(self._problems))
            self._show_status()
            self._log_load(league)
            return
        category, *others = categories
        self._requests += 1
        self._downloader.get(
            overview_url(league, category),
            self._for_this_refresh(partial(self._got_prices, league, category, others)),
            self._for_this_refresh(
                partial(self._prices_failed, league, category, others)
            ),
        )

    def _got_prices(
        self, league: League, category: Category, others: list[Category], data: bytes
    ) -> None:
        try:
            self._prices[category] = parse_prices(data, category)
        except ValueError:
            error = "its prices aren't what poetk expects"
            self._prices_failed(league, category, others, error)
            return
        self._show_results()
        self._load_prices(league, others)

    def _prices_failed(
        self, league: League, category: Category, others: list[Category], error: str
    ) -> None:
        self._problems[category] = error
        self._load_prices(league, others)

    def _log_load(self, league: League) -> None:
        seconds = clock() - self._load_started
        loaded = (
            f"Loaded {len(self.prices)} prices of {league.name} from poe.ninja "
            f"with {self._requests} requests in {seconds:.1f} s."
        )
        if not self._problems:
            logger.info(loaded)
            return
        titles = ", ".join(category.title for category in self._problems)
        error = next(iter(self._problems.values()))
        logger.warning("%s Can't load %s: %s.", loaded, titles, error)

    def _show_status(self) -> None:
        if len(self._problems) == len(CATEGORIES):
            error = next(iter(self._problems.values()))
            self.status.setText(f"Can't load prices from poe.ninja: {error}.")
            return
        status = f"Fetched from poe.ninja at {datetime.now():%H:%M}."
        if self._problems:
            titles = ", ".join(category.title for category in self._problems)
            error = next(iter(self._problems.values()))
            status += f" Can't load {titles}: {error}."
        self.status.setText(status)

    def _show_results(self) -> None:
        query = self.search_field.text()
        found = search(self.prices, query)
        self.results.show_prices(found, self._icons, query=query)
        for url in self.results.urls:
            self._load_icon(url)

    def _load_icon(self, url: str) -> None:
        if url in self._icons or url in self._loading_icons:
            return
        self._loading_icons.add(url)
        self._downloader.get(
            url,
            partial(self._got_icon, url),
            lambda _error: self._loading_icons.discard(url),
            prefer_cache=True,
        )

    def _got_icon(self, url: str, data: bytes) -> None:
        self._loading_icons.discard(url)
        pixmap = QPixmap()
        if pixmap.loadFromData(data):
            self._icons[url] = pixmap
            self.results.set_icon(url, pixmap)
