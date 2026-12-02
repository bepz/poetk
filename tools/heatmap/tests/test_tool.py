from collections.abc import Callable, Iterator, Set
from importlib.metadata import entry_points
from pathlib import Path
from typing import Any

import pytest
from poetk_heatmap import tool as tool_module
from poetk_heatmap.panel import summary
from poetk_heatmap.recording import Button, Recording
from poetk_heatmap.storage import RecordingFile
from poetk_heatmap.tool import RECORDING_FILE_NAME, Heatmap, HeatmapConfig
from poetk_heatmap.view import Part
from PySide6.QtCore import QPoint
from PySide6.QtGui import QGuiApplication
from pytestqt.qtbot import QtBot

from poetk import OverlayMode
from poetk.testing import ConfigSection, FakeHotkeys, Overlay, ToolTester

type StartTool = Callable[[], Heatmap]


class FakeMouse:
    """A mouse the test moves and clicks, starting in the middle of the screen."""

    def __init__(self) -> None:
        screen = QGuiApplication.primaryScreen()
        assert screen is not None
        self.screen = screen.geometry()
        self.at = self.screen.center()
        self.down: Set[Button] = frozenset()

    def position(self) -> QPoint:
        return self.at

    def pressed(self) -> Set[Button]:
        return self.down


@pytest.fixture
def mouse(qapp: object, monkeypatch: pytest.MonkeyPatch) -> FakeMouse:
    mouse = FakeMouse()
    monkeypatch.setattr(tool_module, "create_mouse", lambda: mouse)
    # Catch up and save at once, instead of after a second or half a minute.
    monkeypatch.setattr(tool_module, "REFRESH_MS", 5)
    monkeypatch.setattr(tool_module, "SAVE_MS", 5)
    return mouse


@pytest.fixture
def tester(mouse: FakeMouse, tmp_path: Path) -> Iterator[ToolTester[Heatmap]]:
    tester = ToolTester(Heatmap, tmp_path, tool_id="heatmap")
    yield tester
    tester.stop()


@pytest.fixture
def start_tool(tester: ToolTester[Heatmap]) -> StartTool:
    """Start the tool, as poetk does. Can start it again, like a restart."""
    return tester.start


@pytest.fixture
def heatmap(start_tool: StartTool) -> Heatmap:
    return start_tool()


@pytest.fixture
def overlay(tester: ToolTester[Heatmap]) -> Overlay:
    return tester.overlay


@pytest.fixture
def hotkeys(tester: ToolTester[Heatmap]) -> FakeHotkeys:
    return tester.hotkeys


@pytest.fixture
def config(tester: ToolTester[Heatmap]) -> ConfigSection[Any]:
    return tester.config


@pytest.fixture
def saved_recording(tester: ToolTester[Heatmap]) -> RecordingFile:
    return RecordingFile(tester.data_dir / RECORDING_FILE_NAME)


def saved_moves(saved_recording: RecordingFile) -> int:
    """How many moves the saved recording counted, 0 without one."""
    recording = saved_recording.load()
    return 0 if recording is None else recording.moves


def play(heatmap: Heatmap, mouse: FakeMouse) -> None:
    """Move the mouse right by a bit, and click both buttons."""
    heatmap.recorder.sample()
    mouse.at = mouse.at + QPoint(40, 0)
    mouse.down = frozenset(Button)
    heatmap.recorder.sample()
    mouse.down = frozenset()
    heatmap.recorder.sample()


def test_is_registered_as_poetk_tool() -> None:
    (entry_point,) = entry_points(group="poetk.tools", name="heatmap")

    assert entry_point.load() is Heatmap


class TestRecording:
    def test_records_while_the_game_has_focus(self, heatmap: Heatmap) -> None:
        assert heatmap.recorder.is_running

    def test_pauses_while_the_game_has_no_focus(
        self, heatmap: Heatmap, overlay: Overlay
    ) -> None:
        overlay.set_game_focused(False)
        assert not heatmap.recorder.is_running

        overlay.set_game_focused(True)
        assert heatmap.recorder.is_running

    def test_pauses_in_interactive_mode(
        self, heatmap: Heatmap, overlay: Overlay
    ) -> None:
        overlay.set_mode(OverlayMode.INTERACTIVE)
        assert not heatmap.recorder.is_running

        overlay.set_mode(OverlayMode.PASSIVE)
        assert heatmap.recorder.is_running

    def test_losing_focus_in_interactive_mode_keeps_it_paused(
        self, heatmap: Heatmap, overlay: Overlay
    ) -> None:
        overlay.set_mode(OverlayMode.INTERACTIVE)

        overlay.set_game_focused(False)

        assert not heatmap.recorder.is_running

    def test_panel_counts_moves_and_clicks(
        self, heatmap: Heatmap, mouse: FakeMouse, qtbot: QtBot
    ) -> None:
        play(heatmap, mouse)

        expected = "1 move · 1 left click · 1 right click"
        qtbot.waitUntil(lambda: heatmap.summary.text() == expected)

    def test_recording_is_saved_and_continues_after_a_restart(
        self,
        heatmap: Heatmap,
        mouse: FakeMouse,
        saved_recording: RecordingFile,
        start_tool: StartTool,
        qtbot: QtBot,
    ) -> None:
        play(heatmap, mouse)

        qtbot.waitUntil(lambda: saved_moves(saved_recording) == 1)
        restarted = start_tool()
        assert restarted.recorder.recording.moves == 1

    def test_pausing_saves_right_away(
        self,
        start_tool: StartTool,
        mouse: FakeMouse,
        overlay: Overlay,
        saved_recording: RecordingFile,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(tool_module, "SAVE_MS", 60_000)  # Only pausing saves.
        heatmap = start_tool()
        play(heatmap, mouse)

        overlay.set_game_focused(False)

        assert saved_moves(saved_recording) == 1

    def test_grid_fits_the_screen(self, heatmap: Heatmap, mouse: FakeMouse) -> None:
        recording = heatmap.recorder.recording

        expected = Recording.for_screen(mouse.screen.width(), mouse.screen.height())
        assert (recording.columns, recording.rows) == (
            expected.columns,
            expected.rows,
        )


class TestShowing:
    def test_heatmap_is_hidden_at_first(
        self, heatmap: Heatmap, overlay: Overlay
    ) -> None:
        assert overlay.layers == [heatmap.view]
        assert heatmap.view.isHidden()
        assert not heatmap.controls.show_heatmap.isChecked()

    def test_show_heatmap_shows_it_and_is_remembered(
        self, heatmap: Heatmap, start_tool: StartTool
    ) -> None:
        heatmap.controls.show_heatmap.click()

        assert not heatmap.view.isHidden()
        restarted = start_tool()
        assert not restarted.view.isHidden()
        assert restarted.controls.show_heatmap.isChecked()

    def test_shown_heatmap_follows_the_recording(
        self, heatmap: Heatmap, mouse: FakeMouse, qtbot: QtBot
    ) -> None:
        heatmap.controls.show_heatmap.click()

        play(heatmap, mouse)

        qtbot.waitUntil(lambda: heatmap.summary.text().startswith("1 move"))
        assert heatmap.view.parts == set(Part)

    def test_unticked_parts_hide_and_are_remembered(
        self, heatmap: Heatmap, start_tool: StartTool
    ) -> None:
        heatmap.controls.parts[Part.LEFT_CLICKS].click()

        assert heatmap.view.parts == {Part.MOVEMENT, Part.RIGHT_CLICKS}
        restarted = start_tool()
        assert restarted.parts == {Part.MOVEMENT, Part.RIGHT_CLICKS}
        assert not restarted.controls.parts[Part.LEFT_CLICKS].isChecked()

    def test_controls_show_in_interactive_mode_only(
        self, heatmap: Heatmap, overlay: Overlay
    ) -> None:
        assert heatmap.controls.isHidden()

        overlay.set_mode(OverlayMode.INTERACTIVE)

        assert not heatmap.controls.isHidden()
        assert not heatmap.summary.isHidden()

    def test_panel_has_its_icon(self, heatmap: Heatmap, overlay: Overlay) -> None:
        [panel] = overlay.panels

        assert panel.icon is not None
        assert panel.icon.is_file()


class TestReset:
    @pytest.fixture
    def played(self, heatmap: Heatmap, mouse: FakeMouse, overlay: Overlay) -> Heatmap:
        play(heatmap, mouse)
        overlay.set_mode(OverlayMode.INTERACTIVE)
        heatmap.controls.reset.click()
        return heatmap

    def test_reset_asks_then_starts_over(
        self, played: Heatmap, saved_recording: RecordingFile
    ) -> None:
        assert played.controls.resetting

        played.controls.confirm_reset.click()

        assert not played.controls.resetting
        assert played.recorder.recording.is_empty
        assert saved_moves(saved_recording) == 0
        assert played.summary.text() == summary(played.recorder.recording)

    def test_reset_can_be_cancelled(self, played: Heatmap) -> None:
        played.controls.cancel_reset.click()

        assert not played.controls.resetting
        assert played.recorder.recording.moves == 1

    def test_passive_mode_stops_asking(self, played: Heatmap, overlay: Overlay) -> None:
        overlay.set_mode(OverlayMode.PASSIVE)

        assert not played.controls.resetting


class TestHotkey:
    def test_hotkey_shows_and_hides_the_heatmap(
        self,
        config: ConfigSection[HeatmapConfig],
        heatmap: Heatmap,
        hotkeys: FakeHotkeys,
    ) -> None:
        config.update(HeatmapConfig(toggle_hotkey="Ctrl+F9"))

        hotkeys.press("Ctrl+F9")
        assert not heatmap.view.isHidden()
        assert heatmap.controls.show_heatmap.isChecked()

        hotkeys.press("Ctrl+F9")
        assert heatmap.view.isHidden()

    def test_no_hotkey_by_default(self, heatmap: Heatmap, hotkeys: FakeHotkeys) -> None:
        assert hotkeys.handlers == {}

    def test_changed_hotkey_replaces_the_old_one(
        self,
        config: ConfigSection[HeatmapConfig],
        heatmap: Heatmap,
        hotkeys: FakeHotkeys,
    ) -> None:
        config.update(HeatmapConfig(toggle_hotkey="Ctrl+F9"))

        config.update(HeatmapConfig(toggle_hotkey="Ctrl+F10"))

        assert set(hotkeys.handlers) == {"Ctrl+F10"}

    def test_unusable_hotkey_is_reported(
        self,
        config: ConfigSection[HeatmapConfig],
        heatmap: Heatmap,
        hotkeys: FakeHotkeys,
    ) -> None:
        config.update(HeatmapConfig(toggle_hotkey="Ctrl+Shift+Space"))

        assert hotkeys.handlers == {}
        assert heatmap.controls.hotkey_problem.text() == (
            "Show/hide hotkey: The shortcut 'Ctrl+Shift+Space' is already in use."
        )

    def test_cleared_hotkey_is_removed(
        self,
        config: ConfigSection[HeatmapConfig],
        heatmap: Heatmap,
        hotkeys: FakeHotkeys,
    ) -> None:
        config.update(HeatmapConfig(toggle_hotkey="Ctrl+F9"))

        config.update(HeatmapConfig())

        assert hotkeys.handlers == {}
