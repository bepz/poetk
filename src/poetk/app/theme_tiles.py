"""The theme option's editor: a tile per theme, with a small panel in its colors."""

from dataclasses import dataclass
from typing import Any, override

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFontMetrics,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QHBoxLayout,
    QSizePolicy,
    QWidget,
)

from poetk import theme
from poetk.options import Editor, EditorContext, OptionEditor
from poetk.theme import THEMES, ThemeName

PREVIEW_SIZE = QSize(50, 30)
"""The small panel in each tile."""

_PADDING = 6
_GAP = 6
"""Between the small panel and the name."""
_CHECK_SIZE = 10


def theme_label(name: ThemeName) -> str:
    """What a theme is called in the options, like "Gold"."""
    return name.value.capitalize()


class ThemeTile(QAbstractButton):
    """A theme to choose: a small panel in its colors over its name."""

    def __init__(self, name: ThemeName) -> None:
        """Create the tile of the theme ``name``."""
        super().__init__()
        self.theme_name = name
        self.setText(theme_label(name))
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        # The frames and names are drawn in the theme the overlay shows.
        theme.follow(self, lambda colors: self.update())

    @override
    def sizeHint(self) -> QSize:
        """Room for the small panel above the name, with the check mark."""
        text = QFontMetrics(self.font())
        name_width = text.horizontalAdvance(self.text()) + _GAP + _CHECK_SIZE
        width = max(PREVIEW_SIZE.width(), name_width) + 2 * _PADDING
        height = PREVIEW_SIZE.height() + _GAP + text.height() + 2 * _PADDING
        return QSize(width, height)

    @override
    def minimumSizeHint(self) -> QSize:
        """As small as its content."""
        return self.sizeHint()

    @override
    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the frame, the small panel and the name."""
        shown = theme.current()
        own = THEMES[self.theme_name]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._draw_frame(painter, shown, own)
        preview = QRectF(
            (self.width() - PREVIEW_SIZE.width()) / 2,
            _PADDING,
            PREVIEW_SIZE.width(),
            PREVIEW_SIZE.height(),
        )
        _draw_preview(painter, preview, own)
        self._draw_name(painter, preview.bottom() + _GAP, shown, own)

    def _draw_frame(
        self, painter: QPainter, shown: theme.Theme, own: theme.Theme
    ) -> None:
        if self.isChecked():
            pen = QPen(QColor(own.accent), 2)
        elif self.hasFocus() or self.underMouse():
            pen = QPen(QColor(shown.dim), 1)
        else:
            pen = QPen(_with_alpha(shown.dim, 90), 1)
        inset = pen.widthF() / 2
        painter.setPen(pen)
        painter.setBrush(QColor(0, 0, 0, 90))
        frame = QRectF(self.rect()).adjusted(inset, inset, -inset, -inset)
        painter.drawRoundedRect(frame, 5, 5)

    def _draw_name(
        self, painter: QPainter, top: float, shown: theme.Theme, own: theme.Theme
    ) -> None:
        text = QFontMetrics(self.font())
        width = text.horizontalAdvance(self.text())
        if self.isChecked():
            width += _GAP + _CHECK_SIZE
        left = (self.width() - width) / 2
        line = QRectF(left, top, width, text.height())
        painter.setPen(QColor(shown.text if self.isChecked() else shown.dim))
        painter.drawText(line, Qt.AlignmentFlag.AlignVCenter, self.text())
        if self.isChecked():
            check = QRectF(
                line.right() - _CHECK_SIZE,
                line.center().y() - _CHECK_SIZE / 2,
                _CHECK_SIZE,
                _CHECK_SIZE,
            )
            _draw_check(painter, check, own.accent)


def _draw_preview(painter: QPainter, area: QRectF, colors: theme.Theme) -> None:
    """A panel in ``colors``: its title bar, a title and a line of text."""
    painter.setPen(QPen(_with_alpha(colors.accent, 180), 1))
    painter.setBrush(QColor(colors.background))
    painter.drawRoundedRect(area.adjusted(0.5, 0.5, -0.5, -0.5), 3, 3)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(_with_alpha(colors.accent, 90))
    painter.drawRect(QRectF(area.left() + 1, area.top() + 1, area.width() - 2, 4))
    inner = area.adjusted(5, 0, -5, 0)
    painter.setBrush(QColor(colors.accent))
    painter.drawRoundedRect(
        QRectF(inner.left(), area.top() + 9, inner.width() * 0.55, 3), 1.5, 1.5
    )
    painter.setBrush(_with_alpha(colors.text, 180))
    painter.drawRoundedRect(
        QRectF(inner.left(), area.top() + 15, inner.width() * 0.8, 2), 1, 1
    )


def _draw_check(painter: QPainter, area: QRectF, color: str) -> None:
    check = QPainterPath()
    check.moveTo(area.left() + area.width() * 0.1, area.top() + area.height() * 0.55)
    check.lineTo(area.left() + area.width() * 0.4, area.top() + area.height() * 0.8)
    check.lineTo(area.left() + area.width() * 0.9, area.top() + area.height() * 0.2)
    pen = QPen(QColor(color), 1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(check)


def _with_alpha(color: str, alpha: int) -> QColor:
    result = QColor(color)
    result.setAlpha(alpha)
    return result


class ThemeTiles(QWidget):
    """A row of tiles, one per theme, of which one is chosen."""

    chosen = Signal(object)
    """Emitted with the `ThemeName` the user chose."""

    def __init__(self, current: ThemeName) -> None:
        """Create the tiles, with ``current`` chosen."""
        super().__init__()
        self._buttons = QButtonGroup(self)
        self.tiles: dict[ThemeName, ThemeTile] = {}
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(_GAP)
        for name in ThemeName:
            tile = ThemeTile(name)
            tile.setChecked(name is current)
            self._buttons.addButton(tile)
            self.tiles[name] = tile
            layout.addWidget(tile)
        self._buttons.buttonClicked.connect(
            lambda tile: self.chosen.emit(tile.theme_name)
        )

    @property
    def theme_name(self) -> ThemeName:
        """The theme chosen."""
        checked = self._buttons.checkedButton()
        assert isinstance(checked, ThemeTile)  # One is always chosen.
        return checked.theme_name


@dataclass(frozen=True)
class ThemeChoice(OptionEditor):
    """Edits the theme option with `ThemeTiles`."""

    def create(self, current: Any, optional: bool, context: EditorContext) -> Editor:
        """Tiles with the ``current`` theme chosen."""
        tiles = ThemeTiles(current)
        return Editor(tiles, lambda: tiles.theme_name)
