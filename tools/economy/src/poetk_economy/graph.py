"""A small graph of how a price changed over the last 7 days, like poe.ninja's."""

import math
from collections.abc import Sequence
from itertools import pairwise
from typing import override

from PySide6.QtCore import QModelIndex, QPersistentModelIndex, QPointF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QStyledItemDelegate, QStyleOptionViewItem

GRAPH_SIZE = QSize(30, 16)

RISE_COLOR = "#3fbf8f"
FALL_COLOR = "#e0605a"

FILL_ALPHA = 70
"""How opaque the area under the line is, from 0 to 255."""

LINE_WIDTH = 1.5

HISTORY_ROLE = Qt.ItemDataRole.UserRole + 1
"""Where a row keeps the history its graph shows, as in `Price.history`."""

_MARGIN = 4

type Point = tuple[float, float]


def graph_points(
    history: Sequence[float | None], width: float, height: float
) -> list[Point]:
    """Where the days of ``history`` are in a graph of ``width`` by ``height``.

    The days spread evenly from left to right, so an item with a price for
    only the last days fills the right of the graph. The highest value is at
    the top and the lowest at the bottom; equal values make a line in the
    middle. Days without a value get no point, and fewer than two make no
    graph.
    """
    known = [(day, value) for day, value in enumerate(history) if value is not None]
    if len(known) < 2:
        return []
    low = min(value for _day, value in known)
    high = max(value for _day, value in known)
    step = width / (len(history) - 1)

    def y(value: float) -> float:
        if high == low:
            return height / 2
        return (high - value) / (high - low) * height

    return [(day * step, y(value)) for day, value in known]


def curve(points: Sequence[Point]) -> QPainterPath:
    """A smooth line through ``points``, which goes from left to right.

    Between two points, the line doesn't rise or fall beyond them, so it
    shows no highs and lows that the data doesn't have.
    """
    path = QPainterPath(QPointF(*points[0]))
    slopes = _slopes(points)
    for (x0, y0), (x1, y1), slope0, slope1 in zip(
        points, points[1:], slopes, slopes[1:], strict=False
    ):
        third = (x1 - x0) / 3
        path.cubicTo(
            x0 + third, y0 + slope0 * third, x1 - third, y1 - slope1 * third, x1, y1
        )
    return path


def _slopes(points: Sequence[Point]) -> list[float]:
    """The slope of the curve at each of ``points``.

    These are the slopes of Steffen's monotone interpolation, which d3's
    monotone curves use, as do poe.ninja's graphs.
    """
    widths = [x1 - x0 for (x0, _), (x1, _) in pairwise(points)]
    secants = [
        (y1 - y0) / width
        for ((_, y0), (_, y1)), width in zip(pairwise(points), widths, strict=True)
    ]
    if len(secants) == 1:
        return [secants[0], secants[0]]
    inner = [
        _inner_slope(secant0, secant1, width0, width1)
        for (secant0, secant1), (width0, width1) in zip(
            pairwise(secants), pairwise(widths), strict=True
        )
    ]
    first = (3 * secants[0] - inner[0]) / 2
    last = (3 * secants[-1] - inner[-1]) / 2
    return [first, *inner, last]


def _inner_slope(secant0: float, secant1: float, width0: float, width1: float) -> float:
    """The slope at a point between lines of slopes ``secant0`` and ``secant1``.

    It is 0 at a peak or a valley, so the curve doesn't overshoot it.
    """
    if secant0 * secant1 <= 0:
        return 0.0
    mean = (secant0 * width1 + secant1 * width0) / (width0 + width1)
    steepest = min(abs(secant0), abs(secant1), abs(mean) / 2)
    return math.copysign(2 * steepest, secant0)


def graph_color(history: Sequence[float | None]) -> str:
    """`FALL_COLOR` if the last value of ``history`` is below 0, else `RISE_COLOR`."""
    known = [value for value in history if value is not None]
    return FALL_COLOR if known and known[-1] < 0 else RISE_COLOR


class GraphDelegate(QStyledItemDelegate):
    """Draws the graph of the history in a row's `HISTORY_ROLE`."""

    @override
    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        super().paint(painter, option, index)
        history = index.data(HISTORY_ROLE) or []
        points = graph_points(history, GRAPH_SIZE.width(), GRAPH_SIZE.height())
        if not points:
            return
        rect = option.rect
        top = rect.top() + (rect.height() - GRAPH_SIZE.height()) / 2
        color = QColor(graph_color(history))
        line = curve(points)
        area = QPainterPath(line)
        area.lineTo(points[-1][0], GRAPH_SIZE.height())
        area.lineTo(points[0][0], GRAPH_SIZE.height())
        area.closeSubpath()

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(rect.left() + _MARGIN, top)
        fill = QColor(color)
        fill.setAlpha(FILL_ALPHA)
        painter.fillPath(area, fill)
        painter.strokePath(line, QPen(color, LINE_WIDTH))
        painter.restore()

    @override
    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        """Room for the graph, with a margin on both sides."""
        return QSize(GRAPH_SIZE.width() + 2 * _MARGIN, GRAPH_SIZE.height())
