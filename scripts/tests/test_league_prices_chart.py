from collections.abc import Sequence

import pytest
from league_prices.chart import (
    MIN_DAYS,
    ChartLine,
    PriceChart,
    day_ticks,
    linear_ticks,
    logarithmic_ticks,
)
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

BLUE = "#338ced"
ORANGE = "#e76624"


def line(
    name: str, points: Sequence[tuple[int, float]], color: str = BLUE
) -> ChartLine:
    return ChartLine(name, color, (), points)


HUNDRED_DAYS = line("Hundred", [(day, float(day)) for day in range(1, 101)])


@pytest.fixture
def chart(qtbot: QtBot) -> PriceChart:
    """A chart on the screen, with a line of a hundred days."""
    chart = PriceChart()
    qtbot.addWidget(chart)
    chart.resize(600, 400)
    chart.show_lines([HUNDRED_DAYS], unit="ex", logarithmic=False)
    chart.show()
    qtbot.waitExposed(chart)
    return chart


def scroll(chart: PriceChart, x: float, steps: int) -> None:
    """Turn the mouse wheel ``steps`` up, with the mouse at ``x``."""
    at = QPointF(x, chart.plot.center().y())
    event = QWheelEvent(
        at,
        chart.mapToGlobal(at),
        QPoint(),
        QPoint(0, 120 * steps),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(chart, event)


def point(chart: PriceChart, day: float) -> QPoint:
    return QPoint(round(chart.x_of(day)), round(chart.plot.center().y()))


def colors(chart: PriceChart) -> set[str]:
    """Every color that the chart shows."""
    image: QImage = chart.grab().toImage()
    return {
        QColor(image.pixel(x, y)).name()
        for x in range(image.width())
        for y in range(image.height())
    }


def test_linear_ticks_are_round() -> None:
    assert linear_ticks(3, 97, 5) == [20, 40, 60, 80]
    assert linear_ticks(0, 1, 5) == pytest.approx([0, 0.2, 0.4, 0.6, 0.8, 1])
    assert linear_ticks(7, 7, 5) == [7]


def test_logarithmic_ticks_are_powers_of_ten_or_between() -> None:
    assert logarithmic_ticks(1, 100, 8) == [1, 2, 5, 10, 20, 50, 100]
    assert logarithmic_ticks(1, 1000, 5) == [1, 10, 100, 1000]
    assert logarithmic_ticks(1, 10**6, 4) == [1, 100, 10_000, 1_000_000]
    assert logarithmic_ticks(21, 29, 4) == linear_ticks(21, 29, 4)


def test_day_ticks_are_whole_days_and_the_first() -> None:
    assert day_ticks(1, 100, 5) == [1, 20, 40, 60, 80, 100]
    assert day_ticks(30.5, 100, 5) == [40, 60, 80, 100]
    assert day_ticks(1, 4, 8) == [1, 2, 3, 4]


def test_shows_all_days_at_first(chart: PriceChart) -> None:
    assert chart.days == (1, 100)
    assert chart.price_range == (1, 100)


def test_the_wheel_zooms_around_the_mouse(chart: PriceChart) -> None:
    x = chart.x_of(40)

    scroll(chart, x, 3)

    first, last = chart.days
    assert last - first == pytest.approx(99 / 1.25**3)
    assert chart.day_at(x) == pytest.approx(40)
    scroll(chart, x, -10)
    assert chart.days == (1, 100)


def test_zooming_in_stops_at_a_few_days(chart: PriceChart) -> None:
    scroll(chart, chart.x_of(50), 100)

    first, last = chart.days
    assert last - first == pytest.approx(MIN_DAYS)


def test_prices_fit_the_days_shown(chart: PriceChart) -> None:
    chart.days = (20, 40)

    assert chart.price_range == (20, 40)


def test_dragging_moves_the_days_up_to_the_ends(chart: PriceChart) -> None:
    chart.days = (20, 40)
    start, end = point(chart, 35), point(chart, 25)

    QTest.mousePress(chart, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(chart, end)
    first, last = chart.days
    assert first == pytest.approx(30, abs=0.1)
    assert last == pytest.approx(50, abs=0.1)
    QTest.mouseMove(chart, start + QPoint(10_000, 0))
    assert chart.days == (1, 21)
    QTest.mouseRelease(chart, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(chart, end)
    assert chart.days == (1, 21)


def test_other_mouse_buttons_dont_move_the_days(chart: PriceChart) -> None:
    chart.days = (20, 40)

    QTest.mousePress(chart, Qt.MouseButton.RightButton, pos=point(chart, 35))
    QTest.mouseMove(chart, point(chart, 25))

    assert chart.days == (20, 40)


def test_a_double_click_shows_all_days(chart: PriceChart) -> None:
    chart.days = (20, 40)

    QTest.mouseDClick(chart, Qt.MouseButton.LeftButton, pos=point(chart, 30))

    assert chart.days == (1, 100)


def test_keeps_the_zoom_when_the_lines_change(chart: PriceChart) -> None:
    chart.days = (20, 40)

    chart.show_lines([HUNDRED_DAYS, HUNDRED_DAYS], unit="ex", logarithmic=True)

    assert chart.days == (20, 40)


def test_lists_the_prices_of_the_day_under_the_mouse(chart: PriceChart) -> None:
    cheap = line("Cheap", [(1, 1), (50, 2)])
    chart.show_lines([cheap, HUNDRED_DAYS], unit="ex", logarithmic=False)

    QTest.mouseMove(chart, point(chart, 50))

    assert chart.day_under_mouse == 50
    assert chart.prices_on(50) == [(HUNDRED_DAYS, 50), (cheap, 2)]
    assert chart.prices_on(51) == [(HUNDRED_DAYS, 51)]
    QApplication.sendEvent(chart, QEvent(QEvent.Type.Leave))
    assert chart.day_under_mouse is None


def test_lists_no_prices_next_to_the_plot(chart: PriceChart) -> None:
    QTest.mouseMove(chart, QPoint(5, 200))

    assert chart.day_under_mouse is None


@pytest.mark.parametrize("logarithmic", [False, True])
@pytest.mark.parametrize("day", [2, 50, 99])
@pytest.mark.parametrize("count", [1, 40])
def test_draws_the_lines_and_the_prices_under_the_mouse(
    chart: PriceChart, logarithmic: bool, day: int, count: int
) -> None:
    others = [line("Other", [(1, 5), (100, 50)], ORANGE)] * count
    chart.show_lines([HUNDRED_DAYS, *others], unit="ex", logarithmic=logarithmic)
    without_mouse = chart.grab().toImage()

    QTest.mouseMove(chart, point(chart, day))

    assert {BLUE, ORANGE} <= colors(chart)
    assert chart.grab().toImage() != without_mouse


def test_draws_a_single_price_as_a_dot(chart: PriceChart) -> None:
    chart.show_lines([line("One", [(2, 5)], ORANGE)], unit="ex", logarithmic=False)

    assert ORANGE in colors(chart)


def test_without_prices_it_has_no_range(chart: PriceChart) -> None:
    chart.show_lines([line("None", [])], unit="ex", logarithmic=False)

    QTest.mouseMove(chart, point(chart, 2))

    assert chart.lines == []
    assert chart.price_range is None
    assert BLUE not in colors(chart)


def test_can_shrink_below_its_preferred_size(chart: PriceChart) -> None:
    assert chart.minimumSizeHint().width() < chart.sizeHint().width()
