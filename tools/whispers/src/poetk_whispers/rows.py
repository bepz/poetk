"""What the list of all conversations says, row by row."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import groupby

from poetk import ChatMessage
from poetk_whispers.conversations import Conversations, is_match, split_at_matches
from poetk_whispers.transcript import format_day

BEFORE_MATCH = 20
"""About how many characters to keep before a match that is far into a text."""


@dataclass(frozen=True)
class Heading:
    """A heading for the rows below it: when they are from, or whose they are."""

    title: str
    detail: str = ""

    player: str | None = None
    """Whose conversation it opens, if it is about one."""


@dataclass(frozen=True)
class Line:
    """A whisper, which opens its conversation."""

    player: str
    when: str
    whisper: ChatMessage

    shows_player: bool = True
    """Whether the line names the player, as the heading above it doesn't."""


type Row = Heading | Line


def rows_by_day(conversations: Conversations, today: date) -> Sequence[Row]:
    """The newest whisper of each conversation, below headings for when it was."""
    newest = [conversations.whispers_with(name)[-1] for name in conversations.players]
    rows: list[Row] = []
    for heading, whispers in groupby(
        newest, lambda whisper: _day_heading(whisper.timestamp.date(), today)
    ):
        rows.append(heading)
        rows.extend(
            Line(whisper.sender, _time_or_day(whisper, today), whisper)
            for whisper in whispers
        )
    return rows


def rows_with_matches(
    conversations: Conversations, query: str, today: date
) -> Sequence[Row]:
    """The whispers that contain ``query``, newest first, below their player.

    A player of whom only the name matches has their newest whisper instead.
    """
    rows: list[Row] = []
    for player in conversations.search(query):
        whispers = conversations.whispers_with(player)
        matches = [whisper for whisper in whispers if is_match(whisper.text, query)]
        rows.append(Heading(player, _count(matches), player))
        rows.extend(
            Line(
                player,
                _short_day(whisper.timestamp.date(), today),
                whisper,
                shows_player=False,
            )
            for whisper in reversed(matches or whispers[-1:])
        )
    return rows


def with_match_in_view(text: str, query: str, fits: Callable[[str], bool]) -> str:
    """``text``, without its start if the first match of ``query`` is too far in.

    ``fits`` says whether there is enough space for a text.
    """
    before, *rest = [part for part, _ in split_at_matches(text, query)]
    if not rest or fits(before + rest[0]):
        return text
    start = before.rfind(" ", 0, max(len(before) - BEFORE_MATCH, 0)) + 1
    return f"… {text[start:]}" if start else text


def _day_heading(day: date, today: date) -> Heading:
    if day >= today:  # Later if the computer's clock went back.
        return Heading("Today")
    if day == today - timedelta(days=1):
        return Heading("Yesterday", format_day(day))
    if (day.year, day.month) == (today.year, today.month):
        return Heading(f"Earlier in {day:%B}")
    return Heading(f"{day:%B %Y}")


def _time_or_day(whisper: ChatMessage, today: date) -> str:
    """The time if the heading says which day it was, else the day."""
    day = whisper.timestamp.date()
    if day >= today - timedelta(days=1):
        return f"{whisper.timestamp:%H:%M}"
    return f"{day.day} {day:%b}"


def _short_day(day: date, today: date) -> str:
    if day >= today:
        return "Today"
    if day == today - timedelta(days=1):
        return "Yesterday"
    short = f"{day.day} {day:%b}"
    return short if day.year == today.year else f"{short} {day.year}"


def _count(matches: Sequence[ChatMessage]) -> str:
    if not matches:
        return ""
    return "1 match" if len(matches) == 1 else f"{len(matches)} matches"
