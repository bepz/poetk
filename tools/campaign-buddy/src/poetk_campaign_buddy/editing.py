"""Changes the editor makes to a route's sections, steps and level notes.

Each function changes the route in place and returns what to select
afterwards, so the editor keeps the user's place.
"""

from dataclasses import dataclass

from poetk_campaign_buddy.route import LevelNote, Route, Section, Step


@dataclass(frozen=True)
class Position:
    """A section, or a step within it if ``step`` is set."""

    section: int
    step: int | None = None


def add_section(route: Route, after: Position | None) -> Position:
    """Add an empty section after the one at ``after``, or at the end."""
    index = len(route.sections) if after is None else after.section + 1
    route.sections.insert(index, Section(name=f"Section {len(route.sections) + 1}"))
    return Position(index)


def add_step(route: Route, at: Position, zone: str) -> Position:
    """Add a step for ``zone`` after the step at ``at``, or at its section's end."""
    steps = route.sections[at.section].steps
    index = len(steps) if at.step is None else at.step + 1
    steps.insert(index, Step(zone=zone))
    return Position(at.section, index)


def remove(route: Route, at: Position) -> Position | None:
    """Remove the section or step at ``at``. A section goes with its steps."""
    if at.step is None:
        del route.sections[at.section]
        if not route.sections:
            return None
        return Position(min(at.section, len(route.sections) - 1))
    steps = route.sections[at.section].steps
    del steps[at.step]
    if not steps:
        return Position(at.section)
    return Position(at.section, min(at.step, len(steps) - 1))


def move(route: Route, at: Position, offset: int) -> Position:
    """Move the section or step at ``at`` one place up (-1) or down (+1).

    A step at the edge of its section moves into the neighbouring section.
    Nothing moves past the start or end of the route.
    """
    if at.step is None:
        return _move_section(route, at.section, offset)
    return _move_step(route, at.section, at.step, offset)


def _move_section(route: Route, index: int, offset: int) -> Position:
    target = index + offset
    if not 0 <= target < len(route.sections):
        return Position(index)
    sections = route.sections
    sections[index], sections[target] = sections[target], sections[index]
    return Position(target)


def _move_step(route: Route, section: int, index: int, offset: int) -> Position:
    steps = route.sections[section].steps
    target = index + offset
    if 0 <= target < len(steps):
        steps[index], steps[target] = steps[target], steps[index]
        return Position(section, target)
    neighbour = section + offset
    if not 0 <= neighbour < len(route.sections):
        return Position(section, index)
    step = steps.pop(index)
    neighbour_steps = route.sections[neighbour].steps
    inserted = len(neighbour_steps) if offset < 0 else 0
    neighbour_steps.insert(inserted, step)
    return Position(neighbour, inserted)


def add_level_note(route: Route) -> int | None:
    """Add a note for the level after the highest one, or the lowest free level.

    Returns:
        The new note's index, or `None` if every level has a note already.
    """
    used = {note.level for note in route.levels}
    free = [level for level in range(1, 101) if level not in used]
    if not free:
        return None
    highest = max(used, default=0)
    note = LevelNote(level=next((level for level in free if level > highest), free[0]))
    route.levels.append(note)
    return sort_level_notes(route, note)


def remove_level_note(route: Route, index: int) -> int | None:
    """Remove the level note at ``index``. Returns the index to select next."""
    del route.levels[index]
    if not route.levels:
        return None
    return min(index, len(route.levels) - 1)


def sort_level_notes(route: Route, note: LevelNote) -> int:
    """Sort the level notes by level. Returns the new index of ``note``."""
    route.levels.sort(key=lambda each: each.level)
    return next(index for index, each in enumerate(route.levels) if each is note)
