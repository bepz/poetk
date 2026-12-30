"""A conversation, written down like a transcript."""

from collections.abc import Iterator, Sequence
from datetime import date
from html import escape
from itertools import groupby
from typing import override

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QTextTable, QTextTableCell
from PySide6.QtWidgets import QFrame, QTextBrowser

from poetk import ChatMessage, theme
from poetk_whispers.conversations import is_own
from poetk_whispers.items import split_at_items

TRANSCRIPT_SIZE = QSize(460, 320)
"""How large a transcript is until the user resizes the panel."""

YOU = "You"

MARK_ALPHA = 60
"""How strong the background of the marked whisper is."""


def format_day(day: date) -> str:
    """``day`` as in ``29 December 2026``."""
    return f"{day.day} {day:%B %Y}"


class Transcript(QTextBrowser):
    """Shows a conversation: who said what, and when.

    It shows the newest whisper, unless the user scrolled up to read older ones.
    """

    def __init__(self) -> None:
        """Create an empty transcript."""
        super().__init__()
        self._whispers: Sequence[ChatMessage] = ()
        self._marked: ChatMessage | None = None
        self._at_end = True
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.document().setDocumentMargin(0)
        theme.style(
            self, lambda colors: f"background: transparent; color: {colors.text};"
        )
        scroll_bar = self.verticalScrollBar()
        scroll_bar.valueChanged.connect(self._scrolled)
        scroll_bar.rangeChanged.connect(self._stay_at_end)
        theme.follow(self, self._render)

    def show_whispers(
        self,
        whispers: Sequence[ChatMessage],
        *,
        keep_place: bool = False,
        marked: ChatMessage | None = None,
    ) -> None:
        """Show the conversation ``whispers``, oldest first.

        Args:
            whispers: What to show.
            keep_place: Stay where the user scrolled to, e.g. as the same
                conversation has a new whisper, instead of going to the end.
                What was marked stays marked.
            marked: One of ``whispers`` to highlight and go to, instead of
                going to the end.
        """
        self._whispers = whispers
        if not keep_place:
            self._marked = marked
            self._at_end = True
        self._render(theme.current())
        if marked is not None:
            self._scroll_to(marked)

    @override
    def sizeHint(self) -> QSize:
        return TRANSCRIPT_SIZE

    @override
    def minimumSizeHint(self) -> QSize:
        return QSize(theme.MIN_TEXT_WIDTH, theme.MIN_TEXT_HEIGHT)

    def _render(self, colors: theme.Theme) -> None:
        scroll_bar = self.verticalScrollBar()
        at_end, scrolled = self._at_end, scroll_bar.value()
        self.setHtml(_html(self._whispers, colors))
        if self._marked is not None:
            self._highlight(self._marked, colors)
        self._at_end = at_end
        scroll_bar.setValue(scroll_bar.maximum() if at_end else scrolled)

    def _highlight(self, whisper: ChatMessage, colors: theme.Theme) -> None:
        background = QColor(colors.accent)
        background.setAlpha(MARK_ALPHA)
        for cell in self._cells(whisper):
            cell_format = cell.format()
            cell_format.setBackground(background)
            cell.setFormat(cell_format)

    def _scroll_to(self, whisper: ChatMessage) -> None:
        """Have ``whisper`` in the middle, if there is enough above and below it."""
        *_, text = self._cells(whisper)
        line = self.cursorRect(text.firstCursorPosition())
        scroll_bar = self.verticalScrollBar()
        from_middle = line.center().y() - self.viewport().rect().center().y()
        scroll_bar.setValue(scroll_bar.value() + from_middle)

    def _cells(self, whisper: ChatMessage) -> Sequence[QTextTableCell]:
        """The cells of ``whisper``'s row: the time, who wrote it, and the text."""
        (table,) = self.document().rootFrame().childFrames()
        assert isinstance(table, QTextTable)
        row = _row_number(self._whispers, whisper)
        return [table.cellAt(row, column) for column in range(table.columns())]

    def _scrolled(self, value: int) -> None:
        self._at_end = value == self.verticalScrollBar().maximum()

    def _stay_at_end(self, _minimum: int, maximum: int) -> None:
        if self._at_end:
            self.verticalScrollBar().setValue(maximum)


def _by_day(
    whispers: Sequence[ChatMessage],
) -> Iterator[tuple[date, Iterator[ChatMessage]]]:
    return groupby(whispers, lambda whisper: whisper.timestamp.date())


def _row_number(whispers: Sequence[ChatMessage], wanted: ChatMessage) -> int:
    """The row of ``wanted`` in the transcript, where each day has a heading."""
    rows = [row for _, of_day in _by_day(whispers) for row in (None, *of_day)]
    # Not `rows.index`, as somebody may write the same twice within a second.
    return next(number for number, row in enumerate(rows) if row is wanted)


def _html(whispers: Sequence[ChatMessage], colors: theme.Theme) -> str:
    rows: list[str] = []
    for day, of_day in _by_day(whispers):
        rows.append(
            f'<tr><td colspan="3" style="color: {colors.accent}; padding-top: 8px;">'
            f"<b>{day:%A}, {format_day(day)}</b></td></tr>"
        )
        before = None
        for whisper in of_day:
            heading = (f"{whisper.timestamp:%H:%M}", is_own(whisper))
            rows.append(_row(whisper, colors, with_heading=heading != before))
            before = heading
    return f'<table width="100%" cellspacing="0">{"".join(rows)}</table>'


def _row(whisper: ChatMessage, colors: theme.Theme, *, with_heading: bool) -> str:
    """A line of the transcript: the time, who wrote it, and the text.

    Without the heading, it goes on from the line before.
    """
    time = name = ""
    if with_heading:
        time = f"{whisper.timestamp:%H:%M}"
        name = YOU if is_own(whisper) else escape(whisper.sender)
    name_color = colors.dim if is_own(whisper) else colors.accent
    gap = "padding-right: 10px; white-space: nowrap;"
    return (
        f'<tr title="{whisper.timestamp:%Y-%m-%d %H:%M:%S}">'
        f'<td style="color: {colors.dim}; {gap}">{time}</td>'
        f'<td style="color: {name_color}; {gap}">{name}</td>'
        f'<td width="100%">{_text(whisper.text, colors)}</td></tr>'
    )


def _text(text: str, colors: theme.Theme) -> str:
    """``text``, with the names of items in brackets."""
    return "".join(
        f'<b style="color: {colors.accent};">[{escape(part)}]</b>'
        if is_item
        else escape(part)
        for part, is_item in split_at_items(text)
    )
