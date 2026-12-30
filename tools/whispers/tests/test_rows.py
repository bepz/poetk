from datetime import date, datetime

import pytest
from poetk_whispers.conversations import Conversations
from poetk_whispers.rows import (
    Heading,
    Line,
    Row,
    rows_by_day,
    rows_with_matches,
    with_match_in_view,
)

from poetk import ChatChannel, ChatMessage

TODAY = date(2026, 12, 30)


def whisper(player: str, at: datetime, text: str = "hi") -> ChatMessage:
    return ChatMessage(
        timestamp=at, channel=ChatChannel.WHISPER_RECEIVED, sender=player, text=text
    )


def texts(rows: list[Row]) -> list[str]:
    return [
        f"{row.title}|{row.detail}"
        if isinstance(row, Heading)
        else f"{row.when} {row.player}: {row.whisper.text}"
        for row in rows
    ]


def test_conversations_are_grouped_by_when_their_newest_whisper_was() -> None:
    conversations = Conversations(
        [
            whisper("Witch", datetime(2025, 11, 3, 9, 0)),
            whisper("Monk", datetime(2026, 11, 30, 9, 0)),
            whisper("Exile", datetime(2026, 12, 1, 9, 0), "old"),
            whisper("Druid", datetime(2026, 12, 11, 9, 0)),
            whisper("Ranger", datetime(2026, 12, 29, 22, 41)),
            whisper("Exile", datetime(2026, 12, 30, 8, 5), "new"),
            whisper("Later", datetime(2026, 12, 31, 0, 1)),
        ]
    )

    assert texts([*rows_by_day(conversations, TODAY)]) == [
        *("Today|", "00:01 Later: hi", "08:05 Exile: new"),
        *("Yesterday|29 December 2026", "22:41 Ranger: hi"),
        *("Earlier in December|", "11 Dec Druid: hi"),
        *("November 2026|", "30 Nov Monk: hi"),
        *("November 2025|", "3 Nov Witch: hi"),
    ]


def test_matches_are_below_their_player_the_newest_first() -> None:
    conversations = Conversations(
        [
            whisper("Monk", datetime(2025, 11, 3), "my ring"),
            whisper("Exile", datetime(2026, 12, 1), "A Ring?"),
            whisper("Exile", datetime(2026, 12, 29), "that ring"),
            whisper("Exile", datetime(2026, 12, 30), "ring!"),
            whisper("Exile", datetime(2026, 12, 30), "bye"),
        ]
    )

    assert texts([*rows_with_matches(conversations, "ring", TODAY)]) == [
        "Exile|3 matches",
        "Today Exile: ring!",
        "Yesterday Exile: that ring",
        "1 Dec Exile: A Ring?",
        "Monk|1 match",
        "3 Nov 2025 Monk: my ring",
    ]


def test_a_player_whose_name_matches_has_their_newest_whisper() -> None:
    newest = whisper("Exile", datetime(2026, 12, 30), "bye")
    conversations = Conversations([whisper("Exile", datetime(2026, 12, 1)), newest])

    assert rows_with_matches(conversations, "exi", TODAY) == [
        Heading("Exile", "", "Exile"),
        Line("Exile", "Today", newest, shows_player=False),
    ]


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("a ring", "a ring"),
        ("no match, however long this is", "no match, however long this is"),
        (
            "Hi, I would like to buy your Plague Turn Sapphire Ring for 5 divine",
            "… Plague Turn Sapphire Ring for 5 divine",
        ),
        ("OneWordWithoutAnySpaceBeforeTheRing", "OneWordWithoutAnySpaceBeforeTheRing"),
    ],
)
def test_a_match_far_into_a_text_is_in_view(text: str, shown: str) -> None:
    assert with_match_in_view(text, "ring", lambda part: len(part) <= 20) == shown
