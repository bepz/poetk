"""Gets the days that the price history that comes with the code doesn't have yet."""

from collections.abc import Callable
from datetime import UTC, date, datetime
from functools import cached_property, partial
from pathlib import Path

from pydantic import TypeAdapter

from league_prices.history import (
    DayPrices,
    PriceHistory,
    day_url,
    days_after,
    load_bundled_history,
    parse_day,
)
from poetk import save_text
from poetk.downloader import Downloader

CACHE_FOLDER_NAME = "cache"

_DAY_PRICES = TypeAdapter[DayPrices](DayPrices)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class HistoryLoader:
    """Adds the days since the bundled history to it, one after the other.

    A day needs one download, whose prices are kept on disk, as the past doesn't
    change.
    """

    def __init__(
        self,
        folder: Path,
        on_changed: Callable[[], None],
        *,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        """Keep the prices of downloaded days in ``folder``.

        Args:
            folder: Holds a file for each day.
            on_changed: Called when a day was added, and when loading starts,
                ends or fails.
            clock: Tells the time, which decides which days there are.
        """
        self._folder = folder
        self._on_changed = on_changed
        self._clock = clock
        self._downloader = Downloader(folder / CACHE_FOLDER_NAME)
        self._missing: list[date] = []
        self._error: str | None = None

    @cached_property
    def history(self) -> PriceHistory:
        """The prices known so far."""
        return load_bundled_history()

    @property
    def missing_days(self) -> int:
        """How many days are still to be loaded, or 0 if nothing loads."""
        return len(self._missing)

    @property
    def error(self) -> str | None:
        """Why the last load failed, if it did."""
        return self._error

    def update(self) -> None:
        """Load the missing days, unless they are loading or there are none."""
        if self._missing:
            return
        self._missing = days_after(self.history.through, self._clock())
        if self._missing:
            self._error = None
            self._load_next()

    def close(self) -> None:
        """Cancel the downloads."""
        self._downloader.close()

    def _load_next(self) -> None:
        """Add the days kept on disk, up to the first one to download."""
        while self._missing:
            day = self._missing[0]
            prices = self._kept_prices(day)
            if prices is None:
                self._downloader.get(
                    day_url(day), partial(self._got_day, day), self._fail
                )
                break
            self._add(day, prices)
        self._on_changed()

    def _got_day(self, day: date, data: bytes) -> None:
        try:
            prices = parse_day(data, day)
        except ValueError:
            self._fail("the exchange's history isn't what poetk expects")
            return
        save_text(self._file(day), _DAY_PRICES.dump_json(prices).decode())
        self._add(day, prices)
        self._load_next()

    def _add(self, day: date, prices: DayPrices) -> None:
        self.history.add(day, prices)
        self._missing.remove(day)

    def _fail(self, error: str) -> None:
        self._missing = []
        self._error = error
        self._on_changed()

    def _kept_prices(self, day: date) -> DayPrices | None:
        try:
            return _DAY_PRICES.validate_json(self._file(day).read_bytes())
        except OSError, ValueError:
            return None

    def _file(self, day: date) -> Path:
        return self._folder / f"{day}.json"
