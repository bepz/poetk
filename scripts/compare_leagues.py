"""Compare the prices of items in different Path of Exile 2 leagues.

Opens a page in the browser with a graph in which every league starts at day 1::

    uv run scripts/compare_leagues.py

The page is the marimo notebook ``scripts/league_notebook.py``. With
``--edit``, it opens as a notebook, to change it or to explore the prices.
Ctrl+C stops it.

It isn't one of poetk's tools, so it runs without poetk, and no release
includes it. The prices come from the history of the game's currency exchange,
see `league_prices.history`. New days are kept in
``%APPDATA%/poetk/league-prices``, like the choice of what to compare.
"""

import argparse
import contextlib
import subprocess
import sys
from pathlib import Path

NOTEBOOK = Path(__file__).with_name("league_notebook.py")


def main() -> None:  # pragma: no cover - runs until the user stops it
    """Serve the notebook on this computer and open it in the browser."""
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    parser.add_argument("--edit", action="store_true", help="open as a notebook")
    command = "edit" if parser.parse_args().edit else "run"
    with contextlib.suppress(KeyboardInterrupt):
        subprocess.run([sys.executable, "-m", "marimo", command, NOTEBOOK], check=True)


if __name__ == "__main__":  # pragma: no cover - script entry point
    main()
