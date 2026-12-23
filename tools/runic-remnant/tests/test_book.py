from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest
from poetk_runic_remnant.book import TILE_PIXELS, BookReader, Picture, Row

from poetk import game_data

type PaintBook = Callable[..., Picture]

ALCHEMY = ("Adaptive", "Rebirth", "Prismatic")
RANDOM_CURRENCY = ("Adaptive", "Opulent", "Death", "Tempest", "Tidal")
ARMOURERS_SCRAP = ("Cold", "Stone")


@pytest.fixture(scope="module")
def reader() -> BookReader:
    pictures = game_data.runeshape_pictures()
    return BookReader(set(pictures.values()), game_data.runeshape_tile())


def runes(row: Row) -> tuple[str, ...]:
    """The ids of the runes of ``row``, with one id for runes that share a picture."""
    by_picture = {path: rune for rune, path in game_data.runeshape_pictures().items()}
    return tuple(by_picture[picture] for picture in row.pictures)


def test_reads_the_rows_top_to_bottom_with_their_runes_in_order(
    reader: BookReader, paint: PaintBook
) -> None:
    screen = paint([ALCHEMY, RANDOM_CURRENCY, ARMOURERS_SCRAP], tile=TILE_PIXELS)

    rows = reader.read(screen, scale=1)

    assert [runes(row) for row in rows] == [ALCHEMY, RANDOM_CURRENCY, ARMOURERS_SCRAP]
    assert [row.top for row in rows] == pytest.approx([30, 125, 220], abs=2)


@pytest.mark.parametrize("scale", [1.0, 0.7, 0.37])
def test_says_where_the_first_rune_is_and_how_large_tiles_are(
    reader: BookReader, paint: PaintBook, scale: float
) -> None:
    tile = round(TILE_PIXELS * scale)
    screen = paint([RANDOM_CURRENCY], tile=tile, left=50, top=60)

    (row,) = reader.read(screen, scale)

    assert runes(row) == RANDOM_CURRENCY
    assert (row.left, row.top, row.size) == pytest.approx((50, 60, tile), abs=2)


def test_reads_rows_of_a_single_rune(reader: BookReader, paint: PaintBook) -> None:
    screen = paint([("Cold",), ("Stone",)], tile=TILE_PIXELS)

    rows = reader.read(screen, scale=1)

    assert [runes(row) for row in rows] == [("Cold",), ("Stone",)]
    assert rows[0].size == pytest.approx(TILE_PIXELS, abs=2)


def test_leaves_out_rows_with_a_rune_it_cant_see(
    reader: BookReader, paint: PaintBook
) -> None:
    screen = paint([ALCHEMY, RANDOM_CURRENCY], tile=TILE_PIXELS)
    screen[150:170, 150:190] = 0  # Over the second rune of the second row.

    rows = reader.read(screen, scale=1)

    assert [runes(row) for row in rows] == [ALCHEMY]


def test_leaves_out_runes_that_arent_where_rows_start(
    reader: BookReader, paint: PaintBook
) -> None:
    screen = paint([ALCHEMY], tile=TILE_PIXELS)
    screen[400:600, 300:800] = paint([ARMOURERS_SCRAP], tile=TILE_PIXELS)[:200, :500]

    rows = reader.read(screen, scale=1)

    assert [runes(row) for row in rows] == [ALCHEMY]


def test_finds_nothing_without_the_book(reader: BookReader, paint: PaintBook) -> None:
    assert reader.read(paint([], tile=TILE_PIXELS), scale=1) == []


def test_finds_nothing_on_a_screen_smaller_than_a_rune(reader: BookReader) -> None:
    assert reader.read(np.zeros((10, 10, 3), np.uint8), scale=1) == []


def test_refuses_files_that_arent_pictures(tmp_path: Path) -> None:
    text = tmp_path / "Fire.png"
    text.write_text("Fire", encoding="utf-8")

    with pytest.raises(ValueError, match=r"Fire\.png isn't a picture\."):
        BookReader([text], game_data.runeshape_tile())
