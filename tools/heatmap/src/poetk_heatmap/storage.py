"""Keeping a recording in a compact file.

The file starts with a header: ``PTKH``, the version of the format, the
grid's columns and rows, and the number of moves. The three grids follow,
compressed together with zlib: movement, left clicks and right clicks. Each
is a count per cell, row by row, as unsigned 32-bit little-endian integers.
"""

import struct
import zlib
from collections import Counter
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from poetk_heatmap.recording import Button, Cell, Recording

MAGIC = b"PTKH"
VERSION = 1
_HEADER = struct.Struct("<4sHHHQ")
"""Magic, version, columns, rows, moves."""

UNREADABLE_SUFFIX = ".unreadable"
"""Added to the name of a file that can't be read, to keep it for the player."""


class RecordingFile:
    """A recording, kept in a file of its own."""

    def __init__(self, path: Path) -> None:
        """Keep the recording at ``path``.

        A recording that an earlier version of the tool kept as JSON, with the
        same name but ending in ``.json``, is converted on the first `load`.
        """
        self.path = path
        self._old_path = path.with_suffix(".json")

    def load(self) -> Recording | None:
        """The saved recording, or `None` if there is none that can be read.

        A file that can't be read is renamed, ending in `UNREADABLE_SUFFIX`,
        so that a new recording doesn't replace it.
        """
        try:
            data = self.path.read_bytes()
        except FileNotFoundError:
            return self._convert_old_file()
        except OSError:
            return None
        try:
            return decode(data)
        except ValueError:
            self.path.replace(self.path.with_name(self.path.name + UNREADABLE_SUFFIX))
            return None

    def save(self, recording: Recording) -> None:
        """Save ``recording``, replacing the file only once it is written in full.

        Raises:
            OSError: If the file can't be written. The file stays as it was.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        unfinished = self.path.with_name(self.path.name + ".tmp")
        unfinished.write_bytes(encode(recording))
        unfinished.replace(self.path)

    def _convert_old_file(self) -> Recording | None:
        try:
            old = _OldRecording.model_validate_json(self._old_path.read_bytes())
        except OSError, ValidationError:
            return None
        recording = Recording(old.columns, old.rows, old.moves)
        recording.movement = _counter(old.movement)
        recording.clicks[Button.LEFT] = _counter(old.left_clicks)
        recording.clicks[Button.RIGHT] = _counter(old.right_clicks)
        self.save(recording)
        self._old_path.unlink()
        return recording


def encode(recording: Recording) -> bytes:
    """``recording`` in the format of the file."""
    header = _HEADER.pack(
        MAGIC, VERSION, recording.columns, recording.rows, recording.moves
    )
    grids = (recording.movement, *(recording.clicks[button] for button in Button))
    payload = b"".join(_grid(recording, counts) for counts in grids)
    return header + zlib.compress(payload)


def decode(data: bytes) -> Recording:
    """The recording that ``data``, in the format of the file, keeps.

    Raises:
        ValueError: If ``data`` isn't a recording in this format.
    """
    try:
        magic, version, columns, rows, moves = _HEADER.unpack_from(data)
    except struct.error as error:
        raise ValueError("Not a heatmap recording: too short.") from error
    if magic != MAGIC or version != VERSION:
        raise ValueError("Not a heatmap recording of this version.")
    try:
        payload = zlib.decompress(data[_HEADER.size :])
    except zlib.error as error:
        raise ValueError(f"The recording's grids are damaged: {error}") from error
    cells = columns * rows
    grid_format = struct.Struct(f"<{cells}I")
    if len(payload) != grid_format.size * (1 + len(Button)):
        raise ValueError("The recording's grids are incomplete.")
    recording = Recording(columns, rows, moves)
    grids = [
        _cells(grid_format.unpack_from(payload, index * grid_format.size), columns)
        for index in range(1 + len(Button))
    ]
    recording.movement = grids[0]
    for button, grid in zip(Button, grids[1:], strict=True):
        recording.clicks[button] = grid
    return recording


def _grid(recording: Recording, counts: Counter[Cell]) -> bytes:
    """``counts`` as a count per cell, row by row."""
    values = [0] * (recording.columns * recording.rows)
    for (column, row), count in counts.items():
        values[row * recording.columns + column] = count
    return struct.pack(f"<{len(values)}I", *values)


def _cells(values: tuple[int, ...], columns: int) -> Counter[Cell]:
    return Counter(
        {
            (index % columns, index // columns): count
            for index, count in enumerate(values)
            if count
        }
    )


class _OldRecording(BaseModel):
    """How the first version of the tool kept a recording, as JSON."""

    columns: int = Field(gt=0)
    rows: int = Field(gt=0)
    moves: int = Field(ge=0)
    movement: list[tuple[int, int, int]]
    left_clicks: list[tuple[int, int, int]]
    right_clicks: list[tuple[int, int, int]]


def _counter(cells: list[tuple[int, int, int]]) -> Counter[Cell]:
    return Counter({(column, row): count for column, row, count in cells})
