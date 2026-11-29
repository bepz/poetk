"""The route through the campaign: steps with notes, and notes for levels.

A route is a JSON file the user writes, by hand or with the editor::

    {
      "name": "League start",
      "sections": [
        {
          "name": "Act 1",
          "steps": [
            {"zone": "G1_2", "notes": ["Find the Mud Burrow entrance"]},
            {"zone": "G1_3", "notes": ["Kill the Devourer"]}
          ]
        }
      ],
      "levels": [{"level": 12, "notes": ["Swap to Lightning Arrow"]}]
    }
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator


class _Strict(BaseModel):
    # Reject unknown keys, so a typo in a hand-written route is an error
    # instead of a silently missing note.
    model_config = ConfigDict(extra="forbid")


class Step(_Strict):
    """A stretch of the route that starts when the player enters ``zone``."""

    zone: str = Field(min_length=1, description="Area id, e.g. G1_4.")
    title: str | None = Field(
        default=None, description="Shown instead of the zone's name."
    )
    notes: list[str] = Field(default_factory=list)


class Section(_Strict):
    """A named group of steps, such as an act."""

    name: str = Field(min_length=1)
    steps: list[Step] = Field(default_factory=list)


class LevelNote(_Strict):
    """Notes for when the character reaches ``level``."""

    level: int = Field(ge=1, le=100)
    notes: list[str] = Field(default_factory=list)


@dataclass(frozen=True)
class RouteStep:
    """A step and the section it belongs to."""

    section: Section
    step: Step


class Route(_Strict):
    """A route through the campaign."""

    name: str = Field(min_length=1)
    sections: list[Section] = Field(default_factory=list)
    levels: list[LevelNote] = Field(default_factory=list)

    @field_validator("levels")
    @classmethod
    def _levels_are_unique(cls, levels: list[LevelNote]) -> list[LevelNote]:
        seen: set[int] = set()
        for note in levels:
            if note.level in seen:
                raise ValueError(f"level {note.level} has more than one note")
            seen.add(note.level)
        return levels

    def steps(self) -> Sequence[RouteStep]:
        """All steps in route order, across sections."""
        return [
            RouteStep(section, step)
            for section in self.sections
            for step in section.steps
        ]


def load_route(path: Path) -> Route:
    """Read the route at ``path``.

    Raises:
        OSError: The file can't be read.
        pydantic.ValidationError: The file isn't a valid route.
    """
    return Route.model_validate_json(path.read_text(encoding="utf-8"))


def save_route(route: Route, path: Path) -> None:
    """Write ``route`` to ``path`` as indented JSON, leaving out unset titles."""
    text = route.model_dump_json(indent=2, exclude_none=True)
    path.write_text(text + "\n", encoding="utf-8")
