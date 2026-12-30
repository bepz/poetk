"""A conversation, written down like a transcript."""

from collections.abc import Sequence
from datetime import date
from html import escape
from itertools import groupby
from typing import override

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QFrame, QTextBrowser

from poetk import ChatMessage, theme
from poetk_whispers.conversations import is_own

TRANSCRIPT_SIZE = QSize(460, 320)
"""How large a transcript is until the user resizes the panel."""

YOU = "You"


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
        self, whispers: Sequence[ChatMessage], *, keep_place: bool = False
    ) -> None:
        """Show the conversation ``whispers``, oldest first.

        Args:
            whispers: What to show.
            keep_place: Stay where the user scrolled to, e.g. as the same
                conversation has a new whisper, instead of going to the end.
        """
        self._whispers = whispers
        self._at_end = self._at_end or not keep_place
        self._render(theme.current())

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
        self._at_end = at_end
        scroll_bar.setValue(scroll_bar.maximum() if at_end else scrolled)

    def _scrolled(self, value: int) -> None:
        self._at_end = value == self.verticalScrollBar().maximum()

    def _stay_at_end(self, _minimum: int, maximum: int) -> None:
        if self._at_end:
            self.verticalScrollBar().setValue(maximum)


def _html(whispers: Sequence[ChatMessage], colors: theme.Theme) -> str:
    rows: list[str] = []
    for day, of_day in groupby(whispers, lambda whisper: whisper.timestamp.date()):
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
        f'<td width="100%">{escape(whisper.text)}</td></tr>'
    )
