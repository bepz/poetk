"""Reading the book of runeshape combinations from a picture of the screen.

The book shows each combination as a row of runes, each on a tile, left to
right. They are found by comparing the picture with the game's own pictures
of the runes, so the text in the book doesn't matter, nor its language.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace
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

SLACK = 2
"""How many pixels a rune may be from where `BookReader.read_at` expects it,
as large as runes are compared: the size that `BookReader.read` measured isn't
exact to the pixel."""

MOST_RUNES = 10
"""How many runes the longest combinations have."""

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
        self._sized: dict[int, list[tuple[Path, Picture]]] = {}
        self._units: dict[int, np.ndarray] = {}

    def read(self, screen: Picture, scale: float) -> list[Row]:
        """The combinations in ``screen``, top to bottom.

        Rows whose runes aren't all found, like one cut off at the edge of
        the list, aren't there.

        Args:
            screen: The part of the screen that the book is on.
            scale: How much larger the book shows runes than `TILE_PIXELS`.
        """
        small, shrink = _shrunk(screen, scale)
        size = round(TILE_PIXELS * scale * shrink)
        matches = _best(self._find(small, size), distance=size / 2)
        rows = [_row(group, size) for group in _rows(matches, size)]
        return [_grown(row, shrink) for row in _aligned(rows)]

    def read_at(self, screen: Picture, scale: float, left: float) -> list[Row]:
        """The combinations in ``screen``, for a book whose rows start at ``left``.

        Like `read`, but much faster, for a book that `read` found: it looks
        for the rows' first runes only around ``left``, and compares the tiles
        right of them with the runes only where the tiles are.

        Args:
            screen: The part of the screen that the book is on.
            scale: How much larger the book shows runes than `TILE_PIXELS`.
            left: Where the rows' first runes are, in the pixels of ``screen``.
        """
        small, shrink = _shrunk(screen, scale)
        tile = TILE_PIXELS * scale * shrink
        size = round(tile)
        inset = round(size * FRAME)
        start = max(0, round(left * shrink) + inset - SLACK)
        column = small[:, start : start + size - 2 * inset + 2 * SLACK]
        firsts = _best(self._find(column, size), distance=size / 2)
        rows = [
            _row(self._follow(small, replace(first, x=first.x + start), tile), size)
            for first in sorted(firsts, key=lambda match: match.y)
        ]
        return [_grown(row, shrink) for row in rows if row.pictures]

    def _follow(self, screen: Picture, first: _Match, tile: float) -> list[_Match]:
        """The runes of the row that starts with ``first``, for tiles of ``tile``.

        It looks where each tile would be, as far as the longest combinations
        go, also after one that shows no rune: then the row is incomplete.
        """
        matches = [first]
        found_at = 0
        """The tile of the last rune found, from where the next tile is."""
        for number in range(1, MOST_RUNES):
            x = round(matches[-1].x + (number - found_at) * SPACING * tile)
            match = self._rune_at(screen, x, matches[-1].y, round(tile))
            if match is not None:
                matches.append(match)
                found_at = number
        return matches

    def _find(self, screen: Picture, size: int) -> list[_Match]:
        """Where each rune is like a part of ``screen``, for tiles of ``size``."""
        inset = round(size * FRAME)
        matches: list[_Match] = []
        for picture, middle in self._middles(size):
            if screen.shape[0] < middle.shape[0] or screen.shape[1] < middle.shape[1]:
                return []
            scores = cv2.matchTemplate(screen, middle, cv2.TM_CCOEFF_NORMED)
            ys, xs = np.nonzero(scores >= THRESHOLD)
            matches += [
                _Match(float(scores[y, x]), int(x) - inset, int(y) - inset, picture)
                for y, x in zip(ys, xs, strict=True)
            ]
        return matches

    def _rune_at(self, screen: Picture, x: int, y: int, size: int) -> _Match | None:
        """The rune most like the tile of ``size`` at about ``x``, ``y``, if any.

        It compares the tile with all runes at once, which is much faster than
        a `cv2.matchTemplate` per rune for an area this small.
        """
        inset = round(size * FRAME)
        middle = size - 2 * inset
        left, top = max(0, x + inset - SLACK), max(0, y + inset - SLACK)
        area = screen[top : top + middle + 2 * SLACK, left : left + middle + 2 * SLACK]
        if area.shape[0] < middle or area.shape[1] < middle:
            return None  # The tile is cut off at the edge of the screen.
        windows = np.lib.stride_tricks.sliding_window_view(area, (middle, middle, 3))
        across = windows.shape[1]
        scores = _likeness(windows.reshape(-1, middle, middle, 3), self._unit(size))
        position, rune = np.unravel_index(np.argmax(scores), scores.shape)
        score = float(scores[position, rune])
        if score < THRESHOLD:
            return None
        dy, dx = divmod(int(position), across)
        pictures = [picture for picture, _middle in self._middles(size)]
        return _Match(score, left + dx - inset, top + dy - inset, pictures[rune])

    def _middles(self, size: int) -> list[tuple[Path, Picture]]:
        """The runes on tiles of ``size``, without the frames that aren't compared."""
        if size not in self._sized:
            inset = round(size * FRAME)
            self._sized[size] = [
                (
                    picture,
                    cv2.resize(rune, (size, size), interpolation=cv2.INTER_AREA)[
                        inset : size - inset, inset : size - inset
                    ],
                )
                for picture, rune in self._runes.items()
            ]
        return self._sized[size]

    def _unit(self, size: int) -> np.ndarray:
        """The runes of `_middles`, each a row of `_centered` pixels of length 1."""
        if size not in self._units:
            runes = _centered(np.stack([rune for _p, rune in self._middles(size)]))
            self._units[size] = runes / np.linalg.norm(runes, axis=1, keepdims=True)
        return self._units[size]


def _centered(pictures: np.ndarray) -> np.ndarray:
    """Each of ``pictures`` as a row, less the mean of each of its colours."""
    pictures = pictures.astype(np.float32)
    pictures -= pictures.mean(axis=(1, 2), keepdims=True)
    return pictures.reshape(len(pictures), -1)


def _likeness(windows: np.ndarray, runes: np.ndarray) -> np.ndarray:
    """How alike each of ``windows`` is to each of ``runes``, from -1 to 1.

    It's the score of `cv2.TM_CCOEFF_NORMED`, so `THRESHOLD` applies.

    Args:
        windows: Parts of the screen, as large as the runes.
        runes: The runes, see `BookReader._unit`.
    """
    centered = _centered(windows)
    lengths = np.linalg.norm(centered, axis=1, keepdims=True)
    return centered @ runes.T / np.maximum(lengths, 1e-6)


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


def _shrunk(screen: Picture, scale: float) -> tuple[Picture, float]:
    """``screen`` as small as runes are compared at, and how much smaller it is.

    Args:
        screen: A picture where tiles are `TILE_PIXELS` times ``scale`` large.
        scale: How much larger tiles are than `TILE_PIXELS`.
    """
    shrink = min(1.0, WORKING_PIXELS / (TILE_PIXELS * scale))
    small = cv2.resize(screen, None, fx=shrink, fy=shrink, interpolation=cv2.INTER_AREA)
    return small, shrink


def _grown(row: Row, shrink: float) -> Row:
    """``row``, found in a picture shrunk by ``shrink``, in the original's pixels."""
    return Row(
        pictures=row.pictures,
        left=row.left / shrink,
        top=row.top / shrink,
        size=row.size / shrink,
    )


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
