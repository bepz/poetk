from collections.abc import Callable, Iterator
from importlib.metadata import entry_points
from pathlib import Path

import pytest
from poetk_runic_remnant import tool as runic_remnant_tool
from poetk_runic_remnant.book import SPACING, TILE_PIXELS, BookReader, Picture, Row
from poetk_runic_remnant.custom_values import (
    CustomValue,
    RunicRemnantConfig,
    currency_picture,
)
from poetk_runic_remnant.labels import Worth
from poetk_runic_remnant.tool import (
    BORDER,
    LABEL_LEFT,
    ROWS_LEFT,
    SCREEN_HEIGHT,
    RunicRemnant,
)
from PySide6.QtGui import QImage
from pytestqt.qtbot import QtBot

from poetk import PriceUnit, game_data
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

LEFT = ROWS_LEFT * SCREEN
"""Where the book's rows start on the tests' screen."""

TOP = 112
"""Where the first row is that ``book`` paints, below the book's title."""

READ_TIMEOUT_MS = 30_000
"""How long tests wait for the tool to find the book, which can be long on a
slow machine, like a CI runner."""


def screen(picture: Picture, ratio: float = 1) -> QImage:
    """``picture`` as Qt has it, for a screen that Windows scales by ``ratio``."""
    height, width, _colors = picture.shape
    image = QImage(picture.data, width, height, width * 3, QImage.Format.Format_BGR888)
    image = image.copy()
    image.setDevicePixelRatio(ratio)
    return image


@pytest.fixture
def book(paint: PaintBook, border: Callable[[int, int], Picture]) -> PaintBook:
    """Paints the open book where the game shows it, see `paint_book`."""

    def book(
        rows: list[tuple[str, ...]],
        *,
        top: int = TOP,
        left: float | None = None,
        height: int = SCREEN,
        with_border: bool = True,
    ) -> Picture:
        """A screen ``height`` high, with the book's ``rows``.

        Args:
            rows: The ids of the runes of each row, left to right.
            top: Where the first row is.
            left: Where the rows start, if not where the game shows them.
            height: How high the screen is, also how wide.
            with_border: Whether the top of the book's parchment shows, as it
                does while the book is open.
        """
        tile = round(TILE_PIXELS * height / SCREEN_HEIGHT)
        if left is None:
            left = ROWS_LEFT * height
        picture = paint(
            rows, tile=tile, left=round(left), top=top, size=(height, height)
        )
        if with_border:
            x, y, width, border_height = (round(value * height) for value in BORDER)
            picture[y : y + border_height, x : x + width] = border(width, border_height)
        return picture

    return book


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
    book: PaintBook,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[ToolTester[RunicRemnant]]:
    monkeypatch.setattr(runic_remnant_tool, "READ_SECONDS", 0.02)
    monkeypatch.setattr(runic_remnant_tool, "OPEN_READ_SECONDS", 0.02)
    monkeypatch.setattr(runic_remnant_tool, "CHECK_SECONDS", 0.01)
    tester = ToolTester(RunicRemnant, tmp_path, tool_id="runic-remnant", ninja=ninja)
    tester.screen = screen(book([], with_border=False))
    tester.show()
    tester.game_focused = True
    yield tester
    tester.stop()


@pytest.fixture
def reads(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Where `BookReader.read` looked for the rows, once for each read."""
    lefts: list[float] = []
    read = BookReader.read

    def counted_read(
        reader: BookReader, picture: Picture, scale: float, left: float
    ) -> list[Row]:
        lefts.append(left)
        return read(reader, picture, scale, left)

    monkeypatch.setattr(BookReader, "read", counted_read)
    return lefts


def wait_for_reads(qtbot: QtBot, reads: list[float], count: int) -> None:
    """Wait until the tool read the open book ``count`` more times."""
    done = len(reads) + count
    qtbot.waitUntil(lambda: len(reads) >= done, timeout=READ_TIMEOUT_MS)


def combination(runes: tuple[str, ...]) -> str:
    """The id of the combination of ``runes``."""
    runeshapes = game_data.runeshapes().values()
    return next(runeshape.id for runeshape in runeshapes if runeshape.runes == runes)


def custom_values(
    *values: tuple[tuple[str, ...], float, PriceUnit],
) -> RunicRemnantConfig:
    """Options with the player's custom ``values``: runes, amount and currency each."""
    return RunicRemnantConfig(
        custom_values=[
            CustomValue(
                combination=combination(runes), amount=amount, currency=currency
            )
            for runes, amount, currency in values
        ]
    )


def texts(tool: RunicRemnant) -> list[str]:
    return [label.text() for label in tool.layer.labels]


def wait_for_prices(qtbot: QtBot, tool: RunicRemnant, prices: list[str]) -> None:
    qtbot.waitUntil(lambda: texts(tool) == prices, timeout=READ_TIMEOUT_MS)


def test_runic_remnant_is_registered_as_poetk_tool() -> None:
    (entry_point,) = entry_points(group="poetk.tools", name="runic-remnant")

    assert entry_point.load() is RunicRemnant


def test_shows_what_the_rewards_of_the_combinations_are_worth(
    tester: ToolTester[RunicRemnant], book: PaintBook, qtbot: QtBot
) -> None:
    tester.screen = screen(book([ALCHEMY, RANDOM_CURRENCY, ARMOURERS_SCRAP]))
    tool = tester.start()

    wait_for_prices(qtbot, tool, ["1", "0.2"])


def test_shows_each_price_at_the_right_edge_of_the_book_beside_its_row(
    tester: ToolTester[RunicRemnant], book: PaintBook, qtbot: QtBot
) -> None:
    tester.screen = screen(book([ALCHEMY, RANDOM_CURRENCY, ARMOURERS_SCRAP]))
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["1", "0.2"])

    alchemy, scrap = tool.layer.labels

    edge = LEFT + LABEL_LEFT * SPACING * TILE
    assert alchemy.x() == scrap.x() == pytest.approx(edge, abs=4)
    middles = [label.geometry().center().y() for label in (alchemy, scrap)]
    rows = [TOP + TILE / 2, TOP + 2 * ROW_SPACING * TILE + TILE / 2]
    assert middles == pytest.approx(rows, abs=3)
    assert alchemy.height() == pytest.approx(SPACING * TILE, abs=2)


def test_prices_stay_where_they_are_while_the_book_doesnt_scroll(
    tester: ToolTester[RunicRemnant],
    book: PaintBook,
    qtbot: QtBot,
    reads: list[float],
) -> None:
    tester.screen = screen(book([ALCHEMY, ARMOURERS_SCRAP]))
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["1", "0.2"])
    places = [label.geometry() for label in tool.layer.labels]

    # Reads find the runes a pixel or so off now and then.
    tester.screen = screen(book([ALCHEMY, ARMOURERS_SCRAP], left=LEFT + 1, top=TOP + 1))
    wait_for_reads(qtbot, reads, 3)

    assert [label.geometry() for label in tool.layer.labels] == places


def test_follows_the_list_as_it_scrolls(
    tester: ToolTester[RunicRemnant], book: PaintBook, qtbot: QtBot
) -> None:
    tester.screen = screen(book([ALCHEMY, ARMOURERS_SCRAP]))
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["1", "0.2"])

    tester.screen = screen(book([ARMOURERS_SCRAP, EXALTED_ORBS]))

    wait_for_prices(qtbot, tool, ["0.2", "0.8"])
    scrap, _exalted = tool.layer.labels
    assert scrap.geometry().center().y() == pytest.approx(TOP + TILE / 2, abs=3)


def test_shows_no_price_for_a_row_scrolled_out_of_view(
    tester: ToolTester[RunicRemnant], book: PaintBook, qtbot: QtBot
) -> None:
    tester.screen = screen(book([ALCHEMY, ARMOURERS_SCRAP]))
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["1", "0.2"])

    tester.screen = screen(book([ARMOURERS_SCRAP, RANDOM_CURRENCY]))

    wait_for_prices(qtbot, tool, ["0.2"])


def test_reads_the_open_book_more_often(
    tester: ToolTester[RunicRemnant],
    book: PaintBook,
    qtbot: QtBot,
    reads: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(runic_remnant_tool, "READ_SECONDS", 1.0)
    tester.screen = screen(book([ALCHEMY]))
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["1"])

    # Once a second, 10 reads would take 10 seconds.
    qtbot.waitUntil(lambda: len(reads) >= 10, timeout=5_000)


def test_highlights_the_highest_price_and_dims_low_ones(
    tester: ToolTester[RunicRemnant], book: PaintBook, qtbot: QtBot
) -> None:
    rows = [ARMOURERS_SCRAP, ALCHEMY, EXALTED_ORBS]
    tester.screen = screen(book(rows))
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["0.2", "1", "0.8"])

    worths = [label.worth for label in tool.layer.labels]

    assert worths == [Worth.LOW, Worth.BEST, Worth.FAIR]


def test_shows_the_picture_of_the_currency_that_prices_are_in(
    tester: ToolTester[RunicRemnant],
    ninja: FakeNinja,
    book: PaintBook,
    qtbot: QtBot,
) -> None:
    ninja.set_prices(
        "Currency",
        NinjaItem("Orb of Alchemy", 2),
        NinjaItem("Armourer's Scrap", 0.001),
    )
    tester.screen = screen(book([ALCHEMY, ARMOURERS_SCRAP]))
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["2", "0.2"])

    currencies = [label.currency for label in tool.layer.labels]

    assert currencies == [
        currency_picture(PriceUnit.DIVINE),
        currency_picture(PriceUnit.EXALTED),
    ]


def test_shows_no_prices_once_the_book_closes(
    tester: ToolTester[RunicRemnant], book: PaintBook, qtbot: QtBot
) -> None:
    tester.screen = screen(book([ALCHEMY]))
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["1"])

    tester.screen = screen(book([], with_border=False))

    wait_for_prices(qtbot, tool, [])


def test_reads_no_runes_while_the_books_border_doesnt_show(
    tester: ToolTester[RunicRemnant],
    book: PaintBook,
    qtbot: QtBot,
    reads: list[float],
) -> None:
    tester.screen = screen(book([ALCHEMY], with_border=False))
    tool = tester.start()
    qtbot.wait(200)
    assert reads == []

    tester.screen = screen(book([ALCHEMY]))

    wait_for_prices(qtbot, tool, ["1"])


def test_shows_no_prices_where_the_border_shows_without_combinations(
    tester: ToolTester[RunicRemnant],
    book: PaintBook,
    qtbot: QtBot,
    reads: list[float],
) -> None:
    tester.screen = screen(book([]))
    tool = tester.start()

    wait_for_reads(qtbot, reads, 2)

    assert texts(tool) == []


def test_shows_no_prices_while_the_game_hasnt_focus(
    tester: ToolTester[RunicRemnant], book: PaintBook, qtbot: QtBot
) -> None:
    tester.screen = screen(book([ALCHEMY]))
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["1"])

    tester.game_focused = False
    qtbot.wait(100)

    assert texts(tool) == []


def test_loads_prices_only_once_it_sees_the_book(
    tester: ToolTester[RunicRemnant],
    ninja: FakeNinja,
    book: PaintBook,
    qtbot: QtBot,
) -> None:
    tool = tester.start()
    qtbot.wait(200)
    assert ninja.requests == []

    tester.screen = screen(book([ALCHEMY]))

    wait_for_prices(qtbot, tool, ["1"])
    assert ninja.loads == 1


def test_shows_prices_where_windows_scales_the_screen(
    tester: ToolTester[RunicRemnant], book: PaintBook, qtbot: QtBot
) -> None:
    tester.screen = screen(book([ALCHEMY], top=200, height=1200), ratio=1.5)
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["1"])

    (label,) = tool.layer.labels

    tile = TILE_PIXELS * 1200 / SCREEN_HEIGHT
    assert label.geometry().center().y() == pytest.approx((200 + tile / 2) / 1.5, abs=2)


def test_shows_no_price_for_rewards_poe_ninja_doesnt_price(
    tester: ToolTester[RunicRemnant], book: PaintBook, qtbot: QtBot
) -> None:
    tester.screen = screen(book([RANDOM_CURRENCY, ALCHEMY]))
    tool = tester.start()

    wait_for_prices(qtbot, tool, ["1"])


def test_loads_no_prices_for_combinations_without_items(
    tester: ToolTester[RunicRemnant],
    ninja: FakeNinja,
    book: PaintBook,
    qtbot: QtBot,
    reads: list[float],
) -> None:
    tester.screen = screen(book([RANDOM_CURRENCY]))
    tool = tester.start()

    # A read starts only once the one before was shown.
    wait_for_reads(qtbot, reads, 2)

    assert ninja.requests == []
    assert texts(tool) == []


def test_shows_your_custom_value_of_a_combination_that_poe_ninja_doesnt_price(
    tester: ToolTester[RunicRemnant],
    ninja: FakeNinja,
    book: PaintBook,
    qtbot: QtBot,
) -> None:
    tester.config = custom_values((RANDOM_CURRENCY, 3, PriceUnit.CHAOS))
    tester.screen = screen(book([RANDOM_CURRENCY]))
    tool = tester.start()

    wait_for_prices(qtbot, tool, ["3"])
    (label,) = tool.layer.labels
    assert label.currency == currency_picture(PriceUnit.CHAOS)
    # It's compared with poe.ninja's prices in divine orbs.
    qtbot.waitUntil(lambda: ninja.loads == 1)


def test_your_custom_value_shows_instead_of_poe_ninjas_price(
    tester: ToolTester[RunicRemnant], book: PaintBook, qtbot: QtBot
) -> None:
    tester.config = custom_values((ALCHEMY, 2, PriceUnit.DIVINE))
    tester.screen = screen(book([ALCHEMY, ARMOURERS_SCRAP]))
    tool = tester.start()

    wait_for_prices(qtbot, tool, ["2", "0.2"])
    currencies = [label.currency for label in tool.layer.labels]
    assert currencies == [
        currency_picture(PriceUnit.DIVINE),
        currency_picture(PriceUnit.EXALTED),
    ]


def test_compares_your_custom_values_with_poe_ninjas_prices_in_divine_orbs(
    tester: ToolTester[RunicRemnant], book: PaintBook, qtbot: QtBot
) -> None:
    # 3 exalted orbs at 0.004 divines each are worth more than the alchemy orb.
    tester.config = custom_values((RANDOM_CURRENCY, 3, PriceUnit.EXALTED))
    tester.screen = screen(book([RANDOM_CURRENCY, ALCHEMY]))
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["3", "1"])

    qtbot.waitUntil(
        lambda: [label.worth for label in tool.layer.labels] == [Worth.BEST, Worth.FAIR]
    )


def test_shows_your_custom_values_as_soon_as_you_change_them(
    tester: ToolTester[RunicRemnant], book: PaintBook, qtbot: QtBot
) -> None:
    tester.screen = screen(book([ALCHEMY]))
    tool = tester.start()
    wait_for_prices(qtbot, tool, ["1"])

    tester.config = custom_values((ALCHEMY, 5, PriceUnit.EXALTED))

    assert texts(tool) == ["5"]
