"""The Runic Remnant Checker: prices the runeshape combinations in the book."""

from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PySide6.QtGui import QImage

from poetk import PriceUnit, Tool, format_amount, game_data, price_amounts
from poetk_runic_remnant.book import (
    SPACING,
    TILE_PIXELS,
    BookReader,
    Border,
    Picture,
    Row,
)
from poetk_runic_remnant.combinations import Combinations, reward_price
from poetk_runic_remnant.custom_values import (
    CustomValue,
    RunicRemnantConfig,
    currency_picture,
    in_divines,
)
from poetk_runic_remnant.labels import PriceLabel, PriceLabels, Worth

ICON = Path(__file__).with_name("icons") / "runic-remnant.svg"

READ_SECONDS = 0.2
"""How often the tool checks whether the book is open, while the game has
focus. A check takes a fraction of a millisecond, so prices show soon after
the book opens."""

OPEN_READ_SECONDS = 0.3
"""How often the book is read while it is open: so prices follow the list
closely as it scrolls."""

CHECK_SECONDS = 0.05
"""How often a read in the background is checked for being done."""

SCREEN_HEIGHT = 2160
"""How high a screen is in pixels where runes are `TILE_PIXELS` large. The
book is as large as the screen is high: the game has no option for the size
of its interface."""

BORDER = (0.03, 0.087, 0.49, 0.021)
"""Where the top of the book's parchment is, which `Border` looks for: its
left, top, width and height, in screen heights."""

BORDER_PICTURE = Path(__file__).with_name("book-border.png")

BOOK_WIDTH = 0.56
BOOK_HEIGHT = 0.72
"""How much of the screen the book covers from its top left corner, in screen
heights."""

ROWS_LEFT = 112 / SCREEN_HEIGHT
"""Where the rows' first runes start, in screen heights."""

LABEL_LEFT = 13.15
"""How far right of the rows' first runes the book's right edge is, in tiles
apart: where prices show."""

STILL = 0.15
"""How far a row can seem to move from one read to the next while it doesn't,
in tiles: reads find rows to a few pixels only. Its price moves only once the
row moved farther, as when the list scrolls."""

LOW_SHARE = 0.25
"""The share of the highest price that shows, below which prices are dim."""


@dataclass(frozen=True)
class _Amount:
    """What a combination is worth, as it shows."""

    amount: float
    currency: PriceUnit
    divines: float | None
    """The same in divine orbs, to compare it with others, if it's known."""


class RunicRemnant(Tool[RunicRemnantConfig]):
    """Writes next to each runeshape combination in the book what it is worth.

    While the game has focus, it checks five times a second whether the book
    is open, by the top of its parchment. While it is, it reads the book in
    the background. It finds the combinations by the pictures of their runes,
    also when the player scrolls the list, and prices their rewards with
    poe.ninja's prices of the league that the player plays in, unless the
    player set a custom value.
    """

    name = "Runic Remnant Checker"
    icon = ICON
    config_model = RunicRemnantConfig

    def start(self) -> None:
        """Read the book whenever the game has focus."""
        pictures = game_data.runeshape_pictures()
        self._reader = BookReader(set(pictures.values()), game_data.runeshape_tile())
        self._combinations = Combinations(game_data.runeshapes(), pictures)
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._reading: Future[list[Row]] | None = None
        self._ratio = 1.0
        """How much larger the picture being read is than the overlay."""
        self._border = Border(BORDER_PICTURE)
        self._book_open = False
        self._rows: list[tuple[float, game_data.Runeshape]] = []
        """Where the combinations that show are, from the top, and which."""

        self.layer = PriceLabels()
        self.context.add_layer(self.layer)
        self._read_timer = self.context.add_timer(READ_SECONDS, self._read)
        self._check_timer = self.context.add_timer(CHECK_SECONDS, self._check)
        self.context.on_game_focus_changed(self._follow_focus)
        self.context.on_prices_changed(self._show_prices)
        self.context.on_config_changed(lambda _config: self._show_prices())
        self._follow_focus(self.context.game_focused)

    def stop(self) -> None:
        """Forget the read that runs, if one does."""
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _follow_focus(self, focused: bool) -> None:
        if focused:
            self._read_timer.start()
            self._check_timer.start()
            return
        self._read_timer.stop()
        self._check_timer.stop()
        self._close_book()

    def _read(self) -> None:
        """Read the book in the background if it's open, unless a read still runs."""
        if self._reading is not None:
            return
        height = self.layer.height()
        if not self._book_open:
            border = self.context.grab_screen(_area(BORDER, height))
            if not self._border.shows(_pixels(border)):
                return
        image = self.context.grab_screen(_area((0, 0, BOOK_WIDTH, BOOK_HEIGHT), height))
        self._ratio = image.devicePixelRatio()
        scale = self._screen_height() / SCREEN_HEIGHT
        left = ROWS_LEFT * self._screen_height()
        self._reading = self._executor.submit(
            self._reader.read, _pixels(image), scale, left
        )

    def _check(self) -> None:
        """Show what the read found, once it's done."""
        if self._reading is None or not self._reading.done():
            return
        rows = self._reading.result()
        self._reading = None
        known = [
            (row, runeshape)
            for row in rows
            if (runeshape := self._combinations.find(row.pictures)) is not None
        ]
        if known:
            self._found(known)
        else:
            self._close_book()

    def _close_book(self) -> None:
        if not self._book_open:
            return
        self._book_open = False
        self._read_timer.seconds = READ_SECONDS
        self._rows = []
        self._show_prices()

    def _found(self, known: list[tuple[Row, game_data.Runeshape]]) -> None:
        if not self._book_open:
            self._book_open = True
            self._read_timer.seconds = OPEN_READ_SECONDS
        self._rows = self._steady(known, self._tile())
        # Custom values are compared with poe.ninja's prices in divine orbs.
        custom = self._custom_values()
        if any(
            runeshape.reward is not None or runeshape.id in custom
            for _top, runeshape in self._rows
        ):
            self.context.prices.update()
        self._show_prices()

    def _screen_height(self) -> float:
        """How high the screen is, in its own pixels."""
        return self.layer.height() * self._ratio

    def _tile(self) -> float:
        """How large the book shows runes, in the screen's own pixels."""
        return self._screen_height() / SCREEN_HEIGHT * TILE_PIXELS

    def _steady(
        self, rows: list[tuple[Row, game_data.Runeshape]], tile: float
    ) -> list[tuple[float, game_data.Runeshape]]:
        """Where ``rows`` are, where they were unless they moved `STILL` far."""
        before = {runeshape.id: top for top, runeshape in self._rows}
        steady: list[tuple[float, game_data.Runeshape]] = []
        for row, runeshape in rows:
            top = before.get(runeshape.id, row.top)
            if abs(row.top - top) >= STILL * tile:
                top = row.top
            steady.append((top, runeshape))
        return steady

    def _show_prices(self) -> None:
        custom = self._custom_values()
        worth = [
            (top, runeshape, self._amount(runeshape, custom.get(runeshape.id)))
            for top, runeshape in self._rows
        ]
        amounts = [
            (top, amount) for top, _runeshape, amount in worth if amount is not None
        ]
        if not amounts:
            self.layer.clear()
            return
        tile = self._tile()
        left = ROWS_LEFT * self._screen_height()
        best = max((amount.divines or 0 for _top, amount in amounts), default=0)
        labels = [
            PriceLabel(
                format_amount(amount.amount),
                currency_picture(amount.currency),
                (top + tile / 2) / self._ratio,
                _worth(amount.divines, best),
            )
            for top, amount in amounts
        ]
        self.layer.show_prices(
            labels,
            left=(left + LABEL_LEFT * SPACING * tile) / self._ratio,
            height=SPACING * tile / self._ratio,
        )

    def _custom_values(self) -> dict[str, CustomValue]:
        """The player's custom values, by combination."""
        values = self.context.config.custom_values
        return {value.combination: value for value in values}

    def _amount(
        self, runeshape: game_data.Runeshape, custom: CustomValue | None
    ) -> _Amount | None:
        """What ``runeshape`` is worth: ``custom``, the player's, else poe.ninja's."""
        prices = self.context.prices
        if custom is not None:
            return _Amount(custom.amount, custom.currency, in_divines(custom, prices))
        price = reward_price(runeshape, prices)
        if price is None:
            return None
        amount, currency = price_amounts(price, {PriceUnit.ADAPTIVE})[0]
        return _Amount(amount, currency, price.divines)


def _worth(divines: float | None, best: float) -> Worth:
    """How ``divines`` compares with the highest price that shows, ``best``."""
    if divines is None:
        return Worth.FAIR
    if divines >= best:
        return Worth.BEST
    if divines < LOW_SHARE * best:
        return Worth.LOW
    return Worth.FAIR


def _pixels(image: QImage) -> Picture:
    """The pixels of ``image``, as OpenCV has them."""
    image = image.convertToFormat(QImage.Format.Format_RGB32)
    height, width = image.height(), image.width()
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(
        height, image.bytesPerLine()
    )
    # Each pixel is blue, green, red and an unused byte.
    return rows[:, : width * 4].reshape(height, width, 4)[:, :, :3].copy()


def _area(
    part: tuple[float, float, float, float], height: int
) -> tuple[int, int, int, int]:
    """``part`` of a screen ``height`` high, from screen heights to its pixels."""
    x, y, width, part_height = part
    return (
        round(x * height),
        round(y * height),
        round(width * height),
        round(part_height * height),
    )
