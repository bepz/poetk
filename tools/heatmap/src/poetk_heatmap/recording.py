"""Where the mouse moved and clicked, counted per cell of a grid over the screen.

The grid covers the screen, whatever its size: a point is given as a fraction
of the screen's width and height, so a recording stays usable when the
resolution changes.
"""

from collections import Counter
from dataclasses import dataclass, field
from enum import Enum, auto

from pydantic import BaseModel, Field

CELL_SIZE = 8
"""How large a cell is on the screen a recording starts on, in pixels."""

type Cell = tuple[int, int]
"""A cell of the grid, as ``(column, row)``."""

type Point = tuple[float, float]
"""A point on the screen, as fractions of its width and height, from 0 to 1."""


class Button(Enum):
    """A mouse button whose clicks are recorded."""

    LEFT = auto()
    RIGHT = auto()


class SavedRecording(BaseModel):
    """A recording as kept in its file. Cells are ``[column, row, count]``."""

    columns: int = Field(default=0, ge=0)
    rows: int = Field(default=0, ge=0)
    moves: int = Field(default=0, ge=0, description="How often the mouse moved.")
    movement: list[tuple[int, int, int]] = Field(default_factory=list)
    left_clicks: list[tuple[int, int, int]] = Field(default_factory=list)
    right_clicks: list[tuple[int, int, int]] = Field(default_factory=list)


@dataclass
class Recording:
    """Counts where the mouse went and where it clicked."""

    columns: int
    rows: int
    moves: int = 0
    """How often the mouse moved, however far."""
    movement: Counter[Cell] = field(default_factory=Counter)
    """How often the mouse passed each cell."""
    clicks: dict[Button, Counter[Cell]] = field(
        default_factory=lambda: {button: Counter() for button in Button}
    )

    @classmethod
    def for_screen(cls, width: int, height: int) -> Recording:
        """An empty recording with cells of `CELL_SIZE` on a screen of this size."""
        return cls(columns=-(-width // CELL_SIZE), rows=-(-height // CELL_SIZE))

    @classmethod
    def load(cls, saved: SavedRecording) -> Recording:
        """The recording that ``saved`` keeps."""
        recording = cls(saved.columns, saved.rows, saved.moves)
        recording.movement = _counter(saved.movement)
        recording.clicks[Button.LEFT] = _counter(saved.left_clicks)
        recording.clicks[Button.RIGHT] = _counter(saved.right_clicks)
        return recording

    def save(self) -> SavedRecording:
        """The recording as kept in its file."""
        return SavedRecording(
            columns=self.columns,
            rows=self.rows,
            moves=self.moves,
            movement=_cells(self.movement),
            left_clicks=_cells(self.clicks[Button.LEFT]),
            right_clicks=_cells(self.clicks[Button.RIGHT]),
        )

    @property
    def is_empty(self) -> bool:
        """Whether nothing was recorded yet."""
        return self.moves == 0 and not any(self.clicks.values())

    def click_count(self, button: Button) -> int:
        """How often ``button`` was clicked."""
        return self.clicks[button].total()

    def cell_at(self, point: Point) -> Cell:
        """The cell that holds ``point``."""
        x, y = point
        column = min(int(x * self.columns), self.columns - 1)
        row = min(int(y * self.rows), self.rows - 1)
        return column, row

    def add_move(self, start: Point, end: Point) -> None:
        """Count a move of the mouse from ``start`` to ``end``.

        Every cell the mouse passed counts once, but not the cell it started
        in: the move before counted that one.
        """
        if start == end:
            return
        self.moves += 1
        first, last = self.cell_at(start), self.cell_at(end)
        steps = max(abs(last[0] - first[0]), abs(last[1] - first[1]))
        if steps == 0:
            self.movement[last] += 1
            return
        for step in range(1, steps + 1):
            column = first[0] + (last[0] - first[0]) * step / steps
            row = first[1] + (last[1] - first[1]) * step / steps
            self.movement[round(column), round(row)] += 1

    def add_click(self, button: Button, point: Point) -> None:
        """Count a click of ``button`` at ``point``."""
        self.clicks[button][self.cell_at(point)] += 1


def _counter(cells: list[tuple[int, int, int]]) -> Counter[Cell]:
    return Counter({(column, row): count for column, row, count in cells})


def _cells(counter: Counter[Cell]) -> list[tuple[int, int, int]]:
    return [(column, row, count) for (column, row), count in sorted(counter.items())]
