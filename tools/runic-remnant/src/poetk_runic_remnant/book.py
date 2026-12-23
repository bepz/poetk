"""Reading the book of runeshape combinations from a picture of the screen.

The book shows each combination as a row of runes, each on a tile, left to
right. They are found by comparing the picture with the game's own pictures
of the runes, so the text in the book doesn't matter, nor its language.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

import cv2
import numpy as np

type Picture = np.ndarray
"""A picture as OpenCV has it: rows of pixels, each blue, green and red."""

TILE_PIXELS = 67
"""How large the game's pictures of runes are: as large as the book shows
them on a screen 2160 pixels high, at the largest size of the interface."""

FRAME = 0.15
"""The part of a tile at each edge that is its frame, which isn't compared:
the book frames some tiles in another colour."""

SPACING = 81 / TILE_PIXELS
"""How far apart the tiles of a row are, in tiles."""

WORKING_PIXELS = 40
"""How large tiles are while comparing: smaller is faster, and this is still
large enough to tell all runes apart, also on highlighted tiles."""

THRESHOLD = 0.67
"""How alike a part of the screen and a rune must be to count as the rune,
from 0 to 1. At `WORKING_PIXELS`, runes in the book are above 0.78, other
parts of the screen below 0.56."""


@dataclass(frozen=True)
class Row:
    """A combination in the book: its runes, and where its first one is."""

    pictures: tuple[Path, ...]
    """The pictures of its runes, left to right. Runes can share one."""
    left: float
    top: float
    size: float
    """How large each tile is, as far as the runes are apart. Like `left`
    and `top`, in the picture's pixels."""


@dataclass(frozen=True)
class _Match:
    score: float
    x: int
    y: int
    picture: Path


class BookReader:
    """Finds the combinations that the book shows in pictures of the screen."""

    def __init__(self, pictures: Iterable[Path], tile: Path) -> None:
        """Know the runes by their ``pictures``, which show on ``tile``.

        Args:
            pictures: PNG files of the runes, with a transparent background.
            tile: PNG file of the tile that the book shows each rune on.

        Raises:
            ValueError: If a file isn't a picture.
        """
        background = _read(tile)
        self._runes = {path: _on_tile(_read(path), background) for path in pictures}

    def read(self, screen: Picture, scale: float) -> list[Row]:
        """The combinations in ``screen``, top to bottom.

        Rows whose runes aren't all found, like one cut off at the edge of
        the list, aren't there.

        Args:
            screen: The part of the screen that the book is on.
            scale: How much larger the book shows runes than `TILE_PIXELS`.
        """
        tile = TILE_PIXELS * scale
        shrink = min(1.0, WORKING_PIXELS / tile)
        small = cv2.resize(
            screen, None, fx=shrink, fy=shrink, interpolation=cv2.INTER_AREA
        )
        size = round(tile * shrink)
        matches = _best(self._find(small, size), distance=size / 2)
        rows = [_row(group, size) for group in _rows(matches, size)]
        return [
            Row(
                pictures=row.pictures,
                left=row.left / shrink,
                top=row.top / shrink,
                size=row.size / shrink,
            )
            for row in _aligned(rows)
        ]

    def _find(self, screen: Picture, size: int) -> list[_Match]:
        """Where each rune is like a part of ``screen``, for tiles of ``size``."""
        inset = round(size * FRAME)
        matches: list[_Match] = []
        for picture, rune in self._runes.items():
            resized = cv2.resize(rune, (size, size), interpolation=cv2.INTER_AREA)
            middle = resized[inset : size - inset, inset : size - inset]
            if screen.shape[0] < middle.shape[0] or screen.shape[1] < middle.shape[1]:
                return []
            scores = cv2.matchTemplate(screen, middle, cv2.TM_CCOEFF_NORMED)
            ys, xs = np.nonzero(scores >= THRESHOLD)
            matches += [
                _Match(float(scores[y, x]), int(x) - inset, int(y) - inset, picture)
                for y, x in zip(ys, xs, strict=True)
            ]
        return matches


def _read(path: Path) -> Picture:
    """The PNG file at ``path``, with its transparency.

    Raises:
        ValueError: If it isn't a picture.
    """
    # cv2.imread can't read paths with letters outside the system's code page.
    picture = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    if picture is None:
        raise ValueError(f"{path} isn't a picture.")
    return picture


def _on_tile(rune: Picture, tile: Picture) -> Picture:
    """``rune`` on ``tile``, as the book shows it."""
    opacity = rune[:, :, 3:] / 255
    pixels = rune[:, :, :3] * opacity + tile[:, :, :3] * (1 - opacity)
    return pixels.astype(np.uint8)


def _best(matches: list[_Match], distance: float) -> list[_Match]:
    """The best of ``matches`` that are at least ``distance`` apart.

    A rune is alike the screen around where it shows too, and other runes
    can be a bit alike it.
    """
    kept: list[_Match] = []
    for match in sorted(matches, key=lambda match: match.score, reverse=True):
        if all(
            abs(match.x - other.x) >= distance or abs(match.y - other.y) >= distance
            for other in kept
        ):
            kept.append(match)
    return kept


def _rows(matches: list[_Match], size: int) -> list[list[_Match]]:
    """``matches`` grouped by the row they are in, top to bottom, left to right."""
    rows: list[list[_Match]] = []
    for match in sorted(matches, key=lambda match: match.y):
        if rows and match.y - rows[-1][0].y < size / 2:
            rows[-1].append(match)
        else:
            rows.append([match])
    return [sorted(row, key=lambda match: match.x) for row in rows]


def _row(matches: list[_Match], size: int) -> Row:
    """The row of ``matches``, with the size of its tiles as they are apart.

    That size is more exact than ``size``, which the runes were compared at.
    """
    first, last = matches[0], matches[-1]
    pictures = tuple(match.picture for match in matches)
    if any(
        abs(right.x - left.x - SPACING * size) > size / 4
        for left, right in pairwise(matches)
    ):
        pictures = ()  # A rune between them is missing.
    measured = size
    if len(matches) > 1:
        measured = (last.x - first.x) / (len(matches) - 1) / SPACING
    return Row(pictures=pictures, left=first.x, top=first.y, size=measured)


def _aligned(rows: list[Row]) -> list[Row]:
    """The complete ``rows`` that start where the book's rows start."""
    if not rows:
        return []
    start = min(row.left for row in rows)
    return [row for row in rows if row.pictures and row.left - start < row.size / 2]
