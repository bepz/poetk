"""The Economy tool: searches the prices of items on poe.ninja."""

from functools import partial

from pydantic import BaseModel, Field
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLineEdit

from poetk import League, OverlayMode, Price, PriceUnit, Tool, theme
from poetk_economy.downloader import Downloader
from poetk_economy.panel import ICON, Results
from poetk_economy.pictures import shipped_picture
from poetk_economy.search import search

CACHE_FOLDER_NAME = "cache"
"""Where the pictures of items are kept, in the tool's data folder."""

CHECK_SECONDS = 60
"""How often the prices of favorites are checked for being due to load again."""

LOADS_WHEN_SEARCHING = "Prices load from poe.ninja when you search."

NO_FAVORITES = "Star an item to keep its price here, also while you play."

SEARCH_HINT = (
    "Each word is a regular expression, as in the game: aug|trans finds both orbs, "
    "^exalted only names that start with it. !word leaves out the names with the "
    'word, and quotes keep a phrase together, like "exalted orb".'
)


class EconomyConfig(BaseModel):
    """Options of the Economy tool."""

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
    """Searches the prices of items on poe.ninja.

    The user stars favorite items, whose prices show while the search is
    empty, and in passive mode. Without favorites, the panel shows in
    interactive mode only.

    poe.ninja asks its users to keep their requests few. So the prices load
    only when the user searches or has favorites, see `Prices.update`.
    """

    name = "Economy"
    icon = ICON
    config_model = EconomyConfig

    def start(self) -> None:
        """Show the search and the favorites, and load their prices if there are any."""
        self._state_file = self.context.state_file(EconomyState)
        self._favorites = self._state_file.load().favorites
        self._downloader = Downloader(self.context.data_dir / CACHE_FOLDER_NAME)
        self._icons: dict[str, QPixmap] = {}
        self._loading_icons: set[str] = set()

        panel = self.context.panel
        panel.icon = ICON
        self.search_field = QLineEdit()
        self.search_field.setPlaceholderText("Search items")
        self.search_field.setClearButtonEnabled(True)
        self.search_field.setToolTip(SEARCH_HINT)
        self.search_field.textChanged.connect(lambda: self._update())
        panel.add_widget(self.search_field)
        panel.set_interactive_only(self.search_field)
        self.results = Results()
        self.results.list.star_clicked.connect(self._toggle_favorite)
        self.results.list.sort_changed.connect(self._show_results)
        panel.add_widget(self.results)
        self.status = panel.add_label()
        self.status.setWordWrap(True)
        theme.style_dim(self.status)

        self.context.on_config_changed(self._change_config)
        self.context.on_league_changed(self._show_league)
        self.context.on_mode_changed(self._change_mode)
        self.context.on_prices_changed(self._show_prices)
        self.context.add_timer(CHECK_SECONDS, self._load_if_due).start()
        self._show_while_playing()
        self._show_league(self.context.league)

    def stop(self) -> None:
        """Cancel the downloads of pictures."""
        self._downloader.close()

    @property
    def favorites(self) -> list[str]:
        """The ids of the user's favorite items, see `Price.id`."""
        return list(self._favorites)

    def _update(self) -> None:
        self._load_if_due()
        self._show_prices()

    def _load_if_due(self) -> None:
        """Load the prices if they're wanted and as old as poe.ninja's."""
        if self._query() or (self._favorites and self._favorites_shown()):
            self.context.prices.update()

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
        self._update()

    def _toggle_favorite(self, price_id: str) -> None:
        if price_id in self._favorites:
            self._favorites.remove(price_id)
        else:
            self._favorites.append(price_id)
        self._state_file.save(EconomyState(favorites=self._favorites))
        self._show_while_playing()
        self._show_results()

    def _show_league(self, league: League) -> None:
        self.context.panel.title = f"{self.name} ({league.name})"
        self._update()

    def _show_prices(self) -> None:
        self._show_status()
        self._show_results()

    def _show_status(self) -> None:
        self.status.setText(self._status())

    def _status(self) -> str:
        prices = self.context.prices
        if prices.loading and not prices.all:
            return "Loading prices from poe.ninja…"
        if prices.error is not None:
            return f"Can't load prices from poe.ninja: {prices.error}."
        if prices.fetched_at is None:
            return LOADS_WHEN_SEARCHING
        status = f"Fetched from poe.ninja at {prices.fetched_at:%H:%M}."
        if not prices.all:
            # For example because the league ended.
            status = f"poe.ninja has no prices of {prices.league.name}."
        if prices.problems:
            titles = ", ".join(category.title for category in prices.problems)
            error = next(iter(prices.problems.values()))
            status += f" Can't load {titles}: {error}."
        return status

    def _show_results(self) -> None:
        """Show what the user searches for, else the favorites."""
        query = self._query()
        if query:
            prices = search(self.context.prices.all, query)
            if_empty = f"Nothing on poe.ninja matches “{query}”."
        else:
            by_id = {price.id: price for price in self.context.prices.all}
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
        by_icon = {price.icon: price for price in prices}
        for url in self.results.urls:
            self._load_icon(by_icon[url])

    def _load_icon(self, price: Price) -> None:
        url = price.icon
        if url in self._icons or url in self._loading_icons:
            return
        shipped = shipped_picture(price)
        if shipped is not None:
            self._show_icon(url, QPixmap(str(shipped)))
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
            self._show_icon(url, pixmap)

    def _show_icon(self, url: str, pixmap: QPixmap) -> None:
        self._icons[url] = pixmap
        self.results.set_icon(url, pixmap)
