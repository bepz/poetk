"""Reading and parsing the game's client log file (``Client.txt``).

The game appends one line per entry: a prefix with the timestamp and some
metadata, followed by the message::

    2025/12/13 22:17:27 1438421 2caa22da [DEBUG Client 2428]
    Generating level 32 area "G2_12_2" with seed 348206764

(Both parts are on one line in the file.) Lines without this prefix are
continuations of multi-line debug entries and are ignored.

`ClientLog` follows the file and passes each new line to subscribers as a
`LogLine`. Lines poetk understands are also passed as a more specific event,
such as `AreaGenerated`.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path

CLIENT_LOG_CANDIDATES: tuple[Path, ...] = (
    Path(
        "C:/Program Files (x86)/Steam/steamapps/common/Path of Exile 2/logs/Client.txt"
    ),
    Path("C:/Program Files (x86)/Grinding Gear Games/Path of Exile 2/logs/Client.txt"),
)
"""Common locations of the PoE 2 client log, checked by `find_client_log`."""


@dataclass(frozen=True)
class LogEvent:
    """Base class of all events read from the client log."""

    timestamp: datetime


@dataclass(frozen=True)
class LogLine(LogEvent):
    """Any line of the client log. Published for every line."""

    message: str


@dataclass(frozen=True)
class AreaGenerated(LogEvent):
    """The game generated an area the player is about to enter.

    ``Generating level 32 area "G2_12_2" with seed 348206764``
    """

    area_id: str
    level: int
    seed: int


@dataclass(frozen=True)
class AreaEntered(LogEvent):
    """The player entered an area. Follows `AreaGenerated`.

    ``[SCENE] Set Source [Dreadnought Vanguard]``

    The game also logs ``(null)`` and ``(unknown)`` as sources while loading;
    those lines are not published as this event.
    """

    name: str


@dataclass(frozen=True)
class LevelUp(LogEvent):
    """A character in the area reached a new level.

    ``: Exile (Oracle) is now level 31``
    """

    character: str
    character_class: str
    level: int


@dataclass(frozen=True)
class CharacterSlain(LogEvent):
    """A character in the area died.

    ``: Exile has been slain.``
    """

    character: str


@dataclass(frozen=True)
class PlayerJoinedArea(LogEvent):
    """Another player joined the area.

    ``: Exile has joined the area.``
    """

    character: str


@dataclass(frozen=True)
class PlayerLeftArea(LogEvent):
    """Another player left the area.

    ``: Exile has left the area.``
    """

    character: str


class ChatChannel(Enum):
    """A chat channel, identified by the prefix of a chat line."""

    GLOBAL = "#"
    TRADE = "$"
    GUILD = "&"
    PARTY = "%"
    WHISPER_RECEIVED = "@From"
    WHISPER_SENT = "@To"


@dataclass(frozen=True)
class ChatMessage(LogEvent):
    """A chat message the player received or sent.

    ``#Exile: hello`` (global), ``@From Exile: hi`` (whisper received)
    """

    channel: ChatChannel
    sender: str
    text: str


@dataclass(frozen=True)
class GameFocusChanged(LogEvent):
    """The game window gained or lost focus.

    ``[WINDOW] Gained focus`` / ``[WINDOW] Lost focus``
    """

    focused: bool


@dataclass(frozen=True)
class AfkModeChanged(LogEvent):
    """The player's AFK mode was turned on or off.

    ``: AFK mode is now ON.`` / ``: AFK mode is now OFF.``
    """

    afk: bool


def find_client_log(
    candidates: Iterable[Path] = CLIENT_LOG_CANDIDATES,
) -> Path | None:
    """Return the first existing client log among ``candidates``, if any."""
    raise NotImplementedError


def parse_line(line: str) -> LogEvent | None:
    """Parse a line into a specific event, or `None` if it isn't recognised."""
    raise NotImplementedError


class ClientLog:
    """Follows the client log and publishes new lines as events.

    Only lines appended after the log was opened are published. Call `poll`
    regularly (poetk does this for you) to read and publish new lines.
    """

    def __init__(self, path: Path) -> None:
        """Open the client log at ``path`` and skip its existing content."""
        self.path = path

    def subscribe[E: LogEvent](
        self, event_type: type[E], handler: Callable[[E], None]
    ) -> Callable[[], None]:
        """Call ``handler`` for every new event of ``event_type``.

        Returns:
            A function that cancels the subscription.
        """
        raise NotImplementedError

    def poll(self) -> None:
        """Read lines appended since the last poll and publish them."""
        raise NotImplementedError
