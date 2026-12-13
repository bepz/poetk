"""The Economy tool: searches the prices of poe.ninja's currency exchange."""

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

REFRESH_SECONDS = 30 * 60
"""poe.ninja updates its prices about this often."""

CACHE_FOLDER_NAME = "cache"
"""Where downloads are kept, in the tool's data folder."""


class EconomyConfig(BaseModel):
    """Options of the Economy tool."""

    league: Annotated[str | None, Placeholder("Current league")] = Field(
        default=None,
        title="League",
        description="The league whose prices to show, by its name on poe.ninja, "
        "like Standard. Leave empty for the current challenge league.",
    )


class Economy(Tool[EconomyConfig]):
    """Searches the prices of poe.ninja's currency exchange."""

    name = "Economy"
    config_model = EconomyConfig

    def start(self) -> None:
        """Show the search, and load the prices."""
        self._downloader = Downloader(self.context.data_dir / CACHE_FOLDER_NAME)
        self._prices: dict[Category, list[Price]] = {}
        self._league: str | None = None
        self._refreshes = 0
        self._waiting_for: set[Category] = set()
        self._problems: dict[Category, str] = {}
        self._icons: dict[str, QPixmap] = {}
        self._loading_icons: set[str] = set()

        panel = self.context.panel
        panel.icon = ICON
        self.search_field = QLineEdit()
        self.search_field.setPlaceholderText("Search the exchange")
        self.search_field.setClearButtonEnabled(True)
        self.search_field.textChanged.connect(lambda: self._show_results())
        panel.add_widget(self.search_field)
        panel.set_interactive_only(self.search_field)
        self.results = Results()
        panel.add_widget(self.results)
        self.status = panel.add_label()
        self.status.setWordWrap(True)
        theme.style_dim(self.status)

        self.context.on_config_changed(lambda _config: self.refresh())
        self.context.add_timer(REFRESH_SECONDS, self.refresh).start()
        self.refresh()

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
        if not self._prices:
            self.status.setText("Loading prices from poe.ninja…")
        self._downloader.get(
            leagues_url(),
            self._for_this_refresh(self._got_leagues),
            self._for_this_refresh(self._leagues_failed),
        )

    def _for_this_refresh[T](self, handler: Callable[[T], None]) -> Callable[[T], None]:
        """``handler``, which does nothing once a newer refresh started."""
        refresh = self._refreshes

        def call(argument: T) -> None:
            if refresh == self._refreshes:
                handler(argument)

        return call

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
            return
        if league.name != self._league:
            self._prices.clear()
            self._show_results()
        self._league = league.name
        self._waiting_for = set(CATEGORIES)
        self._problems.clear()
        for category in CATEGORIES:
            self._downloader.get(
                overview_url(league.name, category),
                self._for_this_refresh(partial(self._got_prices, category)),
                self._for_this_refresh(partial(self._prices_failed, category)),
            )

    def _no_league(self, wanted: str | None, leagues: list[League]) -> None:
        if wanted is None:
            self.status.setText(
                "poe.ninja collects no league's prices now. "
                "Choose a league in the options."
            )
            return
        names = ", ".join(league.name for league in leagues)
        self.status.setText(
            f"poe.ninja has no league named {wanted}. Its leagues: {names}."
        )

    def _leagues_failed(self, error: str) -> None:
        self.status.setText(f"Can't load prices from poe.ninja: {error}.")

    def _got_prices(self, category: Category, data: bytes) -> None:
        try:
            self._prices[category] = parse_prices(data, category)
        except ValueError:
            self._prices_failed(category, "its prices aren't what poetk expects")
            return
        self._loaded(category)
        self._show_results()

    def _prices_failed(self, category: Category, error: str) -> None:
        self._problems[category] = error
        self._loaded(category)

    def _loaded(self, category: Category) -> None:
        self._waiting_for.discard(category)
        if not self._waiting_for:
            self._show_status()

    def _show_status(self) -> None:
        if len(self._problems) == len(CATEGORIES):
            error = next(iter(self._problems.values()))
            self.status.setText(f"Can't load prices from poe.ninja: {error}.")
            return
        status = f"{self._league} on poe.ninja, {datetime.now():%H:%M}."
        if self._problems:
            titles = ", ".join(category.title for category in self._problems)
            error = next(iter(self._problems.values()))
            status += f" Can't load {titles}: {error}."
        self.status.setText(status)

    def _show_results(self) -> None:
        query = self.search_field.text()
        found = search(self.prices, query)
        self.results.show_prices(found, self._icons, query=query)
        for row in self.results.rows:
            self._load_icon(row.url)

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
