"""Update the price history that ``scripts/compare_leagues.py`` starts with.

That downloads newer days itself, so run this only now and then, to have fewer
days to download on a new PC::

    uv run python scripts/update_price_history.py

It downloads the trades of one hour of each day since the last update from
the history of the game's currency exchange, and adds their prices to
``scripts/league_prices/history.json.gz``.
With ``--all``, it starts over from the first day, e.g. after a change of how
prices are read from the trades.
"""

import argparse
import gzip
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from importlib.metadata import version

from league_prices.history import (
    HISTORY_FILE,
    DayPrices,
    PriceHistory,
    day_url,
    days_after,
    load_bundled_history,
    parse_day,
)

USER_AGENT = f"poetk-update-price-history/{version('poetk')}"
TIMEOUT_SECONDS = 60
DOWNLOADS_AT_ONCE = 4


def update_history(
    history: PriceHistory, now: datetime, download: Callable[[date], bytes]
) -> int:
    """Add the days since the last update to ``history``, and return how many.

    Args:
        history: What to add the days to.
        now: The time now, which says which days are published.
        download: Gets the exchange's answer for a day, see `day_url`.
    """

    def load(day: date) -> DayPrices:
        return parse_day(download(day), day)

    days = days_after(history.through, now)
    with ThreadPoolExecutor(DOWNLOADS_AT_ONCE) as pool:
        for day, prices in zip(days, pool.map(load, days), strict=True):
            history.add(day, prices)
    return len(days)


def history_file(history: PriceHistory) -> bytes:
    """The content of ``history.json.gz`` for ``history``."""
    # Without the time, the file changes only if the history does.
    return gzip.compress(history.model_dump_json().encode(), mtime=0)


def download_day(day: date) -> bytes:
    """The exchange's trades for the prices of ``day``."""
    headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"}
    request = urllib.request.Request(day_url(day), headers=headers)
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        data = response.read()
        is_compressed = response.headers.get("Content-Encoding") == "gzip"
    return gzip.decompress(data) if is_compressed else data


def main() -> None:
    """Add the days since the last update to ``history.json.gz``."""
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    parser.add_argument("--all", action="store_true", help="start from the first day")
    start_over = parser.parse_args().all
    history = PriceHistory() if start_over else load_bundled_history()
    count = update_history(history, datetime.now(UTC), download_day)
    HISTORY_FILE.write_bytes(history_file(history))
    leagues = ", ".join(history.leagues)
    print(f"Added {count} days, up to {history.through}, of: {leagues}")


if __name__ == "__main__":
    main()
