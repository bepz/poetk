"""Update the price history that ``scripts/compare_leagues.py`` starts with.

That downloads newer days itself, so run this only now and then, to have fewer
days to download on a new PC::

    uv run python scripts/update_price_history.py

It writes ``scripts/league_prices/history.parquet``. With ``--all``, it starts
over from the first day, e.g. after a change of how prices are read from the
trades.
"""

import argparse
from datetime import UTC, datetime

from league_prices.history import HISTORY_FILE, PriceHistory, update


def main() -> None:  # pragma: no cover - downloads and changes the repository
    """Add the days since the last update to ``history.parquet``."""
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    parser.add_argument("--all", action="store_true", help="start from the first day")
    start_over = parser.parse_args().all
    history = PriceHistory.empty() if start_over else PriceHistory.load(HISTORY_FILE)
    history, error = update(history, datetime.now(UTC))
    history.save(HISTORY_FILE)
    print(f"Prices up to {history.through}, of: {', '.join(history.leagues)}")
    if error is not None:
        raise SystemExit(f"error: Can't load newer days: {error}")


if __name__ == "__main__":  # pragma: no cover - script entry point
    main()
