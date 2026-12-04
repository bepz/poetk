"""Session Stats, poetk's example tool: the statistics of your play session.

Shows how long you've played, how often you died, how many levels you gained,
how many areas you entered, and how long you've been in the current one. Time
counts only while the game has focus. The session continues after a restart
of poetk, until you reset it.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, Field
from PySide6.QtCore import QTimer

from poetk import (
    AfkModeChanged,
    AreaEntered,
    CharacterSlain,
    Hotkey,
    HotkeyError,
    LevelUp,
    Placeholder,
    Tool,
    icon_button,
)

ICONS = Path(__file__).with_name("icons")

TICK_MS = 1000
"""How often a second of play is counted."""

SAVE_EVERY = 60
"""Seconds of play after which the session is saved, so a crash loses little."""


class SessionStatsConfig(BaseModel):
    """Options of the Session Stats tool."""

    character: Annotated[str | None, Placeholder("Every character")] = Field(
        default=None,
        title="Character",
        description="Only count this character's deaths and level-ups. "
        "Leave empty to count everyone's in your area, like party members'.",
    )
    count_afk_time: bool = Field(
        default=False,
        title="Count AFK time",
        description="Keep counting the time played while AFK mode is on.",
    )
    reset_hotkey: Hotkey | None = Field(
        default=None,
        title="Reset",
        description="Starts a new session, even while you play.",
    )


class Session(BaseModel):
    """What the session counted so far, kept until the user resets it."""

    seconds_played: int = 0
    deaths: int = 0
    levels_gained: int = 0
    areas_entered: int = 0


class SessionStatsTool(Tool[SessionStatsConfig]):
    """Counts the time played, deaths, level-ups and areas of the session."""

    name = "Session Stats"
    config_model = SessionStatsConfig

    def start(self) -> None:
        """Continue the saved session, and count what happens in the game."""
        self._session_file = self.context.state_file(Session)
        self.session = self._session_file.load()
        self._afk = False
        self._area: str | None = None
        self._seconds_in_area = 0
        self._remove_hotkey: Callable[[], None] | None = None

        panel = self.context.panel
        panel.set_icon(ICONS / "session-stats.svg")
        self._played = panel.add_label()
        self._deaths = panel.add_label()
        self._levels = panel.add_label()
        self._areas = panel.add_label()
        self._current_area = panel.add_label()
        self._status = panel.add_label()
        self.reset_button = icon_button(ICONS / "reset.svg", "Start a new session")
        self.reset_button.clicked.connect(self.reset)
        panel.add_widget(self.reset_button)
        panel.set_interactive_only(self.reset_button)

        self.context.subscribe(AreaEntered, self._enter_area)
        self.context.subscribe(LevelUp, self._level_up)
        self.context.subscribe(CharacterSlain, self._die)
        self.context.subscribe(AfkModeChanged, self._set_afk)
        self.context.on_config_changed(self._apply_config)
        self.context.on_game_focus_changed(self._follow_focus)
        self._set_hotkey(self.context.config.reset_hotkey)

        self._clock = QTimer()
        self._clock.timeout.connect(self.tick)
        self._clock.start(TICK_MS)
        self._show()

    def stop(self) -> None:
        """Stop counting, and save the session for the next start."""
        self._clock.stop()
        self._save()

    def tick(self) -> None:
        """Count a second if the player is playing: poetk calls it every second."""
        if not self.context.game_focused:
            return
        if not self._paused_while_afk:
            self.session.seconds_played += 1
            if self.session.seconds_played % SAVE_EVERY == 0:
                self._save()
        self._seconds_in_area += 1
        self._show()

    def reset(self) -> None:
        """Start a new session."""
        self.session = Session()
        self._save()
        self._show()

    @property
    def _paused_while_afk(self) -> bool:
        return self._afk and not self.context.config.count_afk_time

    def _enter_area(self, event: AreaEntered) -> None:
        self.session.areas_entered += 1
        self._area = event.name
        self._seconds_in_area = 0
        self._save()
        self._show()

    def _level_up(self, event: LevelUp) -> None:
        if self._counts(event.character):
            self.session.levels_gained += 1
            self._save()
            self._show()

    def _die(self, event: CharacterSlain) -> None:
        if self._counts(event.character):
            self.session.deaths += 1
            self._save()
            self._show()

    def _set_afk(self, event: AfkModeChanged) -> None:
        self._afk = event.afk
        self._show()

    def _follow_focus(self, focused: bool) -> None:
        if not focused:
            self._save()  # The player may be about to close the game.

    def _counts(self, character: str) -> bool:
        """Whether the options count what happens to ``character``."""
        wanted = self.context.config.character
        return wanted is None or character == wanted

    def _apply_config(self, config: SessionStatsConfig) -> None:
        self._set_hotkey(config.reset_hotkey)
        self._show()

    def _set_hotkey(self, shortcut: str | None) -> None:
        """Replace the reset hotkey, and tell the user if it can't be used."""
        if self._remove_hotkey is not None:
            self._remove_hotkey()
            self._remove_hotkey = None
        self._show_status("")
        if shortcut is None:
            return
        try:
            self._remove_hotkey = self.context.add_hotkey(shortcut, self.reset)
        except HotkeyError as error:
            self._show_status(f"Reset hotkey: {error}")

    def _show_status(self, text: str) -> None:
        self._status.setText(text)
        self._status.setVisible(bool(text))

    def _save(self) -> None:
        self._session_file.save(self.session)

    def _show(self) -> None:
        played = format_duration(self.session.seconds_played)
        if self._paused_while_afk:
            played += " (paused while AFK)"
        self._played.setText(f"Played: {played}")
        self._deaths.setText(f"Deaths: {self.session.deaths}")
        self._levels.setText(f"Levels gained: {self.session.levels_gained}")
        self._areas.setText(f"Areas entered: {self.session.areas_entered}")
        if self._area is None:
            self._current_area.setText("Current area: unknown")
        else:
            time_in_area = format_duration(self._seconds_in_area)
            self._current_area.setText(f"In {self._area} for {time_in_area}")


def format_duration(seconds: int) -> str:
    """Format ``seconds`` as ``m:ss``, or ``h:mm:ss`` from one hour on."""
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02}:{seconds:02}"
    return f"{minutes}:{seconds:02}"
