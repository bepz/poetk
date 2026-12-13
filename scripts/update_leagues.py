"""Update the leagues that poetk ships, from poe.ninja.

Run it when a league starts or ends::

    uv run python scripts/update_leagues.py

It asks poe.ninja once for its list of Path of Exile 2 leagues and writes
the list to ``src/poetk/leagues.json``. Commit the file to ship it.
"""

import urllib.request
from importlib.metadata import version
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from poetk.leagues import LEAGUES_FILE_NAME, League, LeagueList

ROOT = Path(__file__).parent.parent
LEAGUES_FILE = ROOT / "src" / "poetk" / LEAGUES_FILE_NAME
LEAGUES_URL = "https://poe.ninja/poe2/api/economy/leagues"
USER_AGENT = f"poetk-update-leagues/{version('poetk')} (+https://bepz.github.io/poetk/)"
TIMEOUT_SECONDS = 20


def leagues_json(data: bytes) -> str:
    """The text of ``leagues.json`` for ``data``, poe.ninja's list of leagues.

    Raises:
        ValueError: If ``data`` isn't a list of leagues.
    """
    leagues = TypeAdapter(list[League]).validate_json(data)
    league_list = LeagueList(source="poe.ninja", leagues=leagues)
    return league_list.model_dump_json(indent=2) + "\n"


def download_leagues() -> bytes:
    """poe.ninja's list of leagues."""
    request = urllib.request.Request(LEAGUES_URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return response.read()


def main() -> None:
    """Write poe.ninja's leagues to ``leagues.json``."""
    try:
        text = leagues_json(download_leagues())
    except ValidationError as error:
        message = f"poe.ninja's leagues aren't what poetk expects: {error}"
        raise SystemExit(message) from error
    LEAGUES_FILE.write_text(text, encoding="utf-8", newline="\n")
    leagues = LeagueList.model_validate_json(text).leagues
    names = ", ".join(league.name for league in leagues)
    print(f"Wrote {len(leagues)} leagues to {LEAGUES_FILE.relative_to(ROOT)}: {names}")


if __name__ == "__main__":
    main()
