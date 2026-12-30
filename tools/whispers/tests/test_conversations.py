from datetime import datetime

import pytest
from poetk_whispers.conversations import Conversations, split_at_matches

from poetk import ChatChannel, ChatMessage


def whisper(player: str, text: str) -> ChatMessage:
    return ChatMessage(
        timestamp=datetime(2026, 12, 29),
        channel=ChatChannel.WHISPER_RECEIVED,
        sender=player,
        text=text,
    )


@pytest.fixture
def conversations() -> Conversations:
    return Conversations(
        [whisper("Exile", "Hello"), whisper("Ranger", "hi"), whisper("Monk", "WTB")]
    )


def test_the_newest_conversation_is_first(conversations: Conversations) -> None:
    assert conversations.players == ["Monk", "Ranger", "Exile"]

    conversations.add(whisper("Ranger", "still there?"))

    assert conversations.players == ["Ranger", "Monk", "Exile"]
    texts = [whisper.text for whisper in conversations.whispers_with("Ranger")]
    assert texts == ["hi", "still there?"]


@pytest.mark.parametrize(
    ("query", "found"),
    [
        ("", ["Monk", "Ranger", "Exile"]),
        ("exi", ["Exile"]),
        ("wtb", ["Monk"]),
        ("H", ["Ranger", "Exile"]),
        ("nobody", []),
    ],
)
def test_search_looks_at_names_and_whispers(
    conversations: Conversations, query: str, found: list[str]
) -> None:
    assert conversations.search(query) == found


@pytest.mark.parametrize(
    ("query", "parts"),
    [
        ("", [("Ring (rare) ring", False)]),
        ("amulet", [("Ring (rare) ring", False)]),
        (
            "ring",
            [
                ("", False),
                ("Ring", True),
                (" (rare) ", False),
                ("ring", True),
                ("", False),
            ],
        ),
        ("(rare)", [("Ring ", False), ("(rare)", True), (" ring", False)]),
    ],
)
def test_split_at_matches(query: str, parts: list[tuple[str, bool]]) -> None:
    assert split_at_matches("Ring (rare) ring", query) == parts
