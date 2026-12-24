"""Books of runeshape combinations, painted from the game's pictures of runes."""

from collections.abc import Callable, Sequence

import cv2
import numpy as np
import pytest
from poetk_runic_remnant.book import SPACING, Picture
from poetk_runic_remnant.tool import BORDER_PICTURE

from poetk import game_data

ROW_SPACING = 95 / 67
"""How far apart the book's rows are, in tiles."""


def _picture(path: object) -> Picture:
    picture = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    assert picture is not None
    return picture


def paint_book(
    rows: Sequence[Sequence[str]],
    *,
    tile: int,
    left: int = 40,
    top: int = 30,
    size: tuple[int, int] = (800, 800),
) -> Picture:
    """A screen of ``size`` (width, height) with the book's ``rows`` of runes.

    Args:
        rows: The ids of the runes of each row, left to right.
        tile: How large the tiles are, in pixels.
        left: Where the rows start.
        top: Where the first row is.
        size: How large the screen is.
    """
    width, height = size
    noise = np.random.default_rng(seed=7).integers(90, 150, (height, width, 3))
    screen = cv2.GaussianBlur(noise.astype(np.uint8), (5, 5), 0)
    background = _picture(game_data.runeshape_tile())
    pictures = game_data.runeshape_pictures()
    for number, runes in enumerate(rows):
        y = round(top + number * ROW_SPACING * tile)
        for column, rune in enumerate(runes):
            glyph = _picture(pictures[rune])
            opacity = glyph[:, :, 3:] / 255
            pixels = glyph[:, :, :3] * opacity + background[:, :, :3] * (1 - opacity)
            on_tile = cv2.resize(pixels.astype(np.uint8), (tile, tile))
            x = round(left + column * SPACING * tile)
            screen[y : y + tile, x : x + tile] = on_tile
    return screen


@pytest.fixture
def paint() -> Callable[..., Picture]:
    """Paints a book, see `paint_book`."""
    return paint_book


def border_on_screen(width: int, height: int) -> Picture:
    """The top of the book's parchment, as large as a screen shows it."""
    grey = cv2.imread(str(BORDER_PICTURE), cv2.IMREAD_GRAYSCALE)
    assert grey is not None
    resized = cv2.resize(grey, (width, height), interpolation=cv2.INTER_LINEAR)
    return cv2.cvtColor(resized, cv2.COLOR_GRAY2BGR)


@pytest.fixture
def border() -> Callable[[int, int], Picture]:
    """Paints the top of the book's parchment, see `border_on_screen`."""
    return border_on_screen
