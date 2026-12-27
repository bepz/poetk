"""A line chart of prices over the days of leagues, which the user can zoom."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import override

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QPolygonF,
    QWheelEvent,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from poetk import format_amount, theme

CHART_SIZE = QSize(640, 380)
"""How large the chart is, until the user resizes the window."""

MIN_CHART_SIZE = QSize(280, 180)

MIN_DAYS = 3
"""How many days show at least, however far the user zooms in."""

ZOOM_STEP = 1.25
"""How much one step of the mouse wheel zooms."""

LINE_WIDTH = 2.0

HINT = "Scroll to zoom, drag to move, and double-click to see all days."

_WHEEL_STEP = 120
"""What Qt counts for one step of the mouse wheel."""

_LEFT, _TOP, _RIGHT, _BOTTOM = 58, 24, 14, 38
"""The space around the plot, for the labels of its axes."""

_MARGIN = 8
_SWATCH_WIDTH = 18
_DOT_RADIUS = 3.5
_GRID_ALPHA = 45

type Range = tuple[float, float]


@dataclass(frozen=True)
class ChartLine:
    """A line of the chart: the price of an item in a league."""

    name: str
    color: str
    dashes: tuple[float, ...]
    """The lengths of its dashes and the gaps after them, in line widths.
    Empty for a solid line."""
    points: Sequence[tuple[int, float]]
    """The days and the prices, in order. The league's first day is 1."""

    @property
    def pen(self) -> QPen:
        """Draws the line."""
        pen = QPen(QColor(self.color), LINE_WIDTH)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        if self.dashes:
            pen.setDashPattern(self.dashes)
        return pen


def linear_ticks(low: float, high: float, count: int) -> list[float]:
    """Round values from ``low`` to ``high``, about ``count`` of them."""
    if high <= low:
        return [low]
    rough = (high - low) / count
    power = 10 ** math.floor(math.log10(rough))
    step = next(n * power for n in (1, 2, 5, 10) if n * power >= rough * 0.999)
    first, last = math.ceil(low / step), math.floor(high / step)
    return [number * step for number in range(first, last + 1)]


def logarithmic_ticks(low: float, high: float, count: int) -> list[float]:
    """Values from ``low`` to ``high`` for a logarithmic axis, at most ``count``.

    They are 1, 2 and 5 times powers of ten, or only powers of ten if those are
    too many. A range that is too small for them gets `linear_ticks`.
    """
    powers = range(math.floor(math.log10(low)), math.ceil(math.log10(high)) + 1)
    for factors in ((1, 2, 5), (1,)):
        ticks = [n * 10.0**power for power in powers for n in factors]
        ticks = [tick for tick in ticks if low <= tick <= high]
        if len(ticks) <= count:
            break
    if len(ticks) < 2:
        return linear_ticks(low, high, count)
    return ticks[:: math.ceil(len(ticks) / count)]


def day_ticks(first: float, last: float, count: int) -> list[int]:
    """Round days from ``first`` to ``last``, about ``count``, and day 1 if shown."""
    days = {int(day) for day in linear_ticks(first, last, count) if day == int(day)}
    return sorted(days | {1} if first <= 1 else days)


class PriceChart(QWidget):
    """Prices over the days of leagues, all starting at their first day.

    The mouse wheel zooms the days, dragging moves them, and a double click
    shows all again. The prices always fill the height. Under the mouse, the
    chart lists the prices of the day.
    """

    def __init__(self) -> None:
        """Create a chart without lines."""
        super().__init__()
        self._lines: Sequence[ChartLine] = ()
        self._unit = ""
        self._logarithmic = False
        self._zoomed: Range | None = None
        self._dragged_from: tuple[float, Range] | None = None
        self._mouse: QPointF | None = None
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        theme.follow(self, self._follow_theme)

    def show_lines(
        self, lines: Sequence[ChartLine], *, unit: str, logarithmic: bool
    ) -> None:
        """Show ``lines``, and keep the days the user zoomed to.

        Args:
            lines: What to show.
            unit: What the prices are in, like ``ex``.
            logarithmic: Whether equal distances are equal factors, so that cheap
                and expensive items fit into one chart.
        """
        self._lines = [line for line in lines if line.points]
        self._unit = unit
        self._logarithmic = logarithmic
        self.update()

    @property
    def lines(self) -> Sequence[ChartLine]:
        """The lines shown: those that have prices."""
        return self._lines

    @property
    def all_days(self) -> Range:
        """The first and the last day of all lines."""
        last = max((line.points[-1][0] for line in self._lines), default=1)
        return 1.0, float(max(last, 1 + MIN_DAYS))

    @property
    def days(self) -> Range:
        """The first and the last day shown. Setting them zooms to them."""
        if self._zoomed is None:
            return self.all_days
        return self._inside(*self._zoomed)

    @days.setter
    def days(self, days: Range) -> None:
        days = self._inside(*days)
        self._zoomed = None if days == self.all_days else days
        self.update()

    def show_all_days(self) -> None:
        """Undo the zoom."""
        self._zoomed = None
        self.update()

    def prices_on(self, day: int) -> list[tuple[ChartLine, float]]:
        """The lines with a price on ``day``, the highest price first."""
        found = [
            (line, price)
            for line in self._lines
            for point_day, price in line.points
            if point_day == day
        ]
        return sorted(found, key=lambda entry: -entry[1])

    @property
    def price_range(self) -> Range | None:
        """The lowest and the highest price of the days shown, if there are any."""
        first, last = self.days
        prices = [
            price
            for line in self._lines
            for day, price in line.points
            if first <= day <= last
        ]
        return (min(prices), max(prices)) if prices else None

    def _inside(self, first: float, last: float) -> Range:
        """The days from ``first`` to ``last``, moved and cut to `all_days`."""
        start, end = self.all_days
        width = min(max(last - first, MIN_DAYS), end - start)
        first = min(max(first, start), end - width)
        return first, first + width

    # Where things are

    @property
    def plot(self) -> QRectF:
        """The part of the widget that has the lines."""
        return QRectF(self.rect()).adjusted(_LEFT, _TOP, -_RIGHT, -_BOTTOM)

    def x_of(self, day: float) -> float:
        """Where ``day`` is in the widget."""
        first, last = self.days
        return self.plot.left() + (day - first) / (last - first) * self.plot.width()

    def day_at(self, x: float) -> float:
        """The day at ``x`` in the widget, with a fraction."""
        first, last = self.days
        return first + (x - self.plot.left()) / self.plot.width() * (last - first)

    def _y_of(self, price: float, prices: Range) -> float:
        low, high, price = (self._scaled(value) for value in (*prices, price))
        part = (price - low) / (high - low) if high > low else 0.5
        inner = self.plot.adjusted(0, _MARGIN, 0, -_MARGIN)
        return inner.bottom() - part * inner.height()

    def _scaled(self, price: float) -> float:
        return math.log10(price) if self._logarithmic else price

    # The mouse

    @override
    def wheelEvent(self, event: QWheelEvent) -> None:
        """Zoom, with the day under the mouse staying there."""
        factor = ZOOM_STEP ** (-event.angleDelta().y() / _WHEEL_STEP)
        first, last = self.days
        day = min(max(self.day_at(event.position().x()), first), last)
        width = min(max((last - first) * factor, MIN_DAYS), self._width_of_all_days())
        start = day - (day - first) / (last - first) * width
        self.days = (start, start + width)
        event.accept()

    def _width_of_all_days(self) -> float:
        start, end = self.all_days
        return end - start

    @override
    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Start to move the days."""
        if event.button() is Qt.MouseButton.LeftButton:
            self._dragged_from = (event.position().x(), self.days)

    @override
    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """Move the days while dragging, and list the prices under the mouse."""
        self._mouse = event.position()
        if self._dragged_from is not None:
            x, (first, last) = self._dragged_from
            moved = (x - self._mouse.x()) / self.plot.width() * (last - first)
            self.days = (first + moved, last + moved)
        self.update()

    @override
    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """Stop moving the days."""
        self._dragged_from = None

    @override
    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        """Show all days."""
        self.show_all_days()

    @override
    def leaveEvent(self, event: QEvent) -> None:
        """Hide the prices under the mouse."""
        self._mouse = None
        self.update()

    @property
    def day_under_mouse(self) -> int | None:
        """The day whose prices are listed, while the mouse is over the plot."""
        if self._mouse is None or not self.plot.contains(self._mouse):
            return None
        first, last = self.days
        day = round(self.day_at(self._mouse.x()))
        return min(max(day, math.ceil(first)), math.floor(last))

    # Drawing

    def _follow_theme(self, colors: theme.Theme) -> None:
        self.update()

    @override
    def sizeHint(self) -> QSize:
        """`CHART_SIZE`."""
        return CHART_SIZE

    @override
    def minimumSizeHint(self) -> QSize:
        """`MIN_CHART_SIZE`."""
        return MIN_CHART_SIZE

    @override
    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the axes, the lines, and the prices under the mouse."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.plot, QColor(theme.current().background))
        prices = self.price_range
        if prices is None:
            painter.setPen(QColor(theme.current().dim))
            center = Qt.AlignmentFlag.AlignCenter
            painter.drawText(self.plot, center, "No prices to show.")
        else:
            self._draw_axes(painter, prices)
            self._draw_lines(painter, prices)
            self._draw_day_under_mouse(painter, prices)
        painter.end()

    def _draw_axes(self, painter: QPainter, prices: Range) -> None:
        plot = self.plot
        colors = theme.current()
        text = QColor(colors.dim)
        grid = QColor(colors.dim)
        grid.setAlpha(_GRID_ALPHA)
        row = painter.fontMetrics().height()
        right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        center = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop

        ticks = logarithmic_ticks if self._logarithmic else linear_ticks
        for price in ticks(*prices, max(2, int(plot.height() / 45))):
            y = self._y_of(price, prices)
            painter.setPen(grid)
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(text)
            label = QRectF(0, y - row / 2, _LEFT - 6, row)
            painter.drawText(label, right, format_amount(price))
        for day in day_ticks(*self.days, max(2, int(plot.width() / 70))):
            x = self.x_of(day)
            painter.setPen(grid)
            painter.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))
            painter.setPen(text)
            label = QRectF(x - 30, plot.bottom() + 3, 60, row)
            painter.drawText(label, center, str(day))
        painter.setPen(text)
        painter.drawText(QPointF(4, row), f"Price in {self._unit}")
        title = QRectF(plot.left(), self.height() - row, plot.width(), row)
        painter.drawText(title, center, "Day of the league")

    def _draw_lines(self, painter: QPainter, prices: Range) -> None:
        painter.save()
        painter.setClipRect(self.plot)
        for line in self._lines:
            points = [
                QPointF(self.x_of(day), self._y_of(price, prices))
                for day, price in line.points
            ]
            painter.setPen(line.pen)
            painter.drawPolyline(QPolygonF(points))
            if len(points) == 1:
                self._draw_dot(painter, points[0], line.color)
        painter.restore()

    def _draw_dot(self, painter: QPainter, center: QPointF, color: str) -> None:
        painter.setPen(QPen(QColor(theme.current().background), 1.5))
        painter.setBrush(QColor(color))
        painter.drawEllipse(center, _DOT_RADIUS, _DOT_RADIUS)
        painter.setBrush(Qt.BrushStyle.NoBrush)

    def _draw_day_under_mouse(self, painter: QPainter, prices: Range) -> None:
        day = self.day_under_mouse
        if day is None:
            return
        plot = self.plot
        x = self.x_of(day)
        painter.setPen(QColor(theme.current().dim))
        painter.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))
        entries = self.prices_on(day)
        for line, price in entries:
            self._draw_dot(painter, QPointF(x, self._y_of(price, prices)), line.color)
        self._draw_price_list(painter, day, entries, x)

    def _draw_price_list(
        self,
        painter: QPainter,
        day: int,
        entries: Sequence[tuple[ChartLine, float]],
        x: float,
    ) -> None:
        """List the prices of ``day`` in a box next to ``x``, where there is room."""
        colors = theme.current()
        metrics = painter.fontMetrics()
        row = metrics.height() + 2
        # The heading takes a row, and so does the count of those left out.
        fitting = int((self.plot.height() - 2 * _MARGIN) / row) - 1
        shown = entries if len(entries) <= fitting else entries[: max(fitting - 1, 0)]
        heading = f"Day {day}" if entries else f"Day {day}: no prices"
        left_out = f"{len(entries) - len(shown)} more" if shown != entries else ""
        amounts = [f"{format_amount(price)} {self._unit}" for _line, price in shown]
        amount_width = max(map(metrics.horizontalAdvance, amounts), default=0)
        name_x = _MARGIN + _SWATCH_WIDTH + 6 + amount_width + 10
        name_width = max(
            (metrics.horizontalAdvance(line.name) for line, _price in shown), default=0
        )
        width = max(name_x + name_width, metrics.horizontalAdvance(heading) + _MARGIN)
        rows = 1 + len(shown) + bool(left_out)
        box = QRectF(0, self.plot.top(), width + _MARGIN, rows * row + _MARGIN)
        fits_right = x + 12 + box.width() <= self.width()
        box.moveLeft(x + 12 if fits_right else max(0.0, x - 12 - box.width()))

        painter.setPen(QPen(QColor(colors.accent), 1))
        painter.setBrush(QColor(colors.background))
        painter.drawRoundedRect(box, 4, 4)
        painter.translate(box.topLeft())
        baseline = _MARGIN / 2 + metrics.ascent()
        painter.setPen(QColor(colors.accent))
        painter.drawText(QPointF(_MARGIN, baseline), heading)
        for (line, _price), amount in zip(shown, amounts, strict=True):
            baseline += row
            middle = baseline - metrics.ascent() / 3
            painter.setPen(line.pen)
            painter.drawLine(
                QPointF(_MARGIN, middle), QPointF(_MARGIN + _SWATCH_WIDTH, middle)
            )
            painter.setPen(QColor(colors.text))
            painter.drawText(QPointF(_MARGIN + _SWATCH_WIDTH + 6, baseline), amount)
            painter.setPen(QColor(colors.dim))
            painter.drawText(QPointF(name_x, baseline), line.name)
        painter.drawText(QPointF(_MARGIN, baseline + row), left_out)
