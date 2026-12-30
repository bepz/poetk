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

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path

from poetk._handlers import Handlers

CLIENT_LOG_CANDIDATES: tuple[Path, ...] = (
    Path(
        "C:/Program Files (x86)/Steam/steamapps/common/Path of Exile 2/logs/Client.txt"
    ),
    Path("C:/Program Files (x86)/Grinding Gear Games/Path of Exile 2/logs/Client.txt"),
)
"""Common locations of the PoE 2 client log, checked by `find_client_log`."""


@dataclass(frozen=True, kw_only=True)
class LogEvent:
    """Base class of all events read from the client log.

    Events take keyword arguments only, e.g. in tests:
    ``AreaGenerated(timestamp=now, area_id="G1_1", level=1, seed=0)``. That
    way, events can get new fields without breaking code that creates them.
    """

    timestamp: datetime


@dataclass(frozen=True, kw_only=True)
class LogLine(LogEvent):
    """Any line of the client log. Published for every line."""

    message: str


@dataclass(frozen=True, kw_only=True)
class AreaGenerated(LogEvent):
    """The game generated an area the player is about to enter.

    ``Generating level 32 area "G2_12_2" with seed 348206764``
    """

    area_id: str
    level: int
    seed: int


@dataclass(frozen=True, kw_only=True)
class AreaEntered(LogEvent):
    """The player entered an area. Follows `AreaGenerated`.

    ``[SCENE] Set Source [Dreadnought Vanguard]``

    The game also logs ``(null)`` and ``(unknown)`` as sources while loading;
    those lines are not published as this event.
    """

    name: str


@dataclass(frozen=True, kw_only=True)
class LevelUp(LogEvent):
    """A character in the area reached a new level.

    ``: Exile (Oracle) is now level 31``
    """

    character: str
    character_class: str
    level: int


@dataclass(frozen=True, kw_only=True)
class CharacterSlain(LogEvent):
    """A character in the area died.

    ``: Exile has been slain.``
    """

    character: str


@dataclass(frozen=True, kw_only=True)
class PlayerJoinedArea(LogEvent):
    """Another player joined the area.

    ``: Exile has joined the area.``
    """

    character: str


@dataclass(frozen=True, kw_only=True)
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


@dataclass(frozen=True, kw_only=True)
class ChatMessage(LogEvent):
    """A chat message the player received or sent.

    ``#Exile: hello`` (global), ``@From Exile: hi`` (whisper received)
    """

    channel: ChatChannel
    sender: str
    text: str


@dataclass(frozen=True, kw_only=True)
class GameFocusChanged(LogEvent):
    """The game window gained or lost focus.

    ``[WINDOW] Gained focus`` / ``[WINDOW] Lost focus``
    """

    focused: bool


@dataclass(frozen=True, kw_only=True)
class AfkModeChanged(LogEvent):
    """The player's AFK mode was turned on or off.

    ``: AFK mode is now ON.`` / ``: AFK mode is now OFF.``
    """

    afk: bool


def find_client_log(
    candidates: Iterable[Path] = CLIENT_LOG_CANDIDATES,
) -> Path | None:
    """Return the first existing client log among ``candidates``, if any."""
    return next((path for path in candidates if path.is_file()), None)


_PREFIX = re.compile(
    r"(?P<timestamp>\d{4}/\d\d/\d\d \d\d:\d\d:\d\d) \d+ \w+ \[\w+ Client \d+\] "
    r"(?P<message>.*)"
)
_TIMESTAMP_FORMAT = "%Y/%m/%d %H:%M:%S"

_AREA_GENERATED = re.compile(
    r'Generating level (?P<level>\d+) area "(?P<area_id>[^"]+)" with seed (?P<seed>\d+)'
)
_AREA_ENTERED = re.compile(r"\[SCENE\] Set Source \[(?P<name>.+)\]")
_LOADING_SOURCES = {"(null)", "(unknown)"}
_LEVEL_UP = re.compile(
    r": (?P<character>\S+) \((?P<character_class>[^)]+)\) is now level (?P<level>\d+)"
)
_SLAIN = re.compile(r": (?P<character>\S+) has been slain\.")
_JOINED = re.compile(r": (?P<character>\S+) has joined the area\.")
_LEFT = re.compile(r": (?P<character>\S+) has left the area\.")
_CHAT = re.compile(r"(?P<channel>[#$&%]|@From |@To )(?P<sender>[^:]+): (?P<text>.*)")
_FOCUS = re.compile(r"\[WINDOW\] (?P<state>Gained|Lost) focus")
_AFK = re.compile(r": AFK mode is now (?P<state>ON|OFF)\.")


def parse_line(line: str) -> LogEvent | None:
    """Parse a line into a specific event, or `None` if it isn't recognised."""
    entry = _split_line(line)
    return _parse_message(*entry) if entry else None


def _split_line(line: str) -> tuple[datetime, str] | None:
    match = _PREFIX.fullmatch(line.rstrip("\r\n"))
    if match is None:
        return None
    timestamp = datetime.strptime(match["timestamp"], _TIMESTAMP_FORMAT)
    return timestamp, match["message"]


def _parse_message(timestamp: datetime, message: str) -> LogEvent | None:
    if match := _AREA_GENERATED.fullmatch(message):
        return AreaGenerated(
            timestamp=timestamp,
            area_id=match["area_id"],
            level=int(match["level"]),
            seed=int(match["seed"]),
        )
    if match := _AREA_ENTERED.fullmatch(message):
        if match["name"] in _LOADING_SOURCES:
            return None
        return AreaEntered(timestamp=timestamp, name=match["name"])
    if match := _LEVEL_UP.fullmatch(message):
        return LevelUp(
            timestamp=timestamp,
            character=match["character"],
            character_class=match["character_class"],
            level=int(match["level"]),
        )
    if match := _SLAIN.fullmatch(message):
        return CharacterSlain(timestamp=timestamp, character=match["character"])
    if match := _JOINED.fullmatch(message):
        return PlayerJoinedArea(timestamp=timestamp, character=match["character"])
    if match := _LEFT.fullmatch(message):
        return PlayerLeftArea(timestamp=timestamp, character=match["character"])
    if match := _CHAT.fullmatch(message):
        channel = ChatChannel(match["channel"].rstrip())
        return ChatMessage(
            timestamp=timestamp,
            channel=channel,
            sender=match["sender"],
            text=match["text"],
        )
    if match := _FOCUS.fullmatch(message):
        return GameFocusChanged(timestamp=timestamp, focused=match["state"] == "Gained")
    if match := _AFK.fullmatch(message):
        return AfkModeChanged(timestamp=timestamp, afk=match["state"] == "ON")
    return None


class ClientLog:
    """Follows the client log and publishes new lines as events.

    Only lines appended after the log was opened are published. Call `poll`
    regularly (poetk does this for you) to read and publish new lines.
    """

    def __init__(self, path: Path | None = None) -> None:
        """Follow the client log at ``path``. See `follow`."""
        self._handlers = Handlers[LogEvent]()
        self.follow(path)

    @property
    def path(self) -> Path | None:
        """The followed client log, or `None` if no log is followed."""
        return self._path

    def follow(self, path: Path | None) -> None:
        """Follow the client log at ``path`` instead, skipping its existing content.

        If the file doesn't exist yet, it is read from the start once it appears.
        `None` stops following any file.
        """
        self._path = path
        self._position = path.stat().st_size if path and path.exists() else 0
        self._partial_line = b""

    def subscribe[E: LogEvent](
        self, event_type: type[E], handler: Callable[[E], None]
    ) -> Callable[[], None]:
        """Call ``handler`` for every new event of ``event_type``.

        Returns:
            A function that cancels the subscription.
        """

        def handle_matching(event: LogEvent) -> None:
            if isinstance(event, event_type):
                handler(event)

        return self._handlers.add(handle_matching)

    def read_past_events[E: LogEvent](
        self, event_type: type[E], *, containing: str = ""
    ) -> list[E]:
        """Read the events of ``event_type`` that were logged before, oldest first.

        Those are the ones that subscribers didn't get, or got already: together
        with the events they get from now on, none is missing or there twice.

        Args:
            event_type: The events to read. `LogLine` isn't supported.
            containing: Only read lines with this text in them. The log can have
                millions of lines, and skipping most of them is a lot faster.
        """
        if self._path is None or not self._path.exists():
            return []
        wanted = containing.encode()
        events: list[E] = []
        unread = self._position - len(self._partial_line)
        with self._path.open("rb") as log:
            for line in log:
                unread -= len(line)
                if unread < 0:
                    break
                if wanted not in line:
                    continue
                event = parse_line(line.decode("utf-8", errors="replace"))
                if isinstance(event, event_type):
                    events.append(event)
        return events

    def poll(self) -> None:
        """Read lines appended since the last poll and publish them."""
        for line in self._read_new_lines():
            entry = _split_line(line)
            if entry is None:
                continue
            timestamp, message = entry
            self._handlers.call(LogLine(timestamp=timestamp, message=message))
            if event := _parse_message(*entry):
                self._handlers.call(event)

    def _read_new_lines(self) -> list[str]:
        if self._path is None or not self._path.exists():
            return []
        if self._path.stat().st_size < self._position:
            self._position = 0  # The file was truncated or replaced.

        with self._path.open("rb") as log:
            log.seek(self._position)
            data = self._partial_line + log.read()
            self._position = log.tell()

        *lines, self._partial_line = data.split(b"\n")
        return [line.decode("utf-8", errors="replace") for line in lines]
