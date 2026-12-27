"""Compare the prices of items in different Path of Exile 2 leagues.

Opens a window with a graph in which every league starts at day 1::

    uv run python scripts/compare_leagues.py

Choose the leagues and items to compare beside the graph. It isn't one of
poetk's tools, so it runs without poetk, and no release includes it.

The prices come from the history of the game's currency exchange, see
`league_prices.history`. The days since ``scripts/league_prices/history.json.gz``
was updated are downloaded once and kept in ``%APPDATA%/poetk/league-prices``,
like the choice of what to compare.
"""

import sys

from league_prices.window import LeaguePricesWindow
from PySide6.QtWidgets import QApplication

from poetk import theme
from poetk.app.fonts import use_bundled_font
from poetk.config import default_config_path

DATA_FOLDER_NAME = "league-prices"


def main() -> None:  # pragma: no cover - runs the Qt event loop until the user quits
    """Show the window until the user closes it."""
    app = QApplication(sys.argv)
    theme._use_in_qt()
    # After the style, which would give lists the system's font again.
    use_bundled_font()
    window = LeaguePricesWindow(default_config_path().with_name(DATA_FOLDER_NAME))
    app.aboutToQuit.connect(window.stop)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":  # pragma: no cover - script entry point
    main()
