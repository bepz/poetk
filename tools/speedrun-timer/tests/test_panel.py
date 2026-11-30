from datetime import datetime

import pytest
from poetk_speedrun_timer.panel import (
    AHEAD_STYLE,
    BEHIND_STYLE,
    DIM_STYLE,
    EventList,
    TimerControls,
    difference_style,
    event_row,
    format_time,
)
from poetk_speedrun_timer.run import AreaVisit, Death, LevelReached, Run
from poetk_speedrun_timer.timer import TimerState
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from poetk import Zone, ZoneGroup, ZoneList

STARTED = datetime(2026, 12, 12, 18, 3, 12)

ZONES = ZoneList(
    source="test",
    license="test",
    groups=[ZoneGroup(name="Act 1", zones=[Zone(id="G1_4", name="The Grelwood")])],
)


@pytest.mark.parametrize(
    ("seconds", "tenths", "text"),
    [
        (0, False, "0:00"),
        (754.9, False, "12:34"),
        (754.96, True, "12:34.9"),
        (3723.4, True, "1:02:03.4"),
        (36000, False, "10:00:00"),
    ],
)
def test_format_time(seconds: float, tenths: bool, text: str) -> None:
    assert format_time(seconds, tenths=tenths) == text


class TestEventRow:
    def test_visit_shows_name_and_duration(self) -> None:
        visit = AreaVisit(
            time=754, logged_at=STARTED, area_id="G1_4", name="The Grelwood"
        )

        assert event_row(visit, Run(started_at=STARTED), ZONES, duration=125) == (
            "12:34",
            "The Grelwood",
            "2:05",
            "",
        )

    def test_unnamed_visit_is_named_by_the_zone_list(self) -> None:
        visit = AreaVisit(time=0, logged_at=STARTED, area_id="G1_4")

        assert event_row(visit, Run(started_at=STARTED), ZONES)[1] == "The Grelwood"

    def test_unknown_unnamed_visit_shows_its_id(self) -> None:
        visit = AreaVisit(time=0, logged_at=STARTED, area_id="G9_4")

        assert event_row(visit, Run(started_at=STARTED), ZONES)[1] == "G9_4"

    @pytest.mark.parametrize(
        ("difference", "text"),
        [(-12.4, "-0:12"), (65, "+1:05"), (0, "0:00"), (-0.4, "0:00"), (0.9, "0:00")],
    )
    def test_difference_to_the_compared_run(self, difference: float, text: str) -> None:
        visit = AreaVisit(time=754, logged_at=STARTED, area_id="G1_4")

        row = event_row(visit, Run(started_at=STARTED), ZONES, difference=difference)

        assert row[3] == text

    def test_single_characters_events_dont_name_them(self) -> None:
        run = Run(started_at=STARTED, characters=["Exile"])
        level = LevelReached(time=790, logged_at=STARTED, character="Exile", level=8)
        death = Death(time=842, logged_at=STARTED, character="Exile")

        assert event_row(level, run, ZONES) == ("13:10", "Level 8", "", "")
        assert event_row(death, run, ZONES) == ("14:02", "Death", "", "")

    def test_events_of_several_characters_name_them(self) -> None:
        run = Run(started_at=STARTED, characters=["Exile", "Friend"])
        level = LevelReached(time=790, logged_at=STARTED, character="Friend", level=8)

        assert event_row(level, run, ZONES)[1] == "Level 8 (Friend)"

    def test_death_of_another_character_names_them(self) -> None:
        run = Run(started_at=STARTED, characters=["Exile"])
        death = Death(time=842, logged_at=STARTED, character="Stranger")

        assert event_row(death, run, ZONES)[1] == "Death (Stranger)"


@pytest.mark.parametrize(
    ("text", "style"),
    [("-0:12", AHEAD_STYLE), ("+0:12", BEHIND_STYLE), ("0:00", DIM_STYLE)],
)
def test_difference_is_green_ahead_red_behind_and_dim_even(
    text: str, style: str
) -> None:
    assert difference_style(text) == style


class TestEventList:
    @pytest.fixture
    def events(self, qtbot: QtBot) -> EventList:
        events = EventList()
        qtbot.addWidget(events)
        return events

    def test_shows_rows(self, events: EventList) -> None:
        rows = [
            ("0:00", "The Riverbank", "1:35", "-0:03"),
            ("1:35", "Level 2", "", ""),
        ]

        events.show_events(rows)

        assert events.rows() == rows
        assert events.message.isHidden()

    def test_fewer_rows_hide_the_rest(self, events: EventList) -> None:
        events.show_events([("0:00", "A", "", ""), ("0:01", "B", "", "")])

        events.show_events([("0:02", "C", "", "")])

        assert events.rows() == [("0:02", "C", "", "")]

    def test_message_shows_without_rows(self, events: EventList) -> None:
        events.show_events([("0:00", "A", "", "")])

        events.show_events([], "Press Start.")

        assert events.rows() == []
        assert not events.message.isHidden()
        assert events.message.text() == "Press Start."


class TestTimerControls:
    @pytest.fixture
    def calls(self) -> list[str]:
        return []

    @pytest.fixture
    def unsaved(self) -> list[bool]:
        """Whether the run has unsaved changes, as the controls are told."""
        return [True]

    @pytest.fixture
    def controls(
        self, qtbot: QtBot, calls: list[str], unsaved: list[bool]
    ) -> TimerControls:
        controls = TimerControls(
            lambda: calls.append("toggle"),
            lambda: calls.append("finish"),
            lambda: calls.append("reset"),
            lambda: calls.append("save"),
            lambda: unsaved[0],
        )
        qtbot.addWidget(controls)
        return controls

    @pytest.mark.parametrize(
        ("state", "tooltip", "enabled"),
        [
            (TimerState.READY, "Start", (True, False, False, False)),
            (TimerState.RUNNING, "Pause", (True, True, True, True)),
            (TimerState.PAUSED, "Resume", (True, True, True, True)),
            (TimerState.FINISHED, "Start", (False, False, True, True)),
        ],
    )
    def test_buttons_follow_the_state(
        self,
        controls: TimerControls,
        state: TimerState,
        tooltip: str,
        enabled: tuple[bool, bool, bool, bool],
    ) -> None:
        controls.show_state(state)

        assert controls.toggle.toolTip() == tooltip
        buttons = (controls.toggle, controls.finish, controls.reset, controls.save)
        assert tuple(button.isEnabled() for button in buttons) == enabled

    def test_toggle_and_finish_call_back(
        self, controls: TimerControls, calls: list[str], qtbot: QtBot
    ) -> None:
        controls.show_state(TimerState.RUNNING)

        qtbot.mouseClick(controls.toggle, Qt.MouseButton.LeftButton)
        qtbot.mouseClick(controls.finish, Qt.MouseButton.LeftButton)

        assert calls == ["toggle", "finish"]

    def test_reset_asks_first(
        self, controls: TimerControls, calls: list[str], qtbot: QtBot
    ) -> None:
        controls.show_state(TimerState.RUNNING)

        qtbot.mouseClick(controls.reset, Qt.MouseButton.LeftButton)
        assert controls.asking
        assert calls == []

        qtbot.mouseClick(controls.confirm_reset, Qt.MouseButton.LeftButton)
        assert not controls.asking
        assert calls == ["reset"]

    def test_reset_can_be_cancelled(
        self, controls: TimerControls, calls: list[str], qtbot: QtBot
    ) -> None:
        controls.show_state(TimerState.RUNNING)
        qtbot.mouseClick(controls.reset, Qt.MouseButton.LeftButton)

        qtbot.mouseClick(controls.cancel_reset, Qt.MouseButton.LeftButton)

        assert not controls.asking
        assert calls == []

    def test_save_calls_back(
        self, controls: TimerControls, calls: list[str], qtbot: QtBot
    ) -> None:
        controls.show_state(TimerState.FINISHED)

        qtbot.mouseClick(controls.save, Qt.MouseButton.LeftButton)

        assert calls == ["save"]

    def test_reset_of_a_saved_run_doesnt_ask(
        self,
        controls: TimerControls,
        calls: list[str],
        unsaved: list[bool],
        qtbot: QtBot,
    ) -> None:
        controls.show_state(TimerState.FINISHED)
        unsaved[0] = False

        qtbot.mouseClick(controls.reset, Qt.MouseButton.LeftButton)

        assert not controls.asking
        assert calls == ["reset"]

    def test_status_shows_until_cleared(self, controls: TimerControls) -> None:
        controls.show_status("Saved as Exile.json")
        assert not controls.status.isHidden()
        assert controls.status.text() == "Saved as Exile.json"

        controls.show_status("")
        assert controls.status.isHidden()
