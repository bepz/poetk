from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest
from pydantic import BaseModel

from poetk import AreaGenerated, OverlayMode, Tool
from poetk.hotkeys import HotkeyError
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
    assert [panel.id for panel in tester.overlay.panels] == ["recorder"]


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


def test_mode_changes_reach_the_tool(tester: ToolTester[Recorder]) -> None:
    tool = tester.start()

    tester.mode = OverlayMode.INTERACTIVE

    assert tester.mode is OverlayMode.INTERACTIVE
    assert tool.modes == [OverlayMode.INTERACTIVE]


def test_options_reach_the_tool(tester: ToolTester[Recorder]) -> None:
    tester.config.update(RecorderConfig(shortcut="Ctrl+F2"))

    tester.start()
    tester.hotkeys.press("Ctrl+F2")

    assert tester.tool is not None
    assert tester.tool.presses == 1


def test_start_again_is_a_restart(tester: ToolTester[Recorder]) -> None:
    first = tester.start()

    second = tester.start()

    assert first.stopped
    assert second is not first
    assert len(tester.overlay.panels) == 1
    assert list(tester.hotkeys.handlers) == ["Ctrl+F1"]


def test_stop_cleans_up(tester: ToolTester[Recorder]) -> None:
    tool = tester.start()

    tester.stop()
    tester.stop()

    assert tool.stopped
    assert tester.tool is None
    assert tester.overlay.panels == []
    assert tester.hotkeys.handlers == {}


def test_taken_shortcuts_cant_be_added() -> None:
    hotkeys = FakeHotkeys()

    with pytest.raises(HotkeyError, match="already in use"):
        hotkeys.add("Ctrl+Shift+Space", lambda: None)
