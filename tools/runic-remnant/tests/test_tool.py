from collections.abc import Callable, Iterator
from importlib.metadata import entry_points
from pathlib import Path

import pytest
from poetk_runic_remnant import tool as runic_remnant_tool
from poetk_runic_remnant.book import TILE_PIXELS, BookReader, Picture, Row
from poetk_runic_remnant.tool import SCREEN_HEIGHT, RunicRemnant
from PySide6.QtGui import QImage
from pytestqt.qtbot import QtBot

from poetk.testing import FakeNinja, NinjaItem, ToolTester

ALCHEMY = ("Adaptive", "Rebirth", "Prismatic")
RANDOM_CURRENCY = ("Adaptive", "Opulent", "Death", "Tempest", "Tidal")
ARMOURERS_SCRAP = ("Cold", "Stone")  # 2x Armourer's Scrap
EXALTED_ORBS = ("Adaptive", "Arcane", "Tidal")  # 2x Exalted Orb

type PaintBook = Callable[..., Picture]

ROW_SPACING = 95 / 67
"""How far apart the rows are that ``paint`` paints, in tiles."""

SCREEN = 800
"""How high the tests' screen is, see ``tests/screens.json``."""

TILE = round(TILE_PIXELS * SCREEN / SCREEN_HEIGHT)
"""How large the book shows runes on the tests' screen."""

READ_TIMEOUT_MS = 30_000
"""How long tests wait for the tool to find the book. That can take a read per
interface size, which is long on a slow machine, like a CI runner."""


def screen(picture: Picture, ratio: float = 1) -> QImage:
    """``picture`` as Qt has it, for a screen that Windows scales by ``ratio``."""
    height, width, _colors = picture.shape
    image = QImage(picture.data, width, height, width * 3, QImage.Format.Format_BGR888)
    image = image.copy()
    image.setDevicePixelRatio(ratio)
    return image


@pytest.fixture
def ninja() -> Iterator[FakeNinja]:
    with FakeNinja() as ninja:
        ninja.set_prices(
            "Currency",
            NinjaItem("Orb of Alchemy", 0.01),
            NinjaItem("Armourer's Scrap", 0.001),
            NinjaItem("Exalted Orb", 0.004),
        )
        yield ninja


@pytest.fixture
def tester(
    qapp: object,
    tmp_path: Path,
    ninja: FakeNinja,
    paint: PaintBook,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[ToolTester[RunicRemnant]]:
    monkeypatch.setattr(runic_remnant_tool, "READ_SECONDS", 0.02)
    monkeypatch.setattr(runic_remnant_tool, "CHECK_SECONDS", 0.01)
    tester = ToolTester(RunicRemnant, tmp_path, tool_id="runic-remnant", ninja=ninja)
    tester.screen = screen(paint([], tile=TILE))
    tester.show()
    tester.game_focused = True
    yield tester
    tester.stop()


def texts(tool: RunicRemnant) -> list[str]:
    return [label.text() for label in tool.layer.labels]


def wait_for_prices(qtbot: QtBot, tool: RunicRemnant, prices: list[str]) -> None:
    qtbot.waitUntil(lambda: texts(tool) == prices, timeout=READ_TIMEOUT_MS)


def test_runic_remnant_is_registered_as_poetk_tool() -> None:
    (entry_point,) = entry_points(group="poetk.tools", name="runic-remnant")

    assert entry_point.load() is RunicRemnant


def test_shows_what_the_rewards_of_the_combinations_are_worth(
    tester: ToolTester[RunicRemnant], paint: PaintBook, qtbot: QtBot
) -> None:
    tester.screen = screen(
        paint([ALCHEMY, RANDOM_CURRENCY, ARMOURERS_SCRAP], tile=TILE)
    )
    tool = tester.start()

    wait_for_prices(qtbot, tool, ["≈ 1 ex", "≈ 0.2 ex"])


def test_shows_each_price_right_of_the_book_beside_its_row(
    tester: ToolTester[RunicRemnant], paint: PaintBook, qtbot: QtBot
) -> None:
    tester.screen = screen(
        paint([ALCHEMY, RANDOM_CURRENCY, ARMOURERS_SCRAP], tile=TILE)
    )
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["≈ 1 ex", "≈ 0.2 ex"])

    alchemy, scrap = tool.layer.labels

    assert alchemy.x() > 40 + 12 * TILE
    middles = [label.geometry().center().y() for label in (alchemy, scrap)]
    rows = [30 + TILE / 2, 30 + 2 * ROW_SPACING * TILE + TILE / 2]
    assert middles == pytest.approx(rows, abs=3)


def test_follows_the_list_as_it_scrolls(
    tester: ToolTester[RunicRemnant], paint: PaintBook, qtbot: QtBot
) -> None:
    tester.screen = screen(paint([ALCHEMY, ARMOURERS_SCRAP], tile=TILE))
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["≈ 1 ex", "≈ 0.2 ex"])

    tester.screen = screen(paint([ARMOURERS_SCRAP, EXALTED_ORBS], tile=TILE))

    wait_for_prices(qtbot, tool, ["≈ 0.2 ex", "≈ 0.8 ex"])


def test_shows_no_prices_once_the_book_closes(
    tester: ToolTester[RunicRemnant], paint: PaintBook, qtbot: QtBot
) -> None:
    tester.screen = screen(paint([ALCHEMY], tile=TILE))
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["≈ 1 ex"])

    tester.screen = screen(paint([], tile=TILE))

    wait_for_prices(qtbot, tool, [])


def test_shows_no_prices_while_the_game_hasnt_focus(
    tester: ToolTester[RunicRemnant], paint: PaintBook, qtbot: QtBot
) -> None:
    tester.screen = screen(paint([ALCHEMY], tile=TILE))
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["≈ 1 ex"])

    tester.game_focused = False
    qtbot.wait(100)

    assert texts(tool) == []


def test_loads_prices_only_once_it_sees_the_book(
    tester: ToolTester[RunicRemnant],
    ninja: FakeNinja,
    paint: PaintBook,
    qtbot: QtBot,
) -> None:
    tool = tester.start()
    qtbot.wait(200)
    assert ninja.requests == []

    tester.screen = screen(paint([ALCHEMY], tile=TILE))

    wait_for_prices(qtbot, tool, ["≈ 1 ex"])
    assert ninja.loads == 1


def test_finds_the_book_in_a_smaller_interface(
    tester: ToolTester[RunicRemnant], paint: PaintBook, qtbot: QtBot
) -> None:
    small = round(TILE_PIXELS * 1600 / SCREEN_HEIGHT * 0.8)
    tester.screen = screen(paint([ALCHEMY], tile=small, size=(1600, 1600)), ratio=2)
    tool = tester.start()

    wait_for_prices(qtbot, tool, ["≈ 1 ex"])


def test_tries_other_sizes_while_it_finds_runes_but_no_combination(
    tester: ToolTester[RunicRemnant],
    paint: PaintBook,
    qtbot: QtBot,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # At 90 % of its size, the strip still finds the rows' first runes, but
    # the book's other runes aren't found.
    monkeypatch.setattr(runic_remnant_tool, "INTERFACE_SIZES", (0.9, 1.0))
    tester.screen = screen(paint([ALCHEMY], tile=TILE))
    tool = tester.start()

    wait_for_prices(qtbot, tool, ["≈ 1 ex"])


def test_shows_prices_where_windows_scales_the_screen(
    tester: ToolTester[RunicRemnant], paint: PaintBook, qtbot: QtBot
) -> None:
    tile = round(TILE_PIXELS * 1200 / SCREEN_HEIGHT)
    book = paint([ALCHEMY], tile=tile, left=60, top=45, size=(1200, 1200))
    tester.screen = screen(book, ratio=1.5)
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["≈ 1 ex"])

    (label,) = tool.layer.labels

    assert label.geometry().center().y() == pytest.approx((45 + tile / 2) / 1.5, abs=2)


def test_shows_no_price_for_rewards_poe_ninja_doesnt_price(
    tester: ToolTester[RunicRemnant], paint: PaintBook, qtbot: QtBot
) -> None:
    tester.screen = screen(paint([RANDOM_CURRENCY, ALCHEMY], tile=TILE))
    tool = tester.start()

    wait_for_prices(qtbot, tool, ["≈ 1 ex"])


def test_loads_no_prices_for_combinations_without_items(
    tester: ToolTester[RunicRemnant],
    ninja: FakeNinja,
    paint: PaintBook,
    qtbot: QtBot,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    finds: list[list[Row]] = []
    read = BookReader.read

    def counted_read(reader: BookReader, picture: Picture, scale: float) -> list[Row]:
        rows = read(reader, picture, scale)
        if rows:
            finds.append(rows)
        return rows

    monkeypatch.setattr(BookReader, "read", counted_read)
    tester.screen = screen(paint([RANDOM_CURRENCY], tile=TILE))
    tool = tester.start()

    # The strip, the book, and the book again: the tool has seen the book.
    qtbot.waitUntil(lambda: len(finds) >= 3, timeout=READ_TIMEOUT_MS)

    assert ninja.requests == []
    assert texts(tool) == []
