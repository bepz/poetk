"""A run: when it started, how long it took, and what happened on the way.

Times are seconds of run time, so pauses don't count. Run files are JSON::

    {
      "started_at": "2026-12-12T18:03:12",
      "time": 5025.4,
      "finished": true,
      "characters": ["Exile"],
      "events": [
        {"type": "area", "time": 0.0, "logged_at": "2026-12-12T18:03:12",
         "area_id": "G1_1", "name": "The Riverbank", "duration": 95.2},
        {"type": "level", "time": 40.1, "logged_at": "2026-12-12T18:03:52",
         "character": "Exile", "level": 2}
      ]
    }
"""

from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class _Event(BaseModel):
    model_config = ConfigDict(extra="forbid")

    time: float = Field(ge=0, description="Run time when it happened.")
    logged_at: datetime = Field(description="When the game logged it.")


class AreaVisit(_Event):
    """The player entered an area, and stayed for ``duration``."""

    type: Literal["area"] = "area"
    area_id: str
    name: str | None = Field(
        default=None, description="The area's name, once the game reported it."
    )
    duration: float | None = Field(
        default=None, ge=0, description="`None` while the player is still there."
    )


class LevelReached(_Event):
    """A character reached a level."""

    type: Literal["level"] = "level"
    character: str
    level: int


class Death(_Event):
    """A character died."""

    type: Literal["death"] = "death"
    character: str


type RunEvent = Annotated[AreaVisit | LevelReached | Death, Field(discriminator="type")]


class Run(BaseModel):
    """A run, finished or not."""

    model_config = ConfigDict(extra="forbid")

    started_at: datetime = Field(description="Wall-clock time of the start.")
    time: float = Field(default=0, ge=0, description="Run time so far.")
    finished: bool = False
    characters: list[str] = Field(
        default_factory=list, description="Characters who leveled up during the run."
    )
    events: list[RunEvent] = Field(default_factory=list)

    def current_visit(self) -> AreaVisit | None:
        """The area visit that is still going on, if any."""
        visits = [event for event in self.events if isinstance(event, AreaVisit)]
        if visits and visits[-1].duration is None and not self.finished:
            return visits[-1]
        return None


def file_name(run: Run) -> str | None:
    """The file name for ``run``: its character and start time.

    `None` if the run has no character or several, e.g. played in a party.
    """
    if len(run.characters) != 1:
        return None
    return f"{run.characters[0]}_{run.started_at:%Y-%m-%d_%H-%M-%S}.json"


def load_run(path: Path) -> Run:
    """Read the run saved at ``path``.

    Raises:
        OSError: If the file can't be read.
        pydantic.ValidationError: If it isn't a valid run.
    """
    return Run.model_validate_json(path.read_text(encoding="utf-8"))


def save_run(run: Run, path: Path) -> None:
    """Write ``run`` to ``path`` as pretty-printed JSON, creating its folder."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(run.model_dump_json(indent=2) + "\n", encoding="utf-8")
