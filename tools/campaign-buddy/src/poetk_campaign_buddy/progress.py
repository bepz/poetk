"""Where the player is on the route, and which level notes apply.

The rules are deliberately simple: the route only moves on when the player
enters the zone of the next step. Everything else, like a town portal, a
hideout or a zone further ahead, leaves it where it is. The user corrects it
by hand when it is wrong.
"""

from pathlib import Path

from pydantic import BaseModel, Field

from poetk_campaign_buddy.route import LevelNote, Route

NEW_CHARACTER_AREA = "G1_1"
"""The Riverbank, where every new character starts: there's no way back to it."""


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


def advance(route: Route, step: int, area_id: str) -> int:
    """The step after entering the area ``area_id`` while on ``step``."""
    steps = route.steps
    following = step + 1
    if following < len(steps) and steps[following].step.zone == area_id:
        return following
    return step


def clamp(route: Route, step: int) -> int:
    """Limit ``step`` to the route's steps, e.g. after the route got shorter."""
    return max(0, min(step, len(route.steps) - 1))


def starts_new_character(area_id: str, previous_area_id: str | None) -> bool:
    """Whether entering ``area_id`` means the player started a new character.

    Entering The Riverbank again, e.g. after dying there, doesn't.
    """
    return area_id == NEW_CHARACTER_AREA and previous_area_id != NEW_CHARACTER_AREA


def active_level_notes(
    route: Route, level: int | None, dismissed: list[int]
) -> list[LevelNote]:
    """The notes of the levels reached that the user didn't dismiss, lowest first."""
    if level is None:
        return []
    return sorted(
        (
            note
            for note in route.levels
            if note.level <= level and note.level not in dismissed
        ),
        key=lambda note: note.level,
    )


def xp_level_gap(character_level: int, area_level: int) -> int | None:
    """How far the area level is above (+) or below (-) the character's level.

    `None` while it is close enough for full experience: within 3 levels, and
    one more for every 16 levels of the character.
    """
    gap = area_level - character_level
    return gap if abs(gap) > 3 + character_level // 16 else None
