"""The leagues of Path of Exile 2, to let the user choose one.

The league that the user plays in is an option of poetk, which tools read with
`ToolContext.league`, so they need no option for it. Use `bundled_leagues` to
list the leagues and `LeagueId` for options that mean another league: the options
show a `LeaguePicker` for them.

The list is shipped as ``leagues.json`` next to this module. It comes from
poe.ninja, and poetk's developers update it with
``scripts/update_leagues.py`` when leagues start or end. So a poetk that is
older than a league doesn't know it.
"""

from collections.abc import Callable
from functools import cache
from importlib.resources import files
from typing import Annotated, Any

from pydantic import BaseModel, Field
from PySide6.QtWidgets import QComboBox

from poetk._handlers import Handlers
from poetk.options import Editor, EditorContext, OptionEditor

LEAGUES_FILE_NAME = "leagues.json"

PERMANENT_LEAGUES = frozenset(
    {"Standard", "Hardcore", "Early Access", "HC Early Access"}
)
"""The ids of the leagues that don't end. poe.ninja doesn't tell them apart."""


class League(BaseModel):
    """A league of Path of Exile 2, like *Standard*."""

    id: str = Field(description="How poe.ninja's API names the league.")
    name: str

    @property
    def is_permanent(self) -> bool:
        """Whether it doesn't end, like *Standard*, unlike a challenge league."""
        return self.id in PERMANENT_LEAGUES


class LeagueList(BaseModel):
    """The leagues of Path of Exile 2."""

    source: str
    leagues: list[League] = Field(
        min_length=1,
        description="The current league first, then the others in poe.ninja's "
        "order: the challenge leagues, then the permanent ones.",
    )

    @property
    def current(self) -> League:
        """The current league: the challenge league while one runs."""
        return self.leagues[0]

    def league(self, league_id: str) -> League | None:
        """The league with ``league_id``, or `None` if it is unknown."""
        return next((league for league in self.leagues if league.id == league_id), None)


@cache
def bundled_leagues() -> LeagueList:
    """The league list shipped with poetk."""
    text = files(__package__).joinpath(LEAGUES_FILE_NAME).read_text(encoding="utf-8")
    return LeagueList.model_validate_json(text)


class PlayedLeague:
    """The league that the user plays in. poetk shares it between the tools."""

    def __init__(self) -> None:
        """Start with the current league."""
        self._league = bundled_leagues().current
        self._changed = Handlers[League]()

    @property
    def league(self) -> League:
        """The league. Setting it tells the handlers if it is another one."""
        return self._league

    @league.setter
    def league(self, league: League) -> None:
        if league != self._league:
            self._league = league
            self._changed.call(league)

    def on_changed(self, handler: Callable[[League], None]) -> Callable[[], None]:
        """Call ``handler`` with the league whenever it changes.

        Returns:
            A function that removes the handler.
        """
        return self._changed.add(handler)


class LeagueEditor(OptionEditor):
    """Lets the user choose a `LeagueId` option by the league's name."""

    def create(self, current: Any, optional: bool, context: EditorContext) -> Editor:
        """A `LeaguePicker`, whose first league stands for `None` if it's optional."""
        leagues = bundled_leagues()
        picker = LeaguePicker(leagues)
        if optional:
            picker.setItemText(0, f"{leagues.current.name} (current)")
            picker.setItemData(0, "")
            if current == leagues.current.id:
                current = None
        picker.league = current or ""

        def value() -> str | None:
            league = picker.league
            return None if optional and not league else league

        return Editor(picker, value)


LeagueId = Annotated[str, LeagueEditor()]
"""The id of a league, as an option the user chooses by the league's name.

In an optional one, the current league stands for `None`, and is marked as
*(current)*. So the option follows the next league once that is the current one::

    class MyConfig(BaseModel):
        league: LeagueId = "Standard"
        price_league: LeagueId | None = None
"""


class LeaguePicker(QComboBox):
    """Chooses a league by name."""

    def __init__(self, leagues: LeagueList) -> None:
        """List the leagues of ``leagues``, in their order."""
        super().__init__()
        for league in leagues.leagues:
            self.addItem(league.name, league.id)

    @property
    def league(self) -> str:
        """The id of the chosen league. A league the list doesn't know is added."""
        return self.currentData()

    @league.setter
    def league(self, league_id: str) -> None:
        if self.findData(league_id) < 0:
            self.insertItem(0, f"{league_id} (unknown league)", league_id)
        self.setCurrentIndex(self.findData(league_id))
