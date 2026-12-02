"""The Heatmap tool: where the mouse moves and clicks while you play."""

from collections.abc import Callable

from pydantic import BaseModel, Field
from PySide6.QtCore import QRect, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QLabel

from poetk import Hotkey, HotkeyError, OverlayMode, Tool
from poetk_heatmap.mouse import Recorder, create_mouse
from poetk_heatmap.panel import PANEL_ICON, HeatmapControls, summary
from poetk_heatmap.recording import Recording
from poetk_heatmap.storage import RecordingFile
from poetk_heatmap.view import HeatmapView, Part

RECORDING_FILE_NAME = "recording.bin"
"""The file in the tool's data folder that keeps the recording."""

REFRESH_MS = 1000
"""How often the panel and the heatmap catch up with the recording."""

SAVE_MS = 30_000
"""How often the recording is saved while it grows."""


class HeatmapConfig(BaseModel):
    """Options of the Heatmap tool."""

    toggle_hotkey: Hotkey | None = Field(
        default=None,
        title="Show/hide",
        description="Shows or hides the heatmap over the game.",
    )


class HeatmapState(BaseModel):
    """What the tool remembers between sessions, besides the recording."""

    shown: bool = Field(default=False, description="Whether the heatmap shows.")
    hidden_parts: set[Part] = Field(
        default_factory=set, description="Parts of the heatmap the player hid."
    )


class Heatmap(Tool[HeatmapConfig]):
    """Records the mouse while the game has focus, and shows it as a heatmap."""

    name = "Heatmap"
    config_model = HeatmapConfig

    def start(self) -> None:
        """Continue the recording of last time, and show it as it was."""
        self._state_file = self.context.state_file(HeatmapState)
        self._state = self._state_file.load()
        self._recording_file = RecordingFile(
            self.context.data_dir / RECORDING_FILE_NAME
        )
        self.recorder = Recorder(
            create_mouse(), self._load_recording(), _screen, self._recorded
        )
        self._unsaved = False
        self._unshown = True

        self.view = HeatmapView()
        self.context.add_layer(self.view)
        panel = self.context.panel
        panel.set_icon(PANEL_ICON)
        self.summary = QLabel()
        self.controls = HeatmapControls()
        panel.add_widget(self.summary)
        panel.add_widget(self.controls)
        panel.set_interactive_only(self.controls)

        controls = self.controls
        controls.show_heatmap.toggled.connect(self._set_shown)
        for box in controls.parts.values():
            box.toggled.connect(lambda checked: self._choose_parts())
        controls.reset.clicked.connect(lambda: controls.start_resetting())
        controls.confirm_reset.clicked.connect(lambda: self._reset())
        controls.cancel_reset.clicked.connect(lambda: controls.finish_resetting())

        self._refresh_timer = QTimer()
        self._refresh_timer.setInterval(REFRESH_MS)
        self._refresh_timer.timeout.connect(self._refresh)
        self._refresh_timer.start()
        self._save_timer = QTimer()
        self._save_timer.setInterval(SAVE_MS)
        self._save_timer.timeout.connect(self._save)
        self._save_timer.start()

        self._hotkey: str | None = None
        self._remove_hotkey: Callable[[], None] | None = None
        self.context.on_config_changed(self._set_hotkey)
        self._set_hotkey(self.context.config)
        self.context.on_game_focus_changed(lambda focused: self._follow_play())
        self.context.on_mode_changed(self._apply_mode)

        controls.show_parts(self.parts)
        self._set_shown(self._state.shown)
        self._follow_play()
        self._refresh()

    def stop(self) -> None:
        """Stop recording, and save the recording."""
        self.recorder.stop()
        self._refresh_timer.stop()
        self._save_timer.stop()
        self._save()

    @property
    def parts(self) -> set[Part]:
        """The parts of the heatmap that show."""
        return set(Part) - self._state.hidden_parts

    def _load_recording(self) -> Recording:
        saved = self._recording_file.load()
        if saved is not None:
            return saved
        screen = _screen()
        return Recording.for_screen(screen.width(), screen.height())

    def _follow_play(self) -> None:
        """Record while the player plays: the game has focus, the overlay is passive."""
        playing = self.context.game_focused and self.context.mode is OverlayMode.PASSIVE
        if playing == self.recorder.is_running:
            return
        if playing:
            self.recorder.start()
        else:
            self.recorder.stop()
            self._save()

    def _apply_mode(self, mode: OverlayMode) -> None:
        if mode is OverlayMode.PASSIVE:
            self.controls.finish_resetting()
        self._follow_play()

    def _recorded(self) -> None:
        self._unsaved = True
        self._unshown = True

    def _refresh(self) -> None:
        """Show what the recording counted since the last refresh."""
        if not self._unshown:
            return
        self._unshown = False
        self.summary.setText(summary(self.recorder.recording))
        if self._state.shown:
            self._draw()

    def _draw(self) -> None:
        self.view.show_recording(self.recorder.recording, self.parts)

    def _save(self) -> None:
        if self._unsaved:
            self._recording_file.save(self.recorder.recording)
            self._unsaved = False

    def _set_shown(self, shown: bool) -> None:
        self._state.shown = shown
        self._state_file.save(self._state)
        self.controls.show_heatmap.blockSignals(True)
        self.controls.show_heatmap.setChecked(shown)
        self.controls.show_heatmap.blockSignals(False)
        self.view.setVisible(shown)
        if shown:
            self._draw()

    def _choose_parts(self) -> None:
        self._state.hidden_parts = set(Part) - self.controls.chosen_parts
        self._state_file.save(self._state)
        self._draw()

    def _reset(self) -> None:
        self.controls.finish_resetting()
        screen = _screen()
        self.recorder.recording = Recording.for_screen(screen.width(), screen.height())
        self._unsaved = True
        self._unshown = True
        self._save()
        self._refresh()

    def _set_hotkey(self, config: HeatmapConfig) -> None:
        if config.toggle_hotkey == self._hotkey:
            return
        self._hotkey = config.toggle_hotkey
        if self._remove_hotkey is not None:
            self._remove_hotkey()
            self._remove_hotkey = None
        problem = ""
        if self._hotkey:
            try:
                self._remove_hotkey = self.context.add_hotkey(
                    self._hotkey, lambda: self._set_shown(not self._state.shown)
                )
            except HotkeyError as error:
                problem = f"Show/hide hotkey: {error}"
        self.controls.show_hotkey_problem(problem)


def _screen() -> QRect:
    """The screen the overlay covers, and the recording with it."""
    screen = QGuiApplication.primaryScreen()
    assert screen is not None  # poetk runs with a screen, also in tests.
    return screen.geometry()
