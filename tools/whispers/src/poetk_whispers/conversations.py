"""The whispers of the client log, as one conversation per player."""

import re
from collections.abc import Iterable, Sequence

from poetk import ChatChannel, ChatMessage

WHISPER_MARK = "] @"
"""What every line of the client log with a whisper has in it."""

_WHISPER_CHANNELS = {ChatChannel.WHISPER_RECEIVED, ChatChannel.WHISPER_SENT}


def is_whisper(message: ChatMessage) -> bool:
    """Whether ``message`` is a whisper, received or sent."""
    return message.channel in _WHISPER_CHANNELS


def is_own(whisper: ChatMessage) -> bool:
    """Whether the user sent ``whisper``. Its sender is who it went to then."""
    return whisper.channel is ChatChannel.WHISPER_SENT


def is_match(text: str, query: str) -> bool:
    """Whether ``text`` contains ``query``, in upper or lower case."""
    return _pattern(query).search(text) is not None


def split_at_matches(text: str, query: str) -> Sequence[tuple[str, bool]]:
    """The parts of ``text``, each with whether it matches ``query``.

    They alternate, and the first one, which may be empty, doesn't match.
    """
    if not query:
        return [(text, False)]
    parts = _pattern(query).split(text)
    return [(part, index % 2 == 1) for index, part in enumerate(parts)]


def _pattern(query: str) -> re.Pattern[str]:
    # The group makes `split` keep the matches.
    return re.compile(f"({re.escape(query)})", re.IGNORECASE)


class Conversations:
    """What the user and other players whispered to each other."""

    def __init__(self, whispers: Iterable[ChatMessage]) -> None:
        """Sort ``whispers``, oldest first, by player."""
        self._whispers: dict[str, list[ChatMessage]] = {}
        for whisper in whispers:
            self.add(whisper)

    @property
    def players(self) -> Sequence[str]:
        """The players with a conversation, the one with the newest whisper first."""
        return list(reversed(self._whispers))

    def add(self, whisper: ChatMessage) -> None:
        """Add ``whisper``, the newest one."""
        # Adding the player anew makes them the last in the dict.
        whispers = self._whispers.pop(whisper.sender, [])
        self._whispers[whisper.sender] = [*whispers, whisper]

    def whispers_with(self, player: str) -> Sequence[ChatMessage]:
        """The conversation with ``player``, oldest whisper first."""
        return self._whispers[player]

    def search(self, query: str) -> Sequence[str]:
        """The `players` whose name or conversation contains ``query``."""
        return [
            player
            for player in self.players
            if is_match(player, query)
            or any(is_match(whisper.text, query) for whisper in self._whispers[player])
        ]
