"""The heatmap, drawn over the whole screen.

Movement shows as heat, from faint blue where the mouse rarely went to red
where it went most. Clicks show as dots on top, larger where there were more.
"""

import math
from collections import Counter, defaultdict
from collections.abc import Set
from enum import StrEnum
from typing import override

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QWidget

from poetk_heatmap.recording import Button, Cell, Recording

GRADIENT = (
    (0.0, QColor(40, 80, 255)),
    (0.35, QColor(0, 210, 255)),
    (0.55, QColor(60, 230, 90)),
    (0.75, QColor(255, 225, 40)),
    (1.0, QColor(255, 50, 30)),
)
"""The colors of the heat, from the least visited cells to the most."""

MAX_ALPHA = 190
"""How opaque the most visited cells are, out of 255. Less visited ones fade
out, so the heat has soft edges."""

BLUR = ((-1, 0.5), (0, 1.0), (1, 0.5))
"""How much of a cell's heat spreads to its neighbors, per direction."""

DOT_COLORS = {Button.LEFT: QColor(80, 195, 247), Button.RIGHT: QColor(255, 92, 168)}
DOT_OUTLINE = QColor(0, 0, 0, 160)
DOT_MIN_RADIUS = 2.5
DOT_MAX_RADIUS = 9.0


class Part(StrEnum):
    """A part of the heatmap that the player can show or hide."""

    MOVEMENT = "movement"
    LEFT_CLICKS = "left_clicks"
    RIGHT_CLICKS = "right_clicks"


_CLICK_PARTS = {Part.LEFT_CLICKS: Button.LEFT, Part.RIGHT_CLICKS: Button.RIGHT}


class HeatmapView(QWidget):
    """Draws a recording over the whole widget, which covers the screen."""

    def __init__(self) -> None:
        """Create a view that shows nothing yet."""
        super().__init__()
        self._recording: Recording | None = None
        self._heat = QImage()
        self._parts: Set[Part] = frozenset(Part)

    @property
    def parts(self) -> Set[Part]:
        """The parts of the heatmap that show."""
        return self._parts

    def show_recording(self, recording: Recording, parts: Set[Part]) -> None:
        """Draw ``recording``, with only its ``parts``."""
        self._recording = recording
        self._parts = frozenset(parts)
        self._heat = heat_image(recording)
        self.update()

    @override
    def paintEvent(self, event: QPaintEvent) -> None:
        recording = self._recording
        if recording is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if Part.MOVEMENT in self._parts:
            painter.drawImage(self.rect(), self._heat)
        for part, button in _CLICK_PARTS.items():
            if part in self._parts:
                self._draw_dots(painter, recording, button)
        painter.end()

    def _draw_dots(
        self, painter: QPainter, recording: Recording, button: Button
    ) -> None:
        cell_width = self.width() / recording.columns
        cell_height = self.height() / recording.rows
        painter.setPen(QPen(DOT_OUTLINE, 1))
        painter.setBrush(DOT_COLORS[button])
        for (column, row), count in recording.clicks[button].items():
            center = QPointF((column + 0.5) * cell_width, (row + 0.5) * cell_height)
            radius = dot_radius(count)
            painter.drawEllipse(center, radius, radius)


def dot_radius(clicks: int) -> float:
    """How large the dot of a cell with this many ``clicks`` is."""
    return min(DOT_MAX_RADIUS, DOT_MIN_RADIUS + 1.5 * (math.sqrt(clicks) - 1))


def heat_image(recording: Recording) -> QImage:
    """The movement of ``recording``, one pixel per cell, colored by heat."""
    image = QImage(recording.columns, recording.rows, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    heat = _blurred(recording.movement)
    if not heat:
        return image
    hottest = math.log1p(max(heat.values()))
    for (column, row), value in heat.items():
        if 0 <= column < recording.columns and 0 <= row < recording.rows:
            image.setPixelColor(column, row, heat_color(math.log1p(value) / hottest))
    return image


def heat_color(level: float) -> QColor:
    """The color of heat ``level``, from 0 for the least to 1 for the most."""
    upper = next(
        index for index in range(1, len(GRADIENT)) if level <= GRADIENT[index][0]
    )
    (start, low), (end, high) = GRADIENT[upper - 1], GRADIENT[upper]
    share = (level - start) / (end - start)
    color = QColor(
        round(low.red() + (high.red() - low.red()) * share),
        round(low.green() + (high.green() - low.green()) * share),
        round(low.blue() + (high.blue() - low.blue()) * share),
    )
    color.setAlpha(round(MAX_ALPHA * math.sqrt(level)))
    return color


def _blurred(counts: Counter[Cell]) -> dict[Cell, float]:
    """Spread each cell's count to its neighbors, so the heat looks smooth."""
    heat: defaultdict[Cell, float] = defaultdict(float)
    for (column, row), count in counts.items():
        for column_step, column_share in BLUR:
            for row_step, row_share in BLUR:
                cell = (column + column_step, row + row_step)
                heat[cell] += count * column_share * row_share
    return heat
