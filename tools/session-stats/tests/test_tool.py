from collections.abc import Iterator
from pathlib import Path

import pytest
from poetk_session_stats import (
    SAVE_EVERY,
    Session,
    SessionStatsConfig,
    SessionStatsTool,
    format_duration,
)
from pydantic import ValidationError
from PySide6.QtWidgets import QLabel

from poetk.testing import ToolTester


@pytest.fixture
def tester(qapp: object, tmp_path: Path) -> Iterator[ToolTester[SessionStatsTool]]:
    tester = ToolTester(SessionStatsTool, tmp_path, tool_id="session-stats")
    tester.start()
    yield tester
    tester.stop()


def tool(tester: ToolTester[SessionStatsTool]) -> SessionStatsTool:
    assert tester.tool is not None
    return tester.tool


def panel_texts(tester: ToolTester[SessionStatsTool]) -> list[str]:
    """The texts the panel shows, but empty ones."""
    widgets = tool(tester).context.panel.widgets
    labels = [widget for widget in widgets if isinstance(widget, QLabel)]
    return [label.text() for label in labels if label.text()]


def play(tester: ToolTester[SessionStatsTool], seconds: int) -> None:
    for _ in range(seconds):
        tool(tester).tick()


def test_a_new_session_starts_at_zero(tester: ToolTester[SessionStatsTool]) -> None:
    assert panel_texts(tester) == [
        "Played: 0:00",
        "Deaths: 0",
        "Levels gained: 0",
        "Areas entered: 0",
        "Current area: unknown",
    ]


def test_counts_the_time_played(tester: ToolTester[SessionStatsTool]) -> None:
    play(tester, 65)

    assert panel_texts(tester)[0] == "Played: 1:05"


def test_counts_areas_and_the_time_in_the_current_one(
    tester: ToolTester[SessionStatsTool],
) -> None:
    tester.log("[SCENE] Set Source [The Riverbank]")
    play(tester, 30)
    tester.log("[SCENE] Set Source [Clearfell Encampment]")
    play(tester, 5)

    assert panel_texts(tester)[3:] == [
        "Areas entered: 2",
        "In Clearfell Encampment for 0:05",
    ]


@pytest.mark.parametrize(
    ("character", "deaths", "levels"), [(None, 2, 2), ("Exile", 1, 1)]
)
def test_counts_the_chosen_characters_deaths_and_level_ups(
    tester: ToolTester[SessionStatsTool],
    character: str | None,
    deaths: int,
    levels: int,
) -> None:
    tester.config = SessionStatsConfig(character=character)

    tester.log(": Exile has been slain.")
    tester.log(": Friend has been slain.")
    tester.log(": Exile (Oracle) is now level 2")
    tester.log(": Friend (Warrior) is now level 7")

    assert panel_texts(tester)[1:3] == [f"Deaths: {deaths}", f"Levels gained: {levels}"]


def test_pauses_while_afk(tester: ToolTester[SessionStatsTool]) -> None:
    tester.log(": AFK mode is now ON.")
    play(tester, 10)

    assert panel_texts(tester)[0] == "Played: 0:00 (paused while AFK)"

    tester.log(": AFK mode is now OFF.")
    play(tester, 10)

    assert panel_texts(tester)[0] == "Played: 0:10"


def test_counts_afk_time_if_the_options_say_so(
    tester: ToolTester[SessionStatsTool],
) -> None:
    tester.config = SessionStatsConfig(count_afk_time=True)
    tester.log(": AFK mode is now ON.")
    play(tester, 10)

    assert panel_texts(tester)[0] == "Played: 0:10"


def test_counts_only_while_the_game_has_focus(
    tester: ToolTester[SessionStatsTool],
) -> None:
    tester.log("[SCENE] Set Source [The Riverbank]")
    tester.game_focused = False
    play(tester, 10)
    tester.game_focused = True
    play(tester, 5)

    assert panel_texts(tester)[0] == "Played: 0:05"
    assert panel_texts(tester)[-1] == "In The Riverbank for 0:05"


def test_saves_the_session_when_the_game_loses_focus(
    tester: ToolTester[SessionStatsTool],
) -> None:
    play(tester, 30)

    tester.game_focused = False

    saved = tool(tester).context.state_file(Session).load()
    assert saved.seconds_played == 30


def test_continues_the_session_after_a_restart(
    tester: ToolTester[SessionStatsTool],
) -> None:
    play(tester, 30)
    tester.log(": Exile has been slain.")

    tester.start()

    assert panel_texts(tester)[:2] == ["Played: 0:30", "Deaths: 1"]


def test_saves_the_time_played_now_and_then(
    tester: ToolTester[SessionStatsTool],
) -> None:
    play(tester, SAVE_EVERY)

    saved = tool(tester).context.state_file(Session).load()

    assert saved.seconds_played == SAVE_EVERY


def test_reset_button_starts_a_new_session(
    tester: ToolTester[SessionStatsTool],
) -> None:
    play(tester, 30)
    tester.log(": Exile has been slain.")

    tool(tester).reset_button.click()

    assert panel_texts(tester)[:2] == ["Played: 0:00", "Deaths: 0"]


def test_reset_hotkey_starts_a_new_session(
    tester: ToolTester[SessionStatsTool],
) -> None:
    tester.config = SessionStatsConfig(reset_hotkey="Ctrl+F5")
    play(tester, 30)

    tester.hotkeys.press("Ctrl+F5")

    assert panel_texts(tester)[0] == "Played: 0:00"


def test_a_new_reset_hotkey_replaces_the_old_one(
    tester: ToolTester[SessionStatsTool],
) -> None:
    tester.config = SessionStatsConfig(reset_hotkey="Ctrl+F5")
    tester.config = SessionStatsConfig(reset_hotkey="Ctrl+F6")

    assert list(tester.hotkeys.handlers) == ["Ctrl+F6"]


def test_says_when_the_reset_hotkey_is_taken(
    tester: ToolTester[SessionStatsTool],
) -> None:
    tester.config = SessionStatsConfig(reset_hotkey="Ctrl+Shift+Space")

    assert panel_texts(tester)[-1].startswith("Reset hotkey: ")


def test_reset_button_shows_only_in_interactive_mode(
    tester: ToolTester[SessionStatsTool],
) -> None:
    button = tool(tester).reset_button

    assert tool(tester).context.panel.widgets[-1] is button
    assert button.isHidden()


@pytest.mark.parametrize(
    ("seconds", "text"), [(0, "0:00"), (65, "1:05"), (3600 + 62, "1:01:02")]
)
def test_formats_durations_like_a_clock(seconds: int, text: str) -> None:
    assert format_duration(seconds) == text


def test_reset_hotkey_must_be_a_shortcut() -> None:
    with pytest.raises(ValidationError):
        SessionStatsConfig(reset_hotkey="Ctrl+")


def test_panel_has_its_icon(tester: ToolTester[SessionStatsTool]) -> None:
    (panel,) = tester.panels

    assert panel.icon is not None
    assert panel.icon.is_file()


def test_resets_from_other_tools_without_a_key(
    tester: ToolTester[SessionStatsTool],
) -> None:
    play(tester, 30)

    tester.run_action("reset_hotkey")

    assert panel_texts(tester)[0] == "Played: 0:00"
