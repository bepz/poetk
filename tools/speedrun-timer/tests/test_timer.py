from datetime import datetime
from pathlib import Path

import pytest
from poetk_speedrun_timer.run import AreaVisit, Death, LevelReached, Run
from poetk_speedrun_timer.timer import (
    SavedTimer,
    Timer,
    TimerState,
    load_timer,
    save_timer,
)

STARTED = datetime(2026, 12, 12, 18, 3, 12)


def running_timer(now: float = 100) -> Timer:
    timer = Timer()
    timer.toggle(now, STARTED)
    return timer


def visits(timer: Timer) -> list[tuple[str, float, float | None]]:
    assert timer.run is not None
    return [
        (event.area_id, event.time, event.duration)
        for event in timer.run.events
        if isinstance(event, AreaVisit)
    ]


class TestClock:
    def test_new_timer_is_ready(self) -> None:
        timer = Timer()

        assert timer.state is TimerState.READY
        assert timer.run is None
        assert timer.elapsed(100) == 0

    def test_start_begins_a_run(self) -> None:
        timer = running_timer(now=100)

        assert timer.state is TimerState.RUNNING
        assert timer.run == Run(started_at=STARTED)
        assert timer.elapsed(112.5) == 12.5

    def test_pauses_dont_count(self) -> None:
        timer = running_timer(now=100)

        timer.toggle(110, STARTED)
        assert timer.state is TimerState.PAUSED
        assert timer.elapsed(200) == 10

        timer.toggle(200, STARTED)
        assert timer.state is TimerState.RUNNING
        assert timer.elapsed(205) == 15

    @pytest.mark.parametrize("pause_first", [False, True])
    def test_finish_stops_the_clock(self, pause_first: bool) -> None:
        timer = running_timer(now=100)
        if pause_first:
            timer.toggle(110, STARTED)

        timer.finish(110)

        assert timer.state is TimerState.FINISHED
        assert timer.run is not None
        assert timer.run.finished
        assert timer.elapsed(500) == 10

    def test_finished_run_doesnt_change(self) -> None:
        timer = running_timer(now=100)
        timer.finish(110)

        timer.toggle(120, STARTED)
        timer.finish(130)
        timer.enter_area(140, "G1_2", STARTED)

        assert timer.state is TimerState.FINISHED
        assert timer.elapsed(500) == 10
        assert visits(timer) == []

    def test_ready_timer_cant_finish(self) -> None:
        timer = Timer()

        timer.finish(100)

        assert timer.state is TimerState.READY

    @pytest.mark.parametrize("finish", [False, True])
    def test_reset_discards_the_run(self, finish: bool) -> None:
        timer = running_timer()
        timer.enter_area(105, "G1_1", STARTED)
        timer.name_area("The Riverbank")
        if finish:
            timer.finish(110)

        timer.reset()

        assert timer.state is TimerState.READY
        assert timer.run is None
        assert timer.elapsed(200) == 0


class TestAutoStartAndFinish:
    def test_start_zone_starts_a_ready_timer(self) -> None:
        timer = Timer()

        timer.enter_area(100, "G1_1", STARTED, start_zone="G1_1")

        assert timer.state is TimerState.RUNNING
        assert timer.run is not None
        assert timer.run.started_at == STARTED
        assert visits(timer) == [("G1_1", 0, None)]

    def test_other_zones_dont_start_it(self) -> None:
        timer = Timer()

        timer.enter_area(100, "G1_town", STARTED, start_zone="G1_1")

        assert timer.state is TimerState.READY

    def test_start_zone_doesnt_restart_a_running_timer(self) -> None:
        timer = running_timer(now=100)

        timer.enter_area(110, "G1_1", STARTED, start_zone="G1_1")

        assert timer.elapsed(110) == 10
        assert visits(timer) == [("G1_1", 10, None)]

    def test_finish_zone_finishes_the_run(self) -> None:
        timer = running_timer(now=100)
        timer.enter_area(100, "G4_town", STARTED)

        timer.enter_area(150, "G_Endgame_Town", STARTED, finish_zone="G_Endgame_Town")

        assert timer.state is TimerState.FINISHED
        assert timer.elapsed(500) == 50
        assert visits(timer) == [("G4_town", 0, 50), ("G_Endgame_Town", 50, None)]


class TestEvents:
    def test_visit_lasts_until_the_next_area(self) -> None:
        timer = running_timer(now=100)

        timer.enter_area(100, "G1_1", STARTED)
        timer.enter_area(130, "G1_town", STARTED)

        assert visits(timer) == [("G1_1", 0, 30), ("G1_town", 30, None)]

    def test_visit_doesnt_count_pauses(self) -> None:
        timer = running_timer(now=100)
        timer.enter_area(100, "G1_1", STARTED)
        timer.toggle(110, STARTED)
        timer.toggle(200, STARTED)

        timer.enter_area(205, "G1_2", STARTED)

        assert visits(timer)[0] == ("G1_1", 0, 15)

    def test_finish_ends_the_current_visit(self) -> None:
        timer = running_timer(now=100)
        timer.enter_area(100, "G1_1", STARTED)

        timer.finish(120)

        assert visits(timer) == [("G1_1", 0, 20)]

    def test_area_is_named_when_entered(self) -> None:
        timer = running_timer()
        timer.enter_area(100, "G1_1", STARTED)

        timer.name_area("The Riverbank")

        assert timer.run is not None
        assert timer.run.events == [
            AreaVisit(time=0, logged_at=STARTED, area_id="G1_1", name="The Riverbank")
        ]

    def test_area_entered_while_paused_doesnt_name_the_last_visit(self) -> None:
        timer = running_timer(now=100)
        timer.enter_area(100, "G1_1", STARTED)
        timer.name_area("The Riverbank")
        timer.toggle(110, STARTED)

        timer.enter_area(120, "G1_town", STARTED)
        timer.name_area("Clearfell Encampment")

        assert timer.run is not None
        [visit] = timer.run.events
        assert isinstance(visit, AreaVisit)
        assert visit.name == "The Riverbank"

    def test_level_ups_and_deaths_are_recorded(self) -> None:
        timer = running_timer(now=100)

        timer.level_up(110, "Exile", 2, STARTED)
        timer.die(120, "Exile", STARTED)

        assert timer.run is not None
        assert timer.run.events == [
            LevelReached(time=10, logged_at=STARTED, character="Exile", level=2),
            Death(time=20, logged_at=STARTED, character="Exile"),
        ]

    def test_characters_are_those_who_leveled_up(self) -> None:
        timer = running_timer()

        timer.level_up(110, "Exile", 2, STARTED)
        timer.level_up(120, "Friend", 2, STARTED)
        timer.level_up(130, "Exile", 3, STARTED)
        timer.die(140, "Stranger", STARTED)

        assert timer.run is not None
        assert timer.run.characters == ["Exile", "Friend"]

    @pytest.mark.parametrize("state", [TimerState.READY, TimerState.PAUSED])
    def test_events_dont_count_unless_running(self, state: TimerState) -> None:
        timer = running_timer(now=100) if state is TimerState.PAUSED else Timer()
        if state is TimerState.PAUSED:
            timer.toggle(110, STARTED)

        timer.enter_area(120, "G1_1", STARTED)
        timer.level_up(120, "Exile", 2, STARTED)
        timer.die(120, "Exile", STARTED)

        assert timer.run is None or timer.run.events == []


class TestDuration:
    def test_current_visit_grows(self) -> None:
        timer = running_timer(now=100)
        timer.enter_area(100, "G1_1", STARTED)
        assert timer.run is not None
        [visit] = timer.run.events

        assert timer.duration(visit, 112) == 12

    def test_ended_visit_keeps_its_duration(self) -> None:
        timer = running_timer(now=100)
        timer.enter_area(100, "G1_1", STARTED)
        timer.enter_area(130, "G1_2", STARTED)
        assert timer.run is not None

        assert timer.duration(timer.run.events[0], 500) == 30

    def test_visit_that_finished_the_run_has_none(self) -> None:
        timer = running_timer(now=100)
        timer.enter_area(150, "G_Endgame_Town", STARTED, finish_zone="G_Endgame_Town")
        assert timer.run is not None

        assert timer.duration(timer.run.events[0], 500) is None

    def test_other_events_have_none(self) -> None:
        timer = running_timer(now=100)
        timer.level_up(110, "Exile", 2, STARTED)
        assert timer.run is not None

        assert timer.duration(timer.run.events[0], 500) is None


class TestSaving:
    def test_running_timer_continues_paused(self) -> None:
        timer = running_timer(now=100)
        timer.enter_area(100, "G1_1", STARTED)

        restored = Timer(timer.save(now=130))

        assert restored.state is TimerState.PAUSED
        assert restored.elapsed(999) == 30
        restored.toggle(1000, STARTED)
        restored.enter_area(1010, "G1_2", STARTED)
        assert visits(restored) == [("G1_1", 0, 40), ("G1_2", 40, None)]

    def test_saving_doesnt_change_the_timer(self) -> None:
        timer = running_timer(now=100)

        timer.save(now=130)

        assert timer.run is not None
        assert timer.run.time == 0
        assert timer.elapsed(140) == 40

    def test_saved_file_is_remembered_until_reset(self, tmp_path: Path) -> None:
        timer = running_timer()
        timer.saved_to = tmp_path / "run.json"

        restored = Timer(timer.save(now=130))
        assert restored.saved_to == tmp_path / "run.json"

        restored.reset()
        assert restored.saved_to is None

    def test_snapshot_has_the_current_time(self) -> None:
        timer = running_timer(now=100)

        snapshot = timer.snapshot(now=130)

        assert snapshot is not None
        assert snapshot.time == 30
        assert Timer().snapshot(now=130) is None

    def test_state_without_a_run_is_ready(self) -> None:
        timer = Timer(SavedTimer(state=TimerState.RUNNING))

        assert timer.state is TimerState.READY

    def test_round_trip_through_a_file(self, tmp_path: Path) -> None:
        path = tmp_path / "state.json"
        timer = running_timer(now=100)
        timer.finish(125)

        save_timer(timer, 200, path)
        restored = load_timer(path)

        assert restored.state is TimerState.FINISHED
        assert restored.run == timer.run

    @pytest.mark.parametrize("content", [None, "not JSON", '{"state": "lost"}'])
    def test_missing_or_invalid_file_starts_fresh(
        self, tmp_path: Path, content: str | None
    ) -> None:
        path = tmp_path / "state.json"
        if content is not None:
            path.write_text(content)

        assert load_timer(path).state is TimerState.READY
