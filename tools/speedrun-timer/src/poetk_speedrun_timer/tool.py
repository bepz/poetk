"""The Speedrun Timer tool: times runs and lists their events."""

import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFileDialog, QLabel

from poetk import (
    AreaEntered,
    AreaGenerated,
    CharacterSlain,
    HotkeyError,
    LevelUp,
    OverlayMode,
    Tool,
    ZoneId,
    bundled_zones,
)
from poetk_speedrun_timer.panel import (
    PANEL_WIDTH,
    TIME_STYLE,
    EventList,
    TimerControls,
    event_row,
    format_time,
)
from poetk_speedrun_timer.run import Run, file_name, load_run, save_run
from poetk_speedrun_timer.timer import TimerState, load_timer, save_timer

STATE_FILE_NAME = "state.json"
"""Kept in the tool's data folder."""

RUNS_FOLDER_NAME = "runs"
"""Where runs are saved unless the options say otherwise, in the data folder."""

FILE_FILTER = "Runs (*.json)"

TICK_MS = 100
"""How often the shown time is updated while the run is running."""

clock = time.monotonic
"""Measures run time. Tests replace it."""

wall_clock = datetime.now
"""Tells when a run started by hand. Tests replace it."""


class SpeedrunTimerConfig(BaseModel):
    """Options of the Speedrun Timer."""

    visible_events: int = Field(
        default=10,
        ge=0,
        le=50,
        title="Visible events",
        description="How many of the latest events to list.",
    )
    character: str | None = Field(
        default=None,
        title="Character",
        description="Only this character's level-ups and deaths count. "
        "Leave empty to count everyone's, including party members'.",
    )
    start_zone: ZoneId | None = Field(
        default="G1_1",
        title="Start zone",
        description="Entering this zone starts the run. Choose None to start by hand.",
    )
    finish_zone: ZoneId | None = Field(
        default=None,
        title="Finish zone",
        description="Entering this zone finishes the run. "
        "Choose None to finish by hand.",
    )
    runs_folder: Path | None = Field(
        default=None,
        title="Runs folder",
        description="Where runs are saved. "
        "Leave empty for the runs folder in poetk's data.",
    )
    start_pause_hotkey: str | None = Field(
        default=None,
        title="Start/pause hotkey",
        description="Starts, pauses and resumes the run from anywhere, "
        "e.g. Ctrl+F1. Leave empty for none.",
    )
    finish_hotkey: str | None = Field(
        default=None,
        title="Finish hotkey",
        description="Finishes the run from anywhere, e.g. Ctrl+F2. "
        "Leave empty for none.",
    )


class SpeedrunTimer(Tool[SpeedrunTimerConfig]):
    """Times the run and lists what happened."""

    name = "Speedrun Timer"
    config_model = SpeedrunTimerConfig

    def start(self) -> None:
        """Continue the saved run, and follow the player."""
        self._zones = bundled_zones()
        self._state_file = self.context.data_dir / STATE_FILE_NAME
        self.timer = load_timer(self._state_file)

        self.time_label = QLabel()
        self.time_label.setStyleSheet(TIME_STYLE)
        self.time_label.setFixedWidth(PANEL_WIDTH)
        self.events = EventList()
        self.controls = TimerControls(
            self._toggle,
            self._finish,
            self._reset,
            self._save_run,
            self._has_unsaved_changes,
        )
        for widget in (self.time_label, self.events, self.controls):
            self.context.panel.add_widget(widget)

        self._ticker = QTimer()
        self._ticker.setInterval(TICK_MS)
        self._ticker.timeout.connect(self._render)

        self.context.subscribe(AreaGenerated, self._enter_area)
        self.context.subscribe(AreaEntered, self._name_area)
        self.context.subscribe(LevelUp, self._level_up)
        self.context.subscribe(CharacterSlain, self._die)
        self.context.on_config_changed(self._apply_config)
        self._remove_hotkeys: list[Callable[[], None]] = []
        self._hotkeys: tuple[str | None, str | None] | None = None
        self._set_hotkeys(self.context.config)
        self.context.on_mode_changed(self._show_controls)
        self._changed()
        self._show_controls(self.context.mode)

    def stop(self) -> None:
        """Stop updating the time, and remember where the run is."""
        self._ticker.stop()
        self._save()

    def _apply_config(self, config: SpeedrunTimerConfig) -> None:
        self._set_hotkeys(config)
        self._render()

    def _set_hotkeys(self, config: SpeedrunTimerConfig) -> None:
        hotkeys = (config.start_pause_hotkey, config.finish_hotkey)
        if hotkeys == self._hotkeys:
            return
        self._hotkeys = hotkeys
        for remove in self._remove_hotkeys:
            remove()
        self._remove_hotkeys.clear()
        problems = []
        for shortcut, action, name in (
            (config.start_pause_hotkey, self._toggle, "Start/pause"),
            (config.finish_hotkey, self._finish, "Finish"),
        ):
            if not shortcut:
                continue
            try:
                self._remove_hotkeys.append(self.context.add_hotkey(shortcut, action))
            except HotkeyError as error:
                problems.append(f"{name} hotkey: {error}")
        self.controls.show_status("\n".join(problems))

    def _toggle(self) -> None:
        self.timer.toggle(clock(), wall_clock())
        self._changed()

    def _finish(self) -> None:
        self.timer.finish(clock())
        self._changed()

    def _reset(self) -> None:
        self.timer.reset()
        self.controls.show_status("")
        self._changed()

    def _save_run(self) -> None:
        run = self.timer.snapshot(clock())
        assert run is not None  # Save is only available with a run.
        path = self.timer.saved_to or self._choose_file(run)
        if path is None:
            return
        try:
            save_run(run, path)
        except OSError as error:
            self.controls.show_status(f"Can't save {path.name}: {error.strerror}")
            return
        self.timer.saved_to = path
        self._save()
        self.controls.show_status(f"Saved as {path.name}")

    def _choose_file(self, run: Run) -> Path | None:
        """Name the file after the run's character, else ask the user."""
        folder = self.context.config.runs_folder or (
            self.context.data_dir / RUNS_FOLDER_NAME
        )
        name = file_name(run)
        if name is not None:
            return folder / name
        folder.mkdir(parents=True, exist_ok=True)
        suggestion = folder / f"{run.started_at:%Y-%m-%d_%H-%M-%S}.json"
        path, _ = QFileDialog.getSaveFileName(
            self.controls, "Save run", str(suggestion), FILE_FILTER
        )
        return Path(path) if path else None

    def _has_unsaved_changes(self) -> bool:
        saved_to = self.timer.saved_to
        if saved_to is None:
            return True
        try:
            return load_run(saved_to) != self.timer.snapshot(clock())
        except OSError, ValidationError:
            return True

    def _enter_area(self, event: AreaGenerated) -> None:
        config = self.context.config
        self.timer.enter_area(
            clock(),
            event.area_id,
            event.timestamp,
            start_zone=config.start_zone,
            finish_zone=config.finish_zone,
        )
        self._changed()

    def _name_area(self, event: AreaEntered) -> None:
        self.timer.name_area(event.name)
        self._changed()

    def _level_up(self, event: LevelUp) -> None:
        if self._counts(event.character):
            self.timer.level_up(clock(), event.character, event.level, event.timestamp)
            self._changed()

    def _die(self, event: CharacterSlain) -> None:
        if self._counts(event.character):
            self.timer.die(clock(), event.character, event.timestamp)
            self._changed()

    def _counts(self, character: str) -> bool:
        wanted = self.context.config.character
        return not wanted or character == wanted

    def _changed(self) -> None:
        self._save()
        if self.timer.state is TimerState.RUNNING:
            self._ticker.start()
        else:
            self._ticker.stop()
        self.controls.show_state(self.timer.state)
        self._render()

    def _save(self) -> None:
        save_timer(self.timer, clock(), self._state_file)

    def _render(self) -> None:
        now = clock()
        self.time_label.setText(format_time(self.timer.elapsed(now), tenths=True))
        run = self.timer.run
        if run is None:
            self.events.show_events([], self._ready_message())
            return
        count = self.context.config.visible_events
        latest = run.events[-count:] if count else []
        self.events.show_events(
            [
                event_row(event, self.timer.duration(event, now), run, self._zones)
                for event in latest
            ]
        )

    def _ready_message(self) -> str:
        start_zone = self.context.config.start_zone
        if start_zone is None:
            return "Press Start."
        return f"Enter {self._zones.name(start_zone) or start_zone} or press Start."

    def _show_controls(self, mode: OverlayMode) -> None:
        self.controls.setVisible(mode is OverlayMode.INTERACTIVE)
