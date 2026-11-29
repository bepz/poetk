"""Where the player is on the route, and which level note applies.

The rules are deliberately simple: the route only moves on when the player
enters the zone of the next step. Everything else, like a town portal, a
hideout or a zone further ahead, leaves it where it is. The user corrects it
by hand when it is wrong.
"""

from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from poetk_campaign_buddy.route import LevelNote, Route


class Progress(BaseModel):
    """What the companion remembers between sessions."""

    route_file: Path | None = Field(
        default=None, description="The route the step belongs to."
    )
    step: int = Field(default=0, ge=0, description="Index into the route's steps.")
    level: int | None = Field(
        default=None, description="The character's level from the last level-up."
    )
    dismissed_levels: list[int] = Field(
        default_factory=list, description="Levels whose notes the user dismissed."
    )


def load_progress(path: Path) -> Progress:
    """Read saved progress, or start fresh if there is none or it is unreadable."""
    try:
        return Progress.model_validate_json(path.read_text(encoding="utf-8"))
    except OSError, ValidationError:
        return Progress()


def save_progress(progress: Progress, path: Path) -> None:
    """Write ``progress`` to ``path``."""
    path.write_text(progress.model_dump_json(indent=2) + "\n", encoding="utf-8")


def advance(route: Route, step: int, area_id: str) -> int:
    """The step after entering the area ``area_id`` while on ``step``."""
    steps = route.steps()
    following = step + 1
    if following < len(steps) and steps[following].step.zone == area_id:
        return following
    return step


def clamp(route: Route, step: int) -> int:
    """Limit ``step`` to the route's steps, e.g. after the route got shorter."""
    return max(0, min(step, len(route.steps()) - 1))


def active_level_note(
    route: Route, level: int | None, dismissed: list[int]
) -> LevelNote | None:
    """The note for the highest level reached, unless the user dismissed it."""
    if level is None:
        return None
    reached = [note for note in route.levels if note.level <= level]
    if not reached:
        return None
    note = max(reached, key=lambda note: note.level)
    return None if note.level in dismissed else note
