from collections.abc import Callable, Iterator
from datetime import datetime
from importlib.metadata import entry_points
from pathlib import Path

import pytest
from poetk_speedrun_timer import tool as tool_module
from poetk_speedrun_timer.panel import AHEAD_STYLE
from poetk_speedrun_timer.run import AreaVisit, Run, load_run, save_run
from poetk_speedrun_timer.timer import TimerState, load_timer
from poetk_speedrun_timer.tool import (
    RUNS_FOLDER_NAME,
    STATE_FILE_NAME,
    SpeedrunTimer,
    SpeedrunTimerConfig,
)
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QPushButton
from pytestqt.qtbot import QtBot

from poetk.client_log import ClientLog
from poetk.config import ConfigSection, ConfigStore
from poetk.overlay import Overlay, OverlayMode
from poetk.tool import HotkeyError, ToolContext

NOW = datetime(2026, 12, 12, 18, 3, 12)
LOGGED = datetime(2025, 1, 12, 18, 3, 44)
"""The time of every line the tests write to the client log."""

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


class FakeHotkeys:
    """Hotkeys that the test presses. Shortcuts in ``taken`` can't be added."""

    def __init__(self) -> None:
        self.handlers: dict[str, Callable[[], None]] = {}
        self.taken = {"Ctrl+Shift+Space"}

    def add(self, shortcut: str, handler: Callable[[], None]) -> Callable[[], None]:
        if shortcut in self.taken:
            raise HotkeyError(f"The shortcut {shortcut!r} is already in use.")
        self.handlers[shortcut] = handler

        def remove() -> None:
            self.handlers.pop(shortcut, None)

        return remove

    def press(self, shortcut: str) -> None:
        self.handlers[shortcut]()


@pytest.fixture
def hotkeys() -> FakeHotkeys:
    return FakeHotkeys()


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
    hotkeys: FakeHotkeys,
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
            SpeedrunTimer.name,
            config,
            client_log,
            overlay,
            data_dir=data_dir,
            hotkeys=hotkeys,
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
            ("1:35", "Clearfell Encampment", "0:10", ""),
            ("1:45", "Level 2", "", ""),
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
        assert tool.events.rows() == [("0:00", "The Riverbank", "0:00", "")]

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
        assert tool.events.rows()[-1] == ("0:30", "Clearfell", "", "")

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
        assert restarted.events.rows() == [("0:00", "The Riverbank", "0:42", "")]


class TestSaving:
    @pytest.fixture
    def runs(self, data_dir: Path) -> Path:
        return data_dir / RUNS_FOLDER_NAME

    @pytest.fixture
    def dialog(self, monkeypatch: pytest.MonkeyPatch) -> list[str]:
        """Answers the save dialog with no file; set ``answer`` to choose one."""
        suggestions: list[str] = []

        def get_save_file_name(
            parent: object, caption: str, suggestion: str, file_filter: str
        ) -> tuple[str, str]:
            suggestions.append(suggestion)
            return (self.answer, file_filter)

        self.answer = ""
        monkeypatch.setattr(QFileDialog, "getSaveFileName", get_save_file_name)
        return suggestions

    def play(self, log: Callable[[str], None], *characters: str) -> None:
        enter(log, "G1_1", "The Riverbank")
        for character in characters:
            log(f": {character} (Witch) is now level 2")

    def test_run_of_one_character_is_named_after_them(
        self,
        tool: SpeedrunTimer,
        log: Callable[[str], None],
        runs: Path,
        dialog: list[str],
        qtbot: QtBot,
    ) -> None:
        self.play(log, "Exile")

        click(qtbot, tool.controls.save)

        path = runs / "Exile_2025-01-12_18-03-44.json"
        run = load_run(path)
        assert [event.type for event in run.events] == ["area", "level"]
        assert dialog == []
        assert tool.controls.status.text() == f"Saved as {path.name}"

    def test_runs_folder_option_chooses_the_folder(
        self,
        config: ConfigSection[SpeedrunTimerConfig],
        tool: SpeedrunTimer,
        log: Callable[[str], None],
        tmp_path: Path,
        qtbot: QtBot,
    ) -> None:
        config.update(SpeedrunTimerConfig(runs_folder=tmp_path / "my runs"))
        self.play(log, "Exile")

        click(qtbot, tool.controls.save)

        assert (tmp_path / "my runs" / "Exile_2025-01-12_18-03-44.json").is_file()

    @pytest.mark.parametrize("characters", [(), ("Exile", "Friend")])
    def test_without_one_character_the_user_chooses_the_file(
        self,
        tool: SpeedrunTimer,
        log: Callable[[str], None],
        runs: Path,
        dialog: list[str],
        tmp_path: Path,
        qtbot: QtBot,
        characters: tuple[str, ...],
    ) -> None:
        self.play(log, *characters)
        self.answer = str(tmp_path / "party.json")

        click(qtbot, tool.controls.save)

        assert dialog == [str(runs / "2025-01-12_18-03-44.json")]
        assert load_run(tmp_path / "party.json").started_at == LOGGED

    def test_cancelled_dialog_saves_nothing(
        self,
        tool: SpeedrunTimer,
        log: Callable[[str], None],
        dialog: list[str],
        qtbot: QtBot,
    ) -> None:
        self.play(log)

        click(qtbot, tool.controls.save)

        assert tool.timer.saved_to is None
        assert tool.controls.status.isHidden()

    def test_saving_again_overwrites_the_file(
        self,
        tool: SpeedrunTimer,
        log: Callable[[str], None],
        dialog: list[str],
        tmp_path: Path,
        clock: FakeClock,
        qtbot: QtBot,
    ) -> None:
        self.play(log)
        self.answer = str(tmp_path / "run.json")
        click(qtbot, tool.controls.save)
        clock.now += 60

        click(qtbot, tool.controls.save)

        assert len(dialog) == 1
        assert load_run(tmp_path / "run.json").time == 60

    def test_failure_is_shown(
        self,
        config: ConfigSection[SpeedrunTimerConfig],
        tool: SpeedrunTimer,
        log: Callable[[str], None],
        tmp_path: Path,
        qtbot: QtBot,
    ) -> None:
        not_a_folder = tmp_path / "file"
        not_a_folder.touch()
        config.update(SpeedrunTimerConfig(runs_folder=not_a_folder))
        self.play(log, "Exile")

        click(qtbot, tool.controls.save)

        assert tool.timer.saved_to is None
        assert tool.controls.status.text().startswith(
            "Can't save Exile_2025-01-12_18-03-44.json:"
        )

    def test_reset_of_a_saved_run_doesnt_ask(
        self,
        tool: SpeedrunTimer,
        log: Callable[[str], None],
        qtbot: QtBot,
    ) -> None:
        self.play(log, "Exile")
        click(qtbot, tool.controls.finish)
        click(qtbot, tool.controls.save)

        click(qtbot, tool.controls.reset)

        assert tool.timer.state is TimerState.READY
        assert tool.controls.status.isHidden()

    def test_reset_asks_after_changes_since_saving(
        self,
        tool: SpeedrunTimer,
        log: Callable[[str], None],
        clock: FakeClock,
        qtbot: QtBot,
    ) -> None:
        self.play(log, "Exile")
        click(qtbot, tool.controls.save)
        clock.now += 1

        click(qtbot, tool.controls.reset)

        assert tool.controls.asking

    def test_reset_asks_if_the_saved_file_is_gone(
        self,
        tool: SpeedrunTimer,
        log: Callable[[str], None],
        runs: Path,
        qtbot: QtBot,
    ) -> None:
        self.play(log, "Exile")
        click(qtbot, tool.controls.finish)
        click(qtbot, tool.controls.save)
        (runs / "Exile_2025-01-12_18-03-44.json").unlink()

        click(qtbot, tool.controls.reset)

        assert tool.controls.asking


class TestComparison:
    @pytest.fixture
    def compared_file(self, tmp_path: Path) -> Path:
        path = tmp_path / "best.json"
        save_run(
            Run(
                started_at=NOW,
                events=[
                    AreaVisit(time=0, logged_at=NOW, area_id="G1_1"),
                    AreaVisit(time=100, logged_at=NOW, area_id="G1_town"),
                    AreaVisit(time=150, logged_at=NOW, area_id="G1_2"),
                ],
            ),
            path,
        )
        return path

    @pytest.fixture
    def comparing(
        self,
        config: ConfigSection[SpeedrunTimerConfig],
        tool: SpeedrunTimer,
        compared_file: Path,
    ) -> SpeedrunTimer:
        config.update(SpeedrunTimerConfig(compare_run=compared_file))
        return tool

    def test_names_the_compared_run_before_the_first_zone(
        self, comparing: SpeedrunTimer
    ) -> None:
        assert comparing.comparison.text() == "Compared with best"

    def test_shows_the_difference_at_the_latest_shared_zone(
        self,
        comparing: SpeedrunTimer,
        log: Callable[[str], None],
        clock: FakeClock,
    ) -> None:
        enter(log, "G1_1", "The Riverbank")
        clock.now += 90
        enter(log, "G1_town", "Clearfell Encampment")
        clock.now += 30
        enter(log, "G1_3", "Mud Burrow")

        assert comparing.comparison.text() == "-0:10 at Clearfell Encampment"
        assert comparing.comparison.styleSheet() == AHEAD_STYLE
        assert [row[3] for row in comparing.events.rows()] == ["+0:00", "-0:10", ""]

    def test_without_compare_run_nothing_is_compared(
        self, tool: SpeedrunTimer, log: Callable[[str], None]
    ) -> None:
        enter(log, "G1_1", "The Riverbank")

        assert tool.comparison.isHidden()
        assert tool.events.rows()[0][3] == ""

    @pytest.mark.parametrize(
        ("content", "problem"),
        [(None, "Can't compare with best.json: "), ("{}", "best.json: not a run")],
        ids=["missing", "invalid"],
    )
    def test_unusable_compare_run_says_why(
        self,
        config: ConfigSection[SpeedrunTimerConfig],
        tool: SpeedrunTimer,
        log: Callable[[str], None],
        tmp_path: Path,
        content: str | None,
        problem: str,
    ) -> None:
        path = tmp_path / "best.json"
        if content is not None:
            path.write_text(content)
        config.update(SpeedrunTimerConfig(compare_run=path))

        enter(log, "G1_1", "The Riverbank")

        assert problem in tool.comparison.text()
        assert tool.events.rows() == [("0:00", "The Riverbank", "0:00", "")]

    def test_other_option_changes_keep_the_compared_run(
        self,
        config: ConfigSection[SpeedrunTimerConfig],
        comparing: SpeedrunTimer,
        compared_file: Path,
    ) -> None:
        compared_file.unlink()

        config.update(SpeedrunTimerConfig(compare_run=compared_file, visible_events=3))

        assert comparing.comparison.text() == "Compared with best"


class TestHotkeys:
    @pytest.fixture
    def with_hotkeys(
        self, config: ConfigSection[SpeedrunTimerConfig], tool: SpeedrunTimer
    ) -> SpeedrunTimer:
        config.update(
            SpeedrunTimerConfig(start_pause_hotkey="Ctrl+F1", finish_hotkey="Ctrl+F2")
        )
        return tool

    def test_hotkeys_start_pause_and_finish(
        self, with_hotkeys: SpeedrunTimer, hotkeys: FakeHotkeys
    ) -> None:
        hotkeys.press("Ctrl+F1")
        assert with_hotkeys.timer.state is TimerState.RUNNING

        hotkeys.press("Ctrl+F1")
        assert with_hotkeys.timer.state is TimerState.PAUSED

        hotkeys.press("Ctrl+F2")
        assert with_hotkeys.timer.state is TimerState.FINISHED

    def test_no_hotkeys_by_default(
        self, tool: SpeedrunTimer, hotkeys: FakeHotkeys
    ) -> None:
        assert hotkeys.handlers == {}

    def test_changed_hotkey_replaces_the_old_one(
        self,
        config: ConfigSection[SpeedrunTimerConfig],
        with_hotkeys: SpeedrunTimer,
        hotkeys: FakeHotkeys,
    ) -> None:
        config.update(SpeedrunTimerConfig(start_pause_hotkey="Ctrl+F3"))

        assert set(hotkeys.handlers) == {"Ctrl+F3"}

    def test_unusable_hotkey_is_reported(
        self,
        config: ConfigSection[SpeedrunTimerConfig],
        tool: SpeedrunTimer,
        hotkeys: FakeHotkeys,
    ) -> None:
        config.update(
            SpeedrunTimerConfig(
                start_pause_hotkey="Ctrl+Shift+Space", finish_hotkey="Ctrl+F2"
            )
        )

        assert set(hotkeys.handlers) == {"Ctrl+F2"}
        assert tool.controls.status.text() == (
            "Start/pause hotkey: The shortcut 'Ctrl+Shift+Space' is already in use."
        )

    def test_other_option_changes_keep_the_status(
        self,
        config: ConfigSection[SpeedrunTimerConfig],
        tool: SpeedrunTimer,
    ) -> None:
        tool.controls.show_status("Saved as run.json")

        config.update(SpeedrunTimerConfig(visible_events=3))

        assert tool.controls.status.text() == "Saved as run.json"
