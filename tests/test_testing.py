from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest
from pydantic import BaseModel
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QImage
from pytestqt.qtbot import QtBot

from poetk import Action, AreaGenerated, OverlayMode, Tool
from poetk.hotkeys import HotkeyError
from poetk.leagues import League
from poetk.testing import LOG_TIME, FakeHotkeys, ToolTester


class RecorderConfig(BaseModel):
    shortcut: str = "Ctrl+F1"


class Recorder(Tool[RecorderConfig]):
    """Records what poetk tells it."""

    name = "Recorder"
    config_model = RecorderConfig

    def start(self) -> None:
        self.areas: list[AreaGenerated] = []
        self.presses = 0
        self.modes: list[OverlayMode] = []
        self.stopped = False
        self.context.panel.add_label("recording")
        self.focus: list[bool] = []
        self.context.on_game_focus_changed(self.focus.append)
        self.context.subscribe(AreaGenerated, self.areas.append)
        self.context.on_mode_changed(self.modes.append)
        self.context.add_hotkey(self.context.config.shortcut, self._press)
        (self.context.data_dir / "started").touch()

    def stop(self) -> None:
        self.stopped = True

    def _press(self) -> None:
        self.presses += 1


@pytest.fixture
def tester(qapp: object, tmp_path: Path) -> Iterator[ToolTester[Recorder]]:
    tester = ToolTester(Recorder, tmp_path, tool_id="recorder")
    yield tester
    tester.stop()


def test_runs_the_tool_with_its_own_files(
    tester: ToolTester[Recorder], tmp_path: Path
) -> None:
    tool = tester.start()

    assert tester.tool is tool
    assert (tmp_path / "tools" / "recorder" / "started").is_file()
    assert [panel.key for panel in tester.panels] == [None]


def test_log_lines_become_events(tester: ToolTester[Recorder]) -> None:
    tool = tester.start()

    tester.log('Generating level 1 area "G1_1" with seed 1')
    tester.log(
        'Generating level 2 area "G1_2" with seed 2', at=datetime(2026, 1, 1, 12)
    )

    assert [(area.timestamp, area.area_id) for area in tool.areas] == [
        (LOG_TIME, "G1_1"),
        (datetime(2026, 1, 1, 12), "G1_2"),
    ]


def test_hotkeys_are_pressed_by_the_test(tester: ToolTester[Recorder]) -> None:
    tool = tester.start()

    tester.hotkeys.press("Ctrl+F1")

    assert tool.presses == 1


def test_actions_are_shared_with_other_tools(tester: ToolTester[Recorder]) -> None:
    tool = tester.start()
    tester.actions.add(Action("other.reset", "Other", "Reset", lambda: None))
    tool.context.add_action("shortcut", tool._press)

    tester.run_action("shortcut")

    assert tool.presses == 1
    ids = [action.id for action in tool.context.actions]
    assert ids == ["other.reset", "recorder.shortcut"]


def test_mode_changes_reach_the_tool(tester: ToolTester[Recorder]) -> None:
    tool = tester.start()

    tester.mode = OverlayMode.INTERACTIVE

    assert tester.mode is OverlayMode.INTERACTIVE
    assert tool.modes == [OverlayMode.INTERACTIVE]


def test_options_reach_the_tool(tester: ToolTester[Recorder]) -> None:
    tester.config = RecorderConfig(shortcut="Ctrl+F2")

    tester.start()
    tester.hotkeys.press("Ctrl+F2")

    assert tester.tool is not None
    assert tester.tool.presses == 1
    assert tester.config == RecorderConfig(shortcut="Ctrl+F2")


def test_game_focus_changes_reach_the_tool(tester: ToolTester[Recorder]) -> None:
    tool = tester.start()

    tester.game_focused = False

    assert not tester.game_focused
    assert tool.focus == [False]


def test_league_changes_reach_the_tool(tester: ToolTester[Recorder]) -> None:
    tool = tester.start()
    leagues: list[str] = []
    tool.context.on_league_changed(lambda league: leagues.append(league.name))

    tester.league = League(id="Standard", name="Standard")

    assert tester.league.is_permanent
    assert leagues == ["Standard"]


def test_panels_are_the_tools_panels(tester: ToolTester[Recorder]) -> None:
    tool = tester.start()

    editor = tool.context.add_panel("editor", "Editor")

    assert tester.panels == [tool.context.panel, editor]
    assert editor.key == "editor"


def test_frame_shows_the_panel_on_the_overlay(
    tester: ToolTester[Recorder], qtbot: QtBot
) -> None:
    tool = tester.start()

    tester.show()

    frame = tester.frame(tool.context.panel)
    assert frame.isVisible()
    assert frame.window().isVisible()


def test_resize_is_like_the_user_resizing(
    tester: ToolTester[Recorder], qtbot: QtBot
) -> None:
    tool = tester.start()
    tester.show()

    tester.resize(tool.context.panel, (300, 200))

    assert tester.frame(tool.context.panel).size() == QSize(300, 200)


def test_start_again_is_a_restart(tester: ToolTester[Recorder]) -> None:
    first = tester.start()

    second = tester.start()

    assert first.stopped
    assert second is not first
    assert len(tester.panels) == 1
    assert list(tester.hotkeys.handlers) == ["Ctrl+F1"]


def test_stop_cleans_up(tester: ToolTester[Recorder]) -> None:
    tool = tester.start()

    tester.stop()
    tester.stop()

    assert tool.stopped
    assert tester.tool is None
    assert tester.panels == []
    assert tester.hotkeys.handlers == {}


def test_taken_shortcuts_cant_be_added() -> None:
    hotkeys = FakeHotkeys()

    with pytest.raises(HotkeyError, match="already in use"):
        hotkeys.add("Ctrl+Shift+Space", lambda: None)


def test_the_screen_is_qts_unless_the_test_sets_one(
    tester: ToolTester[Recorder],
) -> None:
    tool = tester.start()

    assert tester.screen is None
    assert tool.context.grab_screen().size() == QSize(800, 800)


def test_the_tool_grabs_the_screen_that_the_test_sets(
    tester: ToolTester[Recorder],
) -> None:
    screen = QImage(300, 240, QImage.Format.Format_RGB32)
    screen.fill(QColor("gold"))
    screen.setDevicePixelRatio(1.5)
    tester.screen = screen
    tool = tester.start()

    whole = tool.context.grab_screen()
    part = tool.context.grab_screen((10, 20, 30, 40))

    assert whole.size() == QSize(300, 240)
    assert (part.size(), part.devicePixelRatio()) == (QSize(45, 60), 1.5)
    assert part.pixelColor(0, 0) == QColor("gold")


def test_the_tool_writes_into_the_chat(tester: ToolTester[Recorder]) -> None:
    tool = tester.start()
    tester.mode = OverlayMode.INTERACTIVE

    tool.context.write_to_chat("/hideout")
    tool.context.write_to_chat("@Exile ", send=False)

    assert tester.chat == ["/hideout"]
    assert tester.chat_draft == "@Exile "
    assert tester.mode is OverlayMode.PASSIVE  # The game gets the keys.


def test_the_chat_needs_the_games_focus(tester: ToolTester[Recorder]) -> None:
    tool = tester.start()
    tester.game_focused = False

    tool.context.write_to_chat("/hideout")

    assert tester.chat == []
