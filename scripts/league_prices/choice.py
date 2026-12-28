"""What the user compares, and where it is kept."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

from pydantic import BaseModel, Field

from league_prices.history import CHAOS, DIVINE, EXALTED
from poetk import PriceUnit
from poetk.config import default_config_path

DATA_FOLDER_NAME = "league-prices"

DEFAULT_LEAGUES = 3
"""How many of the latest leagues show until the user chooses."""


class Currency(NamedTuple):
    """A currency that prices can show in."""

    name: str
    id: str
    abbreviation: str


UNITS: Mapping[PriceUnit, Currency] = {
    PriceUnit.EXALTED: Currency("Exalted Orbs", EXALTED, "ex"),
    PriceUnit.DIVINE: Currency("Divine Orbs", DIVINE, "div"),
    PriceUnit.CHAOS: Currency("Chaos Orbs", CHAOS, "chaos"),
}
"""The currencies to choose from."""


class Choice(BaseModel):
    """What the user compares."""

    leagues: list[str] | None = Field(
        default=None, description="Their names, or None for the latest ones."
    )
    items: list[str] = Field(
        default_factory=lambda: [DIVINE], description="The ids of the items."
    )
    unit: PriceUnit = PriceUnit.EXALTED
    logarithmic: bool = False

    def known_leagues(self, known: Sequence[str]) -> list[str]:
        """The chosen ones of the ``known`` leagues, which start with the oldest."""
        if self.leagues is None:
            return list(known[-DEFAULT_LEAGUES:])
        return [league for league in known if league in self.leagues]


def data_dir() -> Path:
    """Where the choice and downloaded prices are kept."""
    return default_config_path().with_name(DATA_FOLDER_NAME)
