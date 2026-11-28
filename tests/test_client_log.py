from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import pytest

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
            AreaGenerated(TIMESTAMP, area_id="G2_12_2", level=32, seed=348206764),
        ),
        (
            "[SCENE] Set Source [Dreadnought Vanguard]",
            AreaEntered(TIMESTAMP, name="Dreadnought Vanguard"),
        ),
        (
            ": Exile (Oracle) is now level 31",
            LevelUp(TIMESTAMP, character="Exile", character_class="Oracle", level=31),
        ),
        (
            ": Exile has been slain.",
            CharacterSlain(TIMESTAMP, character="Exile"),
        ),
        (
            ": Exile has joined the area.",
            PlayerJoinedArea(TIMESTAMP, character="Exile"),
        ),
        (
            ": Exile has left the area.",
            PlayerLeftArea(TIMESTAMP, character="Exile"),
        ),
        (
            "#Exile: anyone for the boss?",
            ChatMessage(TIMESTAMP, ChatChannel.GLOBAL, "Exile", "anyone for the boss?"),
        ),
        (
            "$Trader: WTS Heavy Belt: 1 ex",
            ChatMessage(TIMESTAMP, ChatChannel.TRADE, "Trader", "WTS Heavy Belt: 1 ex"),
        ),
        (
            "&Guildmate: hi",
            ChatMessage(TIMESTAMP, ChatChannel.GUILD, "Guildmate", "hi"),
        ),
        (
            "%Partymate: ready",
            ChatMessage(TIMESTAMP, ChatChannel.PARTY, "Partymate", "ready"),
        ),
        (
            "@From Buyer: Hi, I would like to buy your Heavy Belt",
            ChatMessage(
                TIMESTAMP,
                ChatChannel.WHISPER_RECEIVED,
                "Buyer",
                "Hi, I would like to buy your Heavy Belt",
            ),
        ),
        (
            "@To Seller: thanks!",
            ChatMessage(TIMESTAMP, ChatChannel.WHISPER_SENT, "Seller", "thanks!"),
        ),
        ("[WINDOW] Gained focus", GameFocusChanged(TIMESTAMP, focused=True)),
        ("[WINDOW] Lost focus", GameFocusChanged(TIMESTAMP, focused=False)),
        (": AFK mode is now ON.", AfkModeChanged(TIMESTAMP, afk=True)),
        (": AFK mode is now OFF.", AfkModeChanged(TIMESTAMP, afk=False)),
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


class TestFindClientLog:
    def test_returns_first_existing_candidate(self, tmp_path: Path) -> None:
        steam = tmp_path / "steam" / "Client.txt"
        standalone = tmp_path / "standalone" / "Client.txt"
        standalone.parent.mkdir()
        standalone.touch()

        assert find_client_log([steam, standalone]) == standalone

    def test_returns_none_if_no_candidate_exists(self, tmp_path: Path) -> None:
        assert find_client_log([tmp_path / "Client.txt"]) is None
