from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest
from poetk_runic_remnant.book import TILE_PIXELS, BookReader, Border, Picture, Row
from poetk_runic_remnant.tool import BORDER_PICTURE

from poetk import game_data

type PaintBook = Callable[..., Picture]
type ReadBook = Callable[..., list[Row]]

ALCHEMY = ("Adaptive", "Rebirth", "Prismatic")
RANDOM_CURRENCY = ("Adaptive", "Opulent", "Death", "Tempest", "Tidal")
ARMOURERS_SCRAP = ("Cold", "Stone")


@pytest.fixture(scope="module")
def reader() -> BookReader:
    pictures = game_data.runeshape_pictures()
    return BookReader(set(pictures.values()), game_data.runeshape_tile())


@pytest.fixture
def read_book(reader: BookReader) -> ReadBook:
    """Reads a book whose rows start at ``left``, where `paint` paints them."""

    def read_book(screen: Picture, scale: float, left: float = 40) -> list[Row]:
        return reader.read(screen, scale, left)

    return read_book


def runes(row: Row) -> tuple[str, ...]:
    """The ids of the runes of ``row``, with one id for runes that share a picture."""
    by_picture = {path: rune for rune, path in game_data.runeshape_pictures().items()}
    return tuple(by_picture[picture] for picture in row.pictures)


def test_reads_the_rows_top_to_bottom_with_their_runes_in_order(
    read_book: ReadBook, paint: PaintBook
) -> None:
    screen = paint([ALCHEMY, RANDOM_CURRENCY, ARMOURERS_SCRAP], tile=TILE_PIXELS)

    rows = read_book(screen, scale=1)

    assert [runes(row) for row in rows] == [ALCHEMY, RANDOM_CURRENCY, ARMOURERS_SCRAP]
    assert [row.top for row in rows] == pytest.approx([30, 125, 220], abs=2)


@pytest.mark.parametrize("scale", [1.0, 0.7, 0.37])
def test_says_where_the_first_rune_is_and_how_large_tiles_are(
    read_book: ReadBook, paint: PaintBook, scale: float
) -> None:
    tile = round(TILE_PIXELS * scale)
    screen = paint([RANDOM_CURRENCY], tile=tile, left=50, top=60)

    (row,) = read_book(screen, scale, left=50)

    assert runes(row) == RANDOM_CURRENCY
    assert (row.left, row.top, row.size) == pytest.approx((50, 60, tile), abs=2)


def test_reads_rows_of_a_single_rune(read_book: ReadBook, paint: PaintBook) -> None:
    screen = paint([("Cold",), ("Stone",)], tile=TILE_PIXELS)

    rows = read_book(screen, scale=1)

    assert [runes(row) for row in rows] == [("Cold",), ("Stone",)]
    assert rows[0].size == pytest.approx(TILE_PIXELS, abs=2)


def test_leaves_out_rows_with_a_rune_it_cant_see(
    read_book: ReadBook, paint: PaintBook
) -> None:
    screen = paint([ALCHEMY, RANDOM_CURRENCY], tile=TILE_PIXELS)
    screen[150:170, 150:190] = 0  # Over the second rune of the second row.

    rows = read_book(screen, scale=1)

    assert [runes(row) for row in rows] == [ALCHEMY]


def test_leaves_out_runes_that_arent_where_rows_start(
    read_book: ReadBook, paint: PaintBook
) -> None:
    screen = paint([ALCHEMY], tile=TILE_PIXELS)
    screen[400:600, 300:800] = paint([ARMOURERS_SCRAP], tile=TILE_PIXELS)[:200, :500]

    rows = read_book(screen, scale=1)

    assert [runes(row) for row in rows] == [ALCHEMY]


def test_finds_nothing_without_the_book(read_book: ReadBook, paint: PaintBook) -> None:
    assert read_book(paint([], tile=TILE_PIXELS), scale=1) == []


def test_finds_nothing_on_a_screen_smaller_than_a_rune(read_book: ReadBook) -> None:
    assert read_book(np.zeros((10, 10, 3), np.uint8), scale=1) == []


def test_reads_the_longest_rows_up_to_the_edge_of_the_screen(
    read_book: ReadBook, paint: PaintBook
) -> None:
    longest = ("Adaptive", "Arcane", "Tidal") * 3 + ("Cold",)
    screen = paint([longest], tile=TILE_PIXELS, left=20, size=(900, 200))[:, :800]

    (row,) = read_book(screen, scale=1, left=20)

    assert runes(row) == longest[:9]  # The tenth rune is off the screen.


def test_follows_rows_up_and_down_the_list(
    read_book: ReadBook, paint: PaintBook
) -> None:
    screen = paint([ALCHEMY, ARMOURERS_SCRAP], tile=TILE_PIXELS, top=300)

    rows = read_book(screen, scale=1)

    assert [runes(row) for row in rows] == [ALCHEMY, ARMOURERS_SCRAP]
    assert rows[0].top == pytest.approx(300, abs=2)


def test_finds_nothing_where_rows_dont_start(
    read_book: ReadBook, paint: PaintBook
) -> None:
    screen = paint([ALCHEMY, RANDOM_CURRENCY], tile=TILE_PIXELS)

    assert read_book(screen, scale=1, left=300) == []


def test_refuses_files_that_arent_pictures(tmp_path: Path) -> None:
    text = tmp_path / "Fire.png"
    text.write_text("Fire", encoding="utf-8")

    with pytest.raises(ValueError, match=r"Fire\.png isn't a picture\."):
        BookReader([text], game_data.runeshape_tile())


type PaintBorder = Callable[[int, int], Picture]


@pytest.fixture(scope="module")
def book_border() -> Border:
    return Border(BORDER_PICTURE)


@pytest.mark.parametrize("size", [(1058, 45), (529, 23), (353, 15)])
def test_border_shows_where_the_book_is_open(
    book_border: Border, border: PaintBorder, size: tuple[int, int]
) -> None:
    assert book_border.shows(border(*size))


def test_border_doesnt_show_on_the_game_behind_the_book(
    book_border: Border, paint: PaintBook
) -> None:
    game = paint([], tile=TILE_PIXELS, size=(1058, 45))

    assert not book_border.shows(game)


def test_border_doesnt_show_on_a_screen_of_one_colour(book_border: Border) -> None:
    assert not book_border.shows(np.full((45, 1058, 3), 90, np.uint8))


def test_border_doesnt_show_mirrored(book_border: Border, border: PaintBorder) -> None:
    assert not book_border.shows(border(1058, 45)[:, ::-1])
