from collections.abc import Callable, Iterator
from datetime import datetime
from importlib.metadata import entry_points
from pathlib import Path

import pytest
from poetk_speedrun_timer import tool as tool_module
from poetk_speedrun_timer.timer import TimerState, load_timer
from poetk_speedrun_timer.tool import (
    STATE_FILE_NAME,
    SpeedrunTimer,
    SpeedrunTimerConfig,
)
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton
from pytestqt.qtbot import QtBot

from poetk.client_log import ClientLog
from poetk.config import ConfigSection, ConfigStore
from poetk.overlay import Overlay, OverlayMode
from poetk.tool import ToolContext

NOW = datetime(2026, 12, 12, 18, 3, 12)

type StartTool = Callable[[], SpeedrunTimer]


class FakeClock:
    """The monotonic clock, moved on by the test."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> FakeClock:
    clock = FakeClock()
    monkeypatch.setattr(tool_module, "clock", clock)
    monkeypatch.setattr(tool_module, "wall_clock", lambda: NOW)
    return clock


@pytest.fixture
def data_dir(tool_data_root: Path) -> Path:
    return tool_data_root / "speedrun-timer"


@pytest.fixture
def config(config_store: ConfigStore) -> ConfigSection[SpeedrunTimerConfig]:
    section = config_store.register("tools.speedrun-timer", SpeedrunTimerConfig)
    config_store.load()
    return section


@pytest.fixture
def start_tool(
    config: ConfigSection[SpeedrunTimerConfig],
    client_log: ClientLog,
    overlay: Overlay,
    data_dir: Path,
) -> Iterator[StartTool]:
    """Start the timer, as poetk does. Can start it again, like a restart."""
    started: list[tuple[SpeedrunTimer, ToolContext[SpeedrunTimerConfig]]] = []

    def stop_all() -> None:
        for tool, context in started:
            tool.stop()
            context.close()
        started.clear()

    def start() -> SpeedrunTimer:
        stop_all()
        context = ToolContext(
            SpeedrunTimer.name, config, client_log, overlay, data_dir=data_dir
        )
        tool = SpeedrunTimer(context)
        tool.start()
        started.append((tool, context))
        return tool

    yield start
    stop_all()


@pytest.fixture
def tool(start_tool: StartTool) -> SpeedrunTimer:
    return start_tool()


@pytest.fixture
def log(
    write_log: Callable[[str], None], client_log: ClientLog
) -> Callable[[str], None]:
    """Write a message to the client log and let poetk read it."""

    def log(message: str) -> None:
        write_log(message)
        client_log.poll()

    return log


def enter(log: Callable[[str], None], area_id: str, name: str) -> None:
    log(f'Generating level 1 area "{area_id}" with seed 1')
    log(f"[SCENE] Set Source [{name}]")


def click(qtbot: QtBot, button: QPushButton) -> None:
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)


def test_is_registered_as_poetk_tool() -> None:
    (entry_point,) = entry_points(group="poetk.tools", name="speedrun-timer")

    assert entry_point.load() is SpeedrunTimer


class TestPanel:
    def test_ready_timer_says_how_to_start(self, tool: SpeedrunTimer) -> None:
        assert tool.time_label.text() == "0:00.0"
        assert tool.events.message.text() == "Enter The Riverbank or press Start."

    def test_without_start_zone_it_says_press_start(
        self, config: ConfigSection[SpeedrunTimerConfig], tool: SpeedrunTimer
    ) -> None:
        config.update(SpeedrunTimerConfig(start_zone=None))

        assert tool.events.message.text() == "Press Start."

    def test_time_runs_while_running(
        self, tool: SpeedrunTimer, clock: FakeClock, qtbot: QtBot
    ) -> None:
        click(qtbot, tool.controls.toggle)
        clock.now += 75.5

        qtbot.waitUntil(lambda: tool.time_label.text() == "1:15.5")

    def test_shows_the_latest_events_oldest_first(
        self,
        config: ConfigSection[SpeedrunTimerConfig],
        tool: SpeedrunTimer,
        log: Callable[[str], None],
        clock: FakeClock,
    ) -> None:
        config.update(SpeedrunTimerConfig(visible_events=2))
        enter(log, "G1_1", "The Riverbank")
        clock.now += 95
        enter(log, "G1_town", "Clearfell Encampment")
        clock.now += 10
        log(": Exile (Witch) is now level 2")

        assert tool.events.rows() == [
            ("1:35", "Clearfell Encampment", "0:10"),
            ("1:45", "Level 2", ""),
        ]

    def test_no_visible_events_hides_the_list(
        self,
        config: ConfigSection[SpeedrunTimerConfig],
        tool: SpeedrunTimer,
        log: Callable[[str], None],
    ) -> None:
        config.update(SpeedrunTimerConfig(visible_events=0))

        enter(log, "G1_1", "The Riverbank")

        assert tool.events.rows() == []

    def test_controls_only_show_in_interactive_mode(
        self, tool: SpeedrunTimer, overlay: Overlay
    ) -> None:
        assert tool.controls.isHidden()

        overlay.set_mode(OverlayMode.INTERACTIVE)

        assert not tool.controls.isHidden()

    @pytest.mark.parametrize("mode", [OverlayMode.PASSIVE, OverlayMode.INTERACTIVE])
    def test_panel_is_as_narrow_as_its_content(
        self,
        tool: SpeedrunTimer,
        log: Callable[[str], None],
        overlay: Overlay,
        qtbot: QtBot,
        mode: OverlayMode,
    ) -> None:
        enter(log, "G1_1", "The Riverbank")
        overlay.show()
        qtbot.waitExposed(overlay.window)

        overlay.set_mode(mode)

        frame = overlay.panels[0].frame
        qtbot.waitUntil(lambda: frame.width() == frame.sizeHint().width())


class TestRun:
    def test_start_zone_starts_the_run(
        self, tool: SpeedrunTimer, log: Callable[[str], None]
    ) -> None:
        enter(log, "G1_1", "The Riverbank")

        assert tool.timer.state is TimerState.RUNNING
        assert tool.events.rows() == [("0:00", "The Riverbank", "0:00")]

    def test_finish_zone_finishes_it(
        self,
        config: ConfigSection[SpeedrunTimerConfig],
        tool: SpeedrunTimer,
        log: Callable[[str], None],
        clock: FakeClock,
    ) -> None:
        config.update(SpeedrunTimerConfig(finish_zone="G1_2"))
        enter(log, "G1_1", "The Riverbank")
        clock.now += 30

        enter(log, "G1_2", "Clearfell")

        assert tool.timer.state is TimerState.FINISHED
        assert tool.events.rows()[-1] == ("0:30", "Clearfell", "")

    def test_buttons_pause_finish_and_reset(
        self, tool: SpeedrunTimer, clock: FakeClock, qtbot: QtBot
    ) -> None:
        click(qtbot, tool.controls.toggle)
        clock.now += 10
        click(qtbot, tool.controls.toggle)
        clock.now += 100
        assert tool.timer.state is TimerState.PAUSED
        assert tool.time_label.text() == "0:10.0"

        click(qtbot, tool.controls.finish)
        assert tool.timer.state is TimerState.FINISHED

        click(qtbot, tool.controls.reset)
        click(qtbot, tool.controls.confirm_reset)
        assert tool.timer.state is TimerState.READY
        assert tool.time_label.text() == "0:00.0"

    def test_manual_start_uses_the_wall_clock(
        self, tool: SpeedrunTimer, qtbot: QtBot
    ) -> None:
        click(qtbot, tool.controls.toggle)

        assert tool.timer.run is not None
        assert tool.timer.run.started_at == NOW

    @pytest.mark.parametrize(
        ("character", "counted"),
        [(None, ["Exile", "Friend"]), ("Exile", ["Exile"])],
    )
    def test_character_option_filters_level_ups_and_deaths(
        self,
        config: ConfigSection[SpeedrunTimerConfig],
        tool: SpeedrunTimer,
        log: Callable[[str], None],
        character: str | None,
        counted: list[str],
    ) -> None:
        config.update(SpeedrunTimerConfig(character=character))
        enter(log, "G1_1", "The Riverbank")

        log(": Exile (Witch) is now level 2")
        log(": Friend (Ranger) is now level 2")
        log(": Exile has been slain.")
        log(": Friend has been slain.")

        assert tool.timer.run is not None
        assert tool.timer.run.characters == counted
        assert len(tool.timer.run.events) == 1 + 2 * len(counted)


class TestPersistence:
    def test_state_is_saved_on_every_change(
        self, tool: SpeedrunTimer, log: Callable[[str], None], data_dir: Path
    ) -> None:
        enter(log, "G1_1", "The Riverbank")

        saved = load_timer(data_dir / STATE_FILE_NAME)
        assert saved.run is not None
        assert len(saved.run.events) == 1

    def test_restart_continues_the_run_paused(
        self,
        start_tool: StartTool,
        log: Callable[[str], None],
        clock: FakeClock,
    ) -> None:
        start_tool()
        enter(log, "G1_1", "The Riverbank")
        clock.now += 42

        restarted = start_tool()
        clock.now += 1000

        assert restarted.timer.state is TimerState.PAUSED
        assert restarted.time_label.text() == "0:42.0"
        assert restarted.events.rows() == [("0:00", "The Riverbank", "0:42")]
