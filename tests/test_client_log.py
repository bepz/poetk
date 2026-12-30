from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from poetk.client_log import (
    AfkModeChanged,
    AreaEntered,
    AreaGenerated,
    CharacterSlain,
    ChatChannel,
    ChatMessage,
    ClientLog,
    GameFocusChanged,
    LevelUp,
    LogEvent,
    LogLine,
    PlayerJoinedArea,
    PlayerLeftArea,
    find_client_log,
    parse_line,
)

TIMESTAMP = datetime(2025, 1, 12, 18, 3, 44)
PREFIX = "2025/01/12 18:03:44 1234567 cff945b9 [INFO Client 1844]"


@pytest.mark.parametrize(
    ("message", "event"),
    [
        (
            'Generating level 32 area "G2_12_2" with seed 348206764',
            AreaGenerated(
                timestamp=TIMESTAMP, area_id="G2_12_2", level=32, seed=348206764
            ),
        ),
        (
            "[SCENE] Set Source [Dreadnought Vanguard]",
            AreaEntered(timestamp=TIMESTAMP, name="Dreadnought Vanguard"),
        ),
        (
            ": Exile (Oracle) is now level 31",
            LevelUp(
                timestamp=TIMESTAMP,
                character="Exile",
                character_class="Oracle",
                level=31,
            ),
        ),
        (
            ": Exile has been slain.",
            CharacterSlain(timestamp=TIMESTAMP, character="Exile"),
        ),
        (
            ": Exile has joined the area.",
            PlayerJoinedArea(timestamp=TIMESTAMP, character="Exile"),
        ),
        (
            ": Exile has left the area.",
            PlayerLeftArea(timestamp=TIMESTAMP, character="Exile"),
        ),
        (
            "#Exile: anyone for the boss?",
            ChatMessage(
                timestamp=TIMESTAMP,
                channel=ChatChannel.GLOBAL,
                sender="Exile",
                text="anyone for the boss?",
            ),
        ),
        (
            "$Trader: WTS Heavy Belt: 1 ex",
            ChatMessage(
                timestamp=TIMESTAMP,
                channel=ChatChannel.TRADE,
                sender="Trader",
                text="WTS Heavy Belt: 1 ex",
            ),
        ),
        (
            "&Guildmate: hi",
            ChatMessage(
                timestamp=TIMESTAMP,
                channel=ChatChannel.GUILD,
                sender="Guildmate",
                text="hi",
            ),
        ),
        (
            "%Partymate: ready",
            ChatMessage(
                timestamp=TIMESTAMP,
                channel=ChatChannel.PARTY,
                sender="Partymate",
                text="ready",
            ),
        ),
        (
            "@From Buyer: Hi, I would like to buy your Heavy Belt",
            ChatMessage(
                timestamp=TIMESTAMP,
                channel=ChatChannel.WHISPER_RECEIVED,
                sender="Buyer",
                text="Hi, I would like to buy your Heavy Belt",
            ),
        ),
        (
            "@To Seller: thanks!",
            ChatMessage(
                timestamp=TIMESTAMP,
                channel=ChatChannel.WHISPER_SENT,
                sender="Seller",
                text="thanks!",
            ),
        ),
        ("[WINDOW] Gained focus", GameFocusChanged(timestamp=TIMESTAMP, focused=True)),
        ("[WINDOW] Lost focus", GameFocusChanged(timestamp=TIMESTAMP, focused=False)),
        (": AFK mode is now ON.", AfkModeChanged(timestamp=TIMESTAMP, afk=True)),
        (": AFK mode is now OFF.", AfkModeChanged(timestamp=TIMESTAMP, afk=False)),
    ],
)
def test_parse_line_recognises_event(message: str, event: LogEvent) -> None:
    assert parse_line(f"{PREFIX} {message}") == event


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(f"{PREFIX} Got Instance Details from login server", id="unknown"),
        pytest.param(f"{PREFIX} [SCENE] Set Source [(null)]", id="null-scene"),
        pytest.param(f"{PREFIX} [SCENE] Set Source [(unknown)]", id="unknown-scene"),
        pytest.param("action_id: 12345", id="continuation"),
        pytest.param("2025/01/12 18:03:44 ***** LOG FILE OPENING *****", id="opening"),
    ],
)
def test_parse_line_ignores_line(line: str) -> None:
    assert parse_line(line) is None


class TestClientLog:
    def test_publishes_every_new_line(
        self, client_log: ClientLog, write_log: Callable[[str], None]
    ) -> None:
        lines: list[LogLine] = []
        client_log.subscribe(LogLine, lines.append)

        write_log("Connecting to instance server")
        client_log.poll()

        assert lines == [
            LogLine(timestamp=TIMESTAMP, message="Connecting to instance server")
        ]

    def test_publishes_recognised_lines_as_specific_events(
        self, client_log: ClientLog, write_log: Callable[[str], None]
    ) -> None:
        areas: list[AreaGenerated] = []
        client_log.subscribe(AreaGenerated, areas.append)

        write_log("Connecting to instance server")
        write_log('Generating level 32 area "G2_12_2" with seed 348206764')
        client_log.poll()

        assert [area.area_id for area in areas] == ["G2_12_2"]

    def test_base_class_subscribers_receive_all_events(
        self, client_log: ClientLog, write_log: Callable[[str], None]
    ) -> None:
        events: list[LogEvent] = []
        client_log.subscribe(LogEvent, events.append)

        write_log('Generating level 32 area "G2_12_2" with seed 348206764')
        client_log.poll()

        assert [type(event) for event in events] == [LogLine, AreaGenerated]

    def test_ignores_continuation_lines(
        self,
        client_log: ClientLog,
        client_log_path: Path,
    ) -> None:
        lines: list[LogLine] = []
        client_log.subscribe(LogLine, lines.append)

        with client_log_path.open("a", encoding="utf-8") as log:
            log.write("action_id: 12345\n")
        client_log.poll()

        assert lines == []

    def test_skips_lines_written_before_opening(
        self, client_log_path: Path, write_log: Callable[[str], None]
    ) -> None:
        write_log("Old session")
        client_log = ClientLog(client_log_path)
        lines: list[LogLine] = []
        client_log.subscribe(LogLine, lines.append)

        write_log("New session")
        client_log.poll()

        assert [line.message for line in lines] == ["New session"]

    def test_cancelled_subscription_receives_nothing(
        self, client_log: ClientLog, write_log: Callable[[str], None]
    ) -> None:
        lines: list[LogLine] = []
        cancel = client_log.subscribe(LogLine, lines.append)

        cancel()
        write_log("Connecting to instance server")
        client_log.poll()

        assert lines == []

    def test_failing_subscriber_does_not_stop_the_others(
        self, client_log: ClientLog, write_log: Callable[[str], None], qtbot: QtBot
    ) -> None:
        def fail(line: LogLine) -> None:
            raise RuntimeError("broken tool")

        lines: list[LogLine] = []
        client_log.subscribe(LogLine, fail)
        client_log.subscribe(LogLine, lines.append)

        write_log("Connecting to instance server")
        write_log("Connected to instance server")
        with qtbot.capture_exceptions() as errors:
            client_log.poll()

        assert [line.message for line in lines] == [
            "Connecting to instance server",
            "Connected to instance server",
        ]
        assert len(errors) == 2


class TestPastEvents:
    def test_are_those_that_subscribers_dont_get(
        self, client_log: ClientLog, write_log: Callable[[str], None]
    ) -> None:
        write_log("@From Exile: before")
        client_log.follow(client_log.path)
        messages: list[ChatMessage] = []
        client_log.subscribe(ChatMessage, messages.append)
        write_log("@From Exile: after")

        past = client_log.read_past_events(ChatMessage)
        client_log.poll()

        assert [message.text for message in past] == ["before"]
        assert [message.text for message in messages] == ["after"]

    def test_can_be_narrowed_down(
        self, client_log: ClientLog, write_log: Callable[[str], None]
    ) -> None:
        write_log("#Exile: hello")
        write_log("@From Exile: hi")
        write_log(": Exile has been slain.")
        client_log.poll()

        whispers = client_log.read_past_events(ChatMessage, containing="] @")

        assert [message.text for message in whispers] == ["hi"]
        assert len(client_log.read_past_events(ChatMessage)) == 2

    def test_without_file_there_are_none(self, tmp_path: Path) -> None:
        missing = ClientLog(tmp_path / "Client.txt")

        assert ClientLog().read_past_events(LevelUp) == []
        assert missing.read_past_events(LevelUp) == []


class TestFindClientLog:
    def test_returns_first_existing_candidate(self, tmp_path: Path) -> None:
        steam = tmp_path / "steam" / "Client.txt"
        standalone = tmp_path / "standalone" / "Client.txt"
        standalone.parent.mkdir()
        standalone.touch()

        assert find_client_log([steam, standalone]) == standalone

    def test_returns_none_if_no_candidate_exists(self, tmp_path: Path) -> None:
        assert find_client_log([tmp_path / "Client.txt"]) is None


class TestFollowingFiles:
    def test_half_written_line_is_published_once_complete(
        self, client_log: ClientLog, client_log_path: Path
    ) -> None:
        lines: list[LogLine] = []
        client_log.subscribe(LogLine, lines.append)

        with client_log_path.open("a", encoding="utf-8") as log:
            log.write(f"{PREFIX} Connecting")
            log.flush()
            client_log.poll()
            log.write(" to instance server\n")
        client_log.poll()

        assert [line.message for line in lines] == ["Connecting to instance server"]

    def test_windows_line_endings_are_stripped(
        self, client_log: ClientLog, client_log_path: Path
    ) -> None:
        lines: list[LogLine] = []
        client_log.subscribe(LogLine, lines.append)

        client_log_path.write_bytes(f"{PREFIX} [WINDOW] Lost focus\r\n".encode())
        client_log.poll()

        assert [line.message for line in lines] == ["[WINDOW] Lost focus"]

    def test_truncated_file_is_read_from_the_start(
        self, client_log_path: Path, write_log: Callable[[str], None]
    ) -> None:
        write_log("Old session with a long message")
        client_log = ClientLog(client_log_path)
        lines: list[LogLine] = []
        client_log.subscribe(LogLine, lines.append)

        client_log_path.write_text("")
        write_log("New")
        client_log.poll()

        assert [line.message for line in lines] == ["New"]

    def test_file_created_later_is_read_from_the_start(self, tmp_path: Path) -> None:
        path = tmp_path / "Client.txt"
        client_log = ClientLog(path)
        lines: list[LogLine] = []
        client_log.subscribe(LogLine, lines.append)

        client_log.poll()
        path.write_text(f"{PREFIX} First line\n")
        client_log.poll()

        assert [line.message for line in lines] == ["First line"]

    def test_follow_switches_to_another_file(
        self, client_log: ClientLog, tmp_path: Path
    ) -> None:
        other = tmp_path / "Other.txt"
        other.write_text(f"{PREFIX} Existing line\n")
        lines: list[LogLine] = []
        client_log.subscribe(LogLine, lines.append)

        client_log.follow(other)
        with other.open("a") as log:
            log.write(f"{PREFIX} New line\n")
        client_log.poll()

        assert client_log.path == other
        assert [line.message for line in lines] == ["New line"]

    def test_without_file_poll_does_nothing(self) -> None:
        client_log = ClientLog()
        lines: list[LogLine] = []
        client_log.subscribe(LogLine, lines.append)

        client_log.poll()

        assert client_log.path is None
        assert lines == []
