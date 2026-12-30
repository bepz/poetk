"""The list of all conversations, with a search."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import override

from PySide6.QtCore import QModelIndex, QPersistentModelIndex, QRect, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from poetk import theme
from poetk_whispers.conversations import Conversations, is_own, split_at_matches
from poetk_whispers.rows import (
    Heading,
    Line,
    Row,
    rows_by_day,
    rows_with_matches,
    with_match_in_view,
)
from poetk_whispers.transcript import YOU

HISTORY_STYLE = "QListWidget { border: none; }"
"""No line at the right, as nothing is next to the list."""

ROW_ROLE = Qt.ItemDataRole.UserRole

MARGIN = 4
"""Space between a row's text and the list's edges, in pixels."""

GAP = 10
"""Space between the columns of a line, and around a heading's rule."""

LINE_PADDING = 8
"""How much taller than its text a line is."""

HEADING_SPACE = 8
"""Space above a heading, in addition to that of a line."""

RULE_ALPHA = 128
"""How strong a heading's rule is where it starts. It fades out to the right."""

HOVER_ALPHA = 28
"""How strong the background of the line below the mouse is."""

today = date.today
"""Says which day it is."""


class History(QWidget):
    """Finds every conversation, also those without a tab."""

    chosen = Signal(str, object)
    """The user clicked the conversation with this player, and this whisper in it.

    Instead of a whisper, it is None unless the user clicked one that they
    searched for.
    """

    def __init__(self) -> None:
        """Create the history, without conversations."""
        super().__init__()
        self._conversations = Conversations([])
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search players and messages")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._search)
        self.list = QListWidget()
        self.list.setStyleSheet(HISTORY_STYLE)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self._painter = _RowPainter(self.list)
        self.list.setItemDelegate(self._painter)
        self.list.itemClicked.connect(self._choose)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.search)
        layout.addWidget(self.list)

    def show_conversations(self, conversations: Conversations) -> None:
        """List ``conversations``, or what matches the search in them."""
        self._conversations = conversations
        self._update()

    @override
    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._update()  # It may be another day than when the list was made.

    def _choose(self, item: QListWidgetItem) -> None:
        row: Row = item.data(ROW_ROLE)
        if row.player is None:  # The heading of a day.
            return
        searched = isinstance(row, Line) and self.search.text()
        self.chosen.emit(row.player, row.whisper if searched else None)

    def _search(self) -> None:
        self._update()
        self.list.scrollToTop()

    def _update(self) -> None:
        query = self.search.text()
        rows = (
            rows_with_matches(self._conversations, query, today())
            if query
            else rows_by_day(self._conversations, today())
        )
        scroll_bar = self.list.verticalScrollBar()
        scrolled = scroll_bar.value()
        self.list.clear()
        self._painter.prepare(rows, query)
        for row in rows:
            self.list.addItem(_item(row))
        self.list.doItemsLayout()  # Else it can't scroll yet.
        scroll_bar.setValue(scrolled)


def _item(row: Row) -> QListWidgetItem:
    item = QListWidgetItem(_plain_text(row))
    item.setData(ROW_ROLE, row)
    return item


def _plain_text(row: Row) -> str:
    """What ``row`` says, e.g. for screen readers."""
    if isinstance(row, Heading):
        return f"{row.title} {row.detail}".rstrip()
    name = f"{row.player} " if row.shows_player else ""
    return f"{row.when} {name}{_speaker(row)}{row.whisper.text}"


def _speaker(line: Line) -> str:
    return f"{YOU}: " if is_own(line.whisper) else ""


@dataclass(frozen=True)
class _Piece:
    """Text that looks the same throughout."""

    text: str
    color: str
    bold: bool = False


class _RowPainter(QStyledItemDelegate):
    """Draws the rows, with the columns of all lines below each other."""

    def __init__(self, view: QListWidget) -> None:
        super().__init__(view)
        self._view = view
        self._query = ""
        self._when_width = 0
        self._name_width = 0

    def prepare(self, rows: Sequence[Row], query: str) -> None:
        """Fit the columns to ``rows``, and highlight ``query`` in them."""
        self._query = query
        lines = [row for row in rows if isinstance(row, Line)]
        font = self._view.font()
        self._when_width = _widest(font, (line.when for line in lines))
        self._name_width = _widest(
            _bold(font), (line.player for line in lines if line.shows_player)
        )

    @override
    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        height = self._view.fontMetrics().height() + LINE_PADDING
        if isinstance(index.data(ROW_ROLE), Heading):
            height += HEADING_SPACE
        return QSize(0, height)

    @override
    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        row = index.data(ROW_ROLE)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        area = option.rect.adjusted(MARGIN, 0, -MARGIN, 0)
        painter.save()
        painter.setFont(self._view.font())
        if isinstance(row, Heading):
            self._paint_heading(painter, area.adjusted(0, HEADING_SPACE, 0, 0), row)
        else:
            if hovered:
                accent = QColor(theme.current().accent)
                accent.setAlpha(HOVER_ALPHA)
                painter.fillRect(option.rect, accent)
            self._paint_line(painter, area, row, hovered=hovered)
        painter.restore()

    def _paint_heading(self, painter: QPainter, area: QRect, heading: Heading) -> None:
        colors = theme.current()
        if heading.player is None:
            title = [_Piece(heading.title, colors.accent, bold=True)]
        else:
            title = self._highlighted(heading.title, colors.text, bold=True)
        end = _draw(painter, area, title)
        if heading.detail:
            rest = area.adjusted(end - area.left() + GAP, 0, 0, 0)
            end = _draw(painter, rest, [_Piece(heading.detail, colors.dim)])
        _draw_rule(painter, area.adjusted(end - area.left() + GAP, 0, 0, 0))

    def _paint_line(
        self, painter: QPainter, area: QRect, line: Line, *, hovered: bool
    ) -> None:
        colors = theme.current()
        _draw(painter, area, [_Piece(line.when, colors.dim)])
        area = area.adjusted(self._when_width + GAP, 0, 0, 0)
        if line.shows_player:
            # Long names leave most of the space to the whisper.
            width = min(self._name_width, area.width() // 3)
            column = QRect(area.topLeft(), QSize(width, area.height()))
            color = colors.accent if hovered else colors.text
            _draw(painter, column, [_Piece(line.player, color, bold=True)])
            area = area.adjusted(width + GAP, 0, 0, 0)
        speaker = _speaker(line)
        width = area.width() - painter.fontMetrics().horizontalAdvance(speaker)
        metrics = QFontMetrics(_bold(painter.font()))
        text = with_match_in_view(
            line.whisper.text,
            self._query,
            fits=lambda text: metrics.horizontalAdvance(text) <= width,
        )
        _draw(
            painter,
            area,
            [_Piece(speaker, colors.accent), *self._highlighted(text, colors.dim)],
        )

    def _highlighted(
        self, text: str, color: str, *, bold: bool = False
    ) -> list[_Piece]:
        accent = theme.current().accent
        return [
            _Piece(part, accent, bold=True) if matches else _Piece(part, color, bold)
            for part, matches in split_at_matches(text, self._query)
        ]


def _bold(font: QFont) -> QFont:
    bold = QFont(font)
    bold.setBold(True)
    return bold


def _widest(font: QFont, texts: Iterable[str]) -> int:
    metrics = QFontMetrics(font)
    return max((metrics.horizontalAdvance(text) for text in texts), default=0)


def _draw(painter: QPainter, area: QRect, pieces: Iterable[_Piece]) -> int:
    """Draw ``pieces`` after each other, cut off at the end of ``area``.

    Returns:
        Where the text ends.
    """
    painter.save()
    font = painter.font()
    rest = QRect(area)
    for piece in pieces:
        font.setBold(piece.bold)
        painter.setFont(font)
        painter.setPen(QColor(piece.color))
        metrics = painter.fontMetrics()
        text = metrics.elidedText(piece.text, Qt.TextElideMode.ElideRight, rest.width())
        painter.drawText(rest, Qt.AlignmentFlag.AlignVCenter, text)
        rest.setLeft(rest.left() + metrics.horizontalAdvance(text))
        if text != piece.text:
            break
    painter.restore()
    return rest.left()


def _draw_rule(painter: QPainter, area: QRect) -> None:
    """A thin line across the middle of ``area`` that fades out."""
    line = QRect(area.left(), area.center().y(), area.width(), 1)
    color = QColor(theme.current().accent)
    fade = QLinearGradient(line.topLeft(), line.topRight())
    color.setAlpha(RULE_ALPHA)
    fade.setColorAt(0, color)
    color.setAlpha(0)
    fade.setColorAt(1, color)
    painter.fillRect(line, fade)
