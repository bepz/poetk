"""The Economy tool: searches the prices of poe.ninja's currency exchange."""

import logging
import time
from collections.abc import Callable
from datetime import datetime
from functools import partial

from pydantic import BaseModel, Field
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLineEdit

from poetk import LeagueId, OverlayMode, Tool, theme
from poetk_economy.downloader import Downloader
from poetk_economy.ninja import (
    CATEGORIES,
    Category,
    League,
    Price,
    PriceUnit,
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

CHECK_SECONDS = 60
"""How often the prices of favorites are checked for being due to load again."""

LOADS_WHEN_SEARCHING = "Prices load from poe.ninja when you search."

NO_FAVORITES = "Star an item to keep its price here, also while you play."

clock = time.monotonic
"""The clock that decides when prices load again. Tests replace it."""


class EconomyConfig(BaseModel):
    """Options of the Economy tool."""

    league: LeagueId | None = Field(
        default=None,
        title="League",
        description="The league whose prices to show. The current league is "
        "the challenge league while one runs.",
    )
    prices_in: set[PriceUnit] = Field(
        default_factory=lambda: {PriceUnit.ADAPTIVE},
        title="Prices in",
        description="The currencies to show prices in, each on a line of its "
        "own. Adaptive: divine orbs from one divine up, else exalted orbs. "
        "An item isn't priced in itself, like a divine orb in divine orbs.",
    )
    favorites_while_playing: bool = Field(
        default=True,
        title="Favorites while playing",
        description="Show the prices of your favorites in passive mode. Off: "
        "the panel shows in interactive mode only.",
    )


class EconomyState(BaseModel):
    """What the Economy tool keeps between sessions."""

    favorites: list[str] = Field(
        default_factory=list,
        description="The ids of the user's favorite items, see `Price.id`, in "
        "the order the user chose them.",
    )


class Economy(Tool[EconomyConfig]):
    """Searches the prices of poe.ninja's currency exchange.

    The user stars favorite items, whose prices show while the search is
    empty, and in passive mode. Without favorites, the panel shows in
    interactive mode only.

    poe.ninja asks its users to keep their requests few. So the prices load
    only when the user searches or has favorites, one category after the
    other, and again only once they are as old as poe.ninja's own.
    """

    name = "Economy"
    config_model = EconomyConfig

    def start(self) -> None:
        """Show the search and the favorites, and load their prices if there are any."""
        self._state_file = self.context.state_file(EconomyState)
        self._favorites = self._state_file.load().favorites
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
        self.search_field.textChanged.connect(lambda: self._update())
        panel.add_widget(self.search_field)
        panel.set_interactive_only(self.search_field)
        self.results = Results()
        self.results.list.star_clicked.connect(self._toggle_favorite)
        panel.add_widget(self.results)
        self.status = panel.add_label(LOADS_WHEN_SEARCHING)
        self.status.setWordWrap(True)
        theme.style_dim(self.status)

        self._league_option = self.context.config.league
        self.context.on_config_changed(self._change_config)
        self.context.on_mode_changed(self._change_mode)
        self.context.add_timer(CHECK_SECONDS, self._load_if_due).start()
        self._show_while_playing()
        self._update()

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

    @property
    def favorites(self) -> list[str]:
        """The ids of the user's favorite items, see `Price.id`."""
        return list(self._favorites)

    def _update(self) -> None:
        self._load_if_due()
        self._show_results()

    def _load_if_due(self) -> None:
        """Load the prices if they're wanted and as old as poe.ninja's."""
        wanted = self._query() or (self._favorites and self._favorites_shown())
        if wanted and not self._loading and clock() >= self._refresh_due:
            self.refresh()

    def _query(self) -> str:
        return self.search_field.text().strip()

    def _favorites_shown(self) -> bool:
        """Whether the favorites show now, in this mode, if there are any."""
        interactive = self.context.mode is OverlayMode.INTERACTIVE
        return interactive or self.context.config.favorites_while_playing

    def _show_while_playing(self) -> None:
        """Show the panel in passive mode only if it shows favorites there."""
        shown = self._favorites and self.context.config.favorites_while_playing
        self.context.panel.interactive_only = not shown

    def _change_mode(self, mode: OverlayMode) -> None:
        """Show the favorites while the user plays, without stars to click."""
        if mode is OverlayMode.PASSIVE:
            self.search_field.clear()
        self._update()

    def _change_config(self, config: EconomyConfig) -> None:
        self._show_while_playing()
        if config.league != self._league_option:
            self._league_option = config.league
            self._change_league()
        else:
            self._update()

    def _toggle_favorite(self, price_id: str) -> None:
        if price_id in self._favorites:
            self._favorites.remove(price_id)
        else:
            self._favorites.append(price_id)
        self._state_file.save(EconomyState(favorites=self._favorites))
        self._show_while_playing()
        self._show_results()

    def _change_league(self) -> None:
        self._refreshes += 1  # What still loads is of the league before.
        self._loading = False
        self._refresh_due = 0.0
        self._league_id = None
        self._prices.clear()
        self.context.panel.title = self.name
        self.status.setText(LOADS_WHEN_SEARCHING)
        self._update()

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
        """Show what the user searches for, else the favorites."""
        query = self._query()
        if query:
            prices = search(self.prices, query)
            if_empty = f"Nothing on the exchange matches “{query}”."
        else:
            by_id = {price.id: price for price in self.prices}
            prices = [by_id[id] for id in self._favorites if id in by_id]
            if_empty = "" if self._favorites else NO_FAVORITES
        self.results.list.stars_visible = self.context.mode is OverlayMode.INTERACTIVE
        self.results.show_prices(
            prices,
            self._icons,
            favorites=self._favorites,
            units=self.context.config.prices_in,
            if_empty=if_empty,
        )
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
