"""The whispers of the client log, as one conversation per player."""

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
        wanted = query.casefold()
        return [
            player
            for player in self.players
            if wanted in player.casefold()
            or any(
                wanted in whisper.text.casefold() for whisper in self._whispers[player]
            )
        ]
