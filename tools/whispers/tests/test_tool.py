from collections.abc import Iterator
from datetime import date, datetime
from importlib.metadata import entry_points
from pathlib import Path

import pytest
from poetk_whispers import history
from poetk_whispers.tool import Whispers
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QGuiApplication, QTextTable
from PySide6.QtWidgets import QPushButton, QTabBar
from pytestqt.qtbot import QtBot

from poetk import OverlayMode
from poetk.testing import ToolTester

MONDAY = datetime(2026, 12, 28, 22, 14, 5)
TUESDAY = datetime(2026, 12, 29, 3, 45, 43)


@pytest.fixture(autouse=True)
def today(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make it the day of `TUESDAY`."""
    monkeypatch.setattr(history, "today", TUESDAY.date)


@pytest.fixture
def tester(qapp: object, tmp_path: Path) -> Iterator[ToolTester[Whispers]]:
    tester = ToolTester(Whispers, tmp_path, tool_id="whispers")
    yield tester
    tester.stop()


@pytest.fixture
def tool(tester: ToolTester[Whispers]) -> Whispers:
    """The tool with two open conversations, that with Ranger shown."""
    tool = tester.start()
    tester.log("@From Exile: hello", at=MONDAY)
    tester.log("@From Ranger: hi", at=TUESDAY)
    tester.mode = OverlayMode.INTERACTIVE
    return tool


def lines(tool: Whispers) -> list[str]:
    """What the shown conversation says, a line for each cell that isn't empty."""
    return [line for line in tool.view.transcript.toPlainText().split("\n") if line]


def listed(tool: Whispers) -> list[str]:
    """The rows of the history."""
    rows = tool.view.history.list
    return [rows.item(row).text() for row in range(rows.count())]


def marked(tool: Whispers) -> list[str]:
    """The whispers that are highlighted in the shown conversation."""
    (table,) = tool.view.transcript.document().rootFrame().childFrames()
    assert isinstance(table, QTextTable)
    cells = [table.cellAt(row, 2) for row in range(table.rows())]
    return [
        cell.firstCursorPosition().block().text()
        for cell in cells
        if cell.format().background().style() is not Qt.BrushStyle.NoBrush
    ]


def click_tab(qtbot: QtBot, tool: Whispers, player: str) -> None:
    tabs = tool.view.tabs
    position = tabs.tabRect(tabs.players.index(player)).center()
    qtbot.mouseClick(tabs, Qt.MouseButton.LeftButton, pos=position)


def close_tab(tool: Whispers, player: str) -> None:
    tabs = tool.view.tabs
    button = tabs.tabButton(
        tabs.players.index(player), QTabBar.ButtonPosition.RightSide
    )
    assert isinstance(button, QPushButton)
    button.click()


def click_row(qtbot: QtBot, tool: Whispers, row: int) -> None:
    """Click a row of the history."""
    rows = tool.view.history.list
    position = rows.visualItemRect(rows.item(row)).center()
    qtbot.mouseClick(rows.viewport(), Qt.MouseButton.LeftButton, pos=position)


def click_in_history(qtbot: QtBot, tool: Whispers, text: str) -> None:
    """Click the row of the history that says ``text``."""
    click_row(qtbot, tool, listed(tool).index(text))


def test_is_registered_as_poetk_tool() -> None:
    (entry_point,) = entry_points(group="poetk.tools", name="whispers")

    assert entry_point.load() is Whispers


class TestTranscript:
    def test_shows_who_wrote_what_and_when(self, tester: ToolTester[Whispers]) -> None:
        tool = tester.start()

        tester.log("@From Exile: can you help?", at=MONDAY)
        tester.log("@To Exile: sure", at=MONDAY)
        tester.log("@To Exile: <b>invite</b> me", at=MONDAY)
        tester.log("@From Exile: thanks", at=TUESDAY)

        assert lines(tool) == [
            "Monday, 28 December 2026",
            *("22:14", "Exile", "can you help?"),
            *("22:14", "You", "sure"),
            "<b>invite</b> me",
            "Tuesday, 29 December 2026",
            *("03:45", "Exile", "thanks"),
        ]

    def test_items_are_in_brackets(self, tester: ToolTester[Whispers]) -> None:
        tool = tester.start()

        tester.log("@From Exile: Headhunter, Heavy Belt for <3 div?", at=MONDAY)

        assert "[Headhunter, Heavy Belt] for <3 div?" in lines(tool)

    def test_tooltip_has_the_full_time(self, tool: Whispers) -> None:
        text = tool.view.transcript.document().find("hi")

        assert text.charFormat().toolTip() == "2026-12-29 03:45:43"

    def test_starts_at_the_end_and_keeps_the_users_place(
        self, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        tester.show()
        for number in range(50):
            tester.log(f"@From Ranger: message {number}", at=TUESDAY)
        scroll_bar = tool.view.transcript.verticalScrollBar()
        assert scroll_bar.value() == scroll_bar.maximum() > 0

        scroll_bar.setValue(10)
        tester.log("@From Ranger: one more", at=TUESDAY)
        assert scroll_bar.value() == 10

        tester.mode = OverlayMode.PASSIVE
        tester.log("@From Ranger: and another", at=TUESDAY)
        tester.mode = OverlayMode.INTERACTIVE
        assert scroll_bar.value() == scroll_bar.maximum()


class TestTabs:
    def test_whispers_open_tabs_the_newest_first(self, tool: Whispers) -> None:
        assert tool.view.tabs.players == ["Ranger", "Exile"]
        assert tool.shown == "Ranger"
        assert not tool.view.shows_history

    def test_sent_whispers_open_tabs_too(
        self, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        tester.log("@To Monk: hello")

        assert tool.view.tabs.players == ["Monk", "Ranger", "Exile"]

    def test_other_chats_dont(
        self, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        tester.log("#Monk: anyone here?")

        assert tool.view.tabs.players == ["Ranger", "Exile"]

    def test_click_shows_the_conversation(self, qtbot: QtBot, tool: Whispers) -> None:
        click_tab(qtbot, tool, "Exile")

        assert tool.shown == "Exile"
        assert "hello" in lines(tool)

    def test_click_next_to_the_tabs_does_nothing(
        self, tester: ToolTester[Whispers], qtbot: QtBot, tool: Whispers
    ) -> None:
        tester.show()
        tabs = tool.view.tabs
        beside = QPoint(tabs.width() - 1, 5)

        qtbot.mouseClick(tabs, Qt.MouseButton.LeftButton, pos=beside)

        assert tool.shown == "Ranger"

    def test_new_whisper_doesnt_replace_what_the_user_reads(
        self, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        tester.log("@From Exile: are you there?")

        assert tool.view.tabs.players == ["Exile", "Ranger"]
        assert tool.view.tabs.currentIndex() == 1
        assert "hi" in lines(tool)

    def test_new_whisper_shows_while_playing(
        self, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        tester.mode = OverlayMode.PASSIVE

        tester.log("@From Exile: are you there?")

        assert tool.shown == "Exile"
        assert "are you there?" in lines(tool)

    @pytest.mark.parametrize(
        ("shown", "closed", "next_shown"),
        [
            ("Ranger", "Ranger", "Exile"),
            ("Exile", "Exile", "Ranger"),
            ("Exile", "Ranger", "Exile"),
        ],
        ids=["first", "last", "other"],
    )
    def test_closing_shows_the_tab_next_to_it(
        self, qtbot: QtBot, tool: Whispers, shown: str, closed: str, next_shown: str
    ) -> None:
        click_tab(qtbot, tool, shown)

        close_tab(tool, closed)

        assert tool.shown == next_shown
        assert closed not in tool.view.tabs.players

    def test_closed_tab_is_back_with_the_history_on_a_new_whisper(
        self, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        close_tab(tool, "Exile")
        tester.mode = OverlayMode.PASSIVE

        tester.log("@From Exile: me again")

        assert tool.view.tabs.players == ["Exile", "Ranger"]
        assert {"hello", "me again"} <= set(lines(tool))


class TestRestart:
    def test_first_start_opens_no_tabs(self, tester: ToolTester[Whispers]) -> None:
        tester.log("@From Exile: hello", at=MONDAY)

        tool = tester.start()

        assert tool.view.tabs.players == []
        assert tool.view.shows_history
        assert listed(tool) == ["Yesterday 28 December 2026", "22:14 Exile hello"]

    def test_closed_tabs_stay_closed(
        self, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        close_tab(tool, "Ranger")

        tool = tester.start()

        assert tool.view.tabs.players == ["Exile"]
        assert "hello" in lines(tool)

    def test_whispers_sent_while_poetk_was_closed_open_their_tab(
        self, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        close_tab(tool, "Ranger")
        close_tab(tool, "Exile")
        tester.stop()
        tester.log("@From Exile: are you there?", at=TUESDAY.replace(hour=5))

        tool = tester.start()

        assert tool.view.tabs.players == ["Exile"]
        assert {"hello", "are you there?"} <= set(lines(tool))


class TestHistory:
    def test_button_shows_it_and_a_tab_leaves_it(
        self, qtbot: QtBot, tool: Whispers
    ) -> None:
        tool.view.history_button.click()
        assert tool.view.shows_history

        click_tab(qtbot, tool, "Ranger")  # It is selected already.
        assert not tool.view.shows_history

    def test_lists_the_newest_whisper_of_each_player(
        self, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        tester.log("@To Ranger: bye", at=TUESDAY)

        assert listed(tool) == [
            *("Today", "03:45 Ranger You: bye"),
            *("Yesterday 28 December 2026", "22:14 Exile hello"),
        ]

    @pytest.mark.parametrize("clicked", ["Exile 1 match", "Yesterday hello"])
    def test_search_and_open(
        self,
        qtbot: QtBot,
        tester: ToolTester[Whispers],
        tool: Whispers,
        clicked: str,
    ) -> None:
        tester.show()
        close_tab(tool, "Exile")
        close_tab(tool, "Ranger")
        assert tool.view.shows_history

        tool.view.history.search.setText("HELLO")
        assert listed(tool) == ["Exile 1 match", "Yesterday hello"]
        click_in_history(qtbot, tool, clicked)

        assert tool.view.tabs.players == ["Exile"]
        assert not tool.view.shows_history
        assert "hello" in lines(tool)

    @pytest.mark.parametrize("found", ["message 0", "message 25", "message 49"])
    def test_a_found_whisper_is_in_view_and_highlighted(
        self,
        qtbot: QtBot,
        tester: ToolTester[Whispers],
        tool: Whispers,
        found: str,
    ) -> None:
        for number in range(50):
            tester.log(f"@From Monk: message {number}", at=TUESDAY)
        tester.show()
        for player in ("Monk", "Exile", "Ranger"):
            close_tab(tool, player)
        tool.view.history.search.setText(found)
        click_row(qtbot, tool, 1)

        transcript = tool.view.transcript
        line = transcript.cursorRect(transcript.document().find(found))
        assert transcript.viewport().rect().contains(line)
        assert marked(tool) == [found]

        place = transcript.verticalScrollBar().value()
        tester.log("@From Exile: hello again", at=TUESDAY)
        assert transcript.verticalScrollBar().value() == place
        assert marked(tool) == [found]

        click_tab(qtbot, tool, "Monk")
        assert marked(tool) == []

    def test_only_the_found_one_of_equal_whispers_is_highlighted(
        self, qtbot: QtBot, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        tester.log("@From Ranger: hi", at=TUESDAY)
        tester.show()
        tool.view.history_button.click()
        tool.view.history.search.setText("hi")
        click_row(qtbot, tool, 1)

        assert marked(tool) == ["hi"]

    def test_without_a_search_nothing_is_highlighted(
        self, qtbot: QtBot, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        tester.show()
        tool.view.history_button.click()

        click_in_history(qtbot, tool, "22:14 Exile hello")

        assert tool.shown == "Exile"
        assert marked(tool) == []

    def test_days_cant_be_clicked(
        self, qtbot: QtBot, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        tester.show()
        tool.view.history_button.click()

        click_in_history(qtbot, tool, "Today")

        assert tool.view.shows_history

    def test_a_new_day_shows_when_it_opens(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tester: ToolTester[Whispers],
        tool: Whispers,
    ) -> None:
        tester.show()
        monkeypatch.setattr(history, "today", lambda: date(2026, 12, 30))

        tool.view.history_button.click()

        assert listed(tool)[0] == "Yesterday 29 December 2026"

    def test_new_whispers_keep_the_users_place_and_a_search_starts_at_the_top(
        self, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        for number in range(50):
            tester.log(f"@From Player{number}: hi", at=TUESDAY)
        tester.show()
        tool.view.history_button.click()
        scroll_bar = tool.view.history.list.verticalScrollBar()

        scroll_bar.setValue(100)
        tester.log("@From Exile: one more", at=TUESDAY)
        assert scroll_bar.value() == 100

        tool.view.history.search.setText("hi")
        assert scroll_bar.value() == 0

    def test_long_whispers_are_cut_off(
        self, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        tester.log(f"@From Exile: {'many words ' * 50}", at=TUESDAY)
        tester.show()
        tool.view.history_button.click()
        rows = tool.view.history.list

        assert not rows.grab().isNull()
        assert rows.horizontalScrollBar().maximum() == 0

    def test_the_line_below_the_mouse_is_highlighted(
        self, qtbot: QtBot, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        tester.show()
        tool.view.history_button.click()
        rows = tool.view.history.list.viewport()
        line = tool.view.history.list.visualItemRect(tool.view.history.list.item(1))

        def background() -> QColor:
            return rows.grab(line).toImage().pixelColor(1, 1)

        before = background()
        qtbot.mouseMove(rows, line.center())

        assert background() != before


class TestButtons:
    def test_reply_leaves_the_writing_to_the_user(
        self, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        tool.view.reply.click()

        assert tester.chat_draft == "@Ranger "
        assert tester.chat == []

    def test_invite_and_visit_send_commands(
        self, tester: ToolTester[Whispers], tool: Whispers
    ) -> None:
        tool.view.invite.click()
        tool.view.hideout.click()

        assert tester.chat == ["/invite Ranger", "/hideout Ranger"]

    def test_copy_name(self, tool: Whispers) -> None:
        tool.view.copy.click()

        assert QGuiApplication.clipboard().text() == "Ranger"


def test_panel_shows_in_interactive_mode_only(
    tester: ToolTester[Whispers], tool: Whispers
) -> None:
    (panel,) = tester.panels
    assert not tester.frame(panel).isHidden()

    tester.mode = OverlayMode.PASSIVE

    assert tester.frame(panel).isHidden()
