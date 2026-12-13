from collections.abc import Sequence

import pytest
from poetk_economy.graph import (
    FALL_COLOR,
    RISE_COLOR,
    curve,
    graph_color,
    graph_points,
)
from poetk_economy.ninja import Price, PriceUnit
from poetk_economy.panel import PriceList
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QImage
from pytestqt.qtbot import QtBot


def price(name: str, history: Sequence[float | None]) -> Price:
    return Price(
        name, name, "Currency", "", 1.0, 100.0, 20.0, 1.0, None, tuple(history)
    )


def test_days_spread_over_the_width_and_values_over_the_height() -> None:
    points = graph_points([0, 50, 100], 30, 16)

    assert points == [(0, 16), (15, 8), (30, 0)]


def test_days_without_a_value_leave_the_left_of_the_graph_empty() -> None:
    points = graph_points([None, None, None, None, 0, 10, 40], 30, 16)

    assert [x for x, _y in points] == [20, 25, 30]


def test_equal_values_make_a_line_in_the_middle() -> None:
    assert graph_points([None, 0, 0], 30, 16) == [(15, 8), (30, 8)]


@pytest.mark.parametrize("history", [[], [0], [None, 5], [None, None]])
def test_fewer_than_two_values_make_no_graph(history: list[float | None]) -> None:
    assert graph_points(history, 30, 16) == []


@pytest.mark.parametrize(
    "points",
    [
        [(0.0, 16.0), (30.0, 0.0)],
        [(0.0, 16.0), (15.0, 15.0), (30.0, 0.0)],
        [(0.0, 0.0), (10.0, 16.0), (20.0, 0.0), (30.0, 8.0)],
    ],
)
def test_curve_goes_through_the_points(points: list[tuple[float, float]]) -> None:
    path = curve(points)

    ends = [path.elementAt(index) for index in range(0, path.elementCount(), 3)]
    assert [(end.x, end.y) for end in ends] == points


def test_curve_doesnt_overshoot_a_peak() -> None:
    path = curve([(0, 16), (15, 0), (30, 16)])

    highest = min(path.pointAtPercent(step / 100).y() for step in range(101))
    assert highest == pytest.approx(0, abs=0.01)
    assert path.contains(QPointF(15, 8))


@pytest.mark.parametrize(
    ("history", "color"),
    [
        ([None, 0, 25], RISE_COLOR),
        ([0, -40, -10, 5], RISE_COLOR),
        ([0, 10, -3, None], FALL_COLOR),
        ([None, 0, 0], RISE_COLOR),
        ([], RISE_COLOR),
    ],
)
def test_graph_is_red_when_the_price_fell(
    history: list[float | None], color: str
) -> None:
    assert graph_color(history) == color


def colored_pixels(image: QImage, color: str) -> int:
    """How many pixels of ``image`` have about ``color``."""
    wanted = QColor(color)
    return sum(
        1
        for x in range(image.width())
        for y in range(image.height())
        if _close(image.pixelColor(x, y), wanted)
    )


def _close(pixel: QColor, wanted: QColor) -> bool:
    return all(
        abs(a - b) < 40
        for a, b in [
            (pixel.red(), wanted.red()),
            (pixel.green(), wanted.green()),
            (pixel.blue(), wanted.blue()),
        ]
    )


def test_list_draws_a_graph_after_each_change(qtbot: QtBot) -> None:
    prices = PriceList()
    qtbot.addWidget(prices)
    prices.show_prices(
        [
            price("Orb of Alchemy", [None, 0, 3, 120]),
            price("Exalted Orb", [None, 0, -48, -73]),
            price("Divine Orb", [0]),
        ],
        favorites=set(),
        units={PriceUnit.ADAPTIVE},
    )
    prices.resize(prices.sizeHint())

    image = prices.grab().toImage()

    assert colored_pixels(image, RISE_COLOR) > 10
    assert colored_pixels(image, FALL_COLOR) > 10
