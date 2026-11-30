from datetime import datetime

from poetk_speedrun_timer.compare import differences, splits
from poetk_speedrun_timer.run import AreaVisit, LevelReached, Run, RunEvent

STARTED = datetime(2026, 12, 12, 18, 3, 12)


def visit(area_id: str, time: float) -> AreaVisit:
    return AreaVisit(time=time, logged_at=STARTED, area_id=area_id)


def run(*events: RunEvent) -> Run:
    return Run(started_at=STARTED, events=list(events))


def test_splits_are_first_entries() -> None:
    town_twice = run(
        visit("G1_1", 0),
        LevelReached(time=40, logged_at=STARTED, character="Exile", level=2),
        visit("G1_town", 95),
        visit("G1_town", 300),
    )

    assert splits(town_twice) == {"G1_1": 0, "G1_town": 95}


def test_differences_compare_first_entries() -> None:
    mine = run(
        visit("G1_1", 0),
        LevelReached(time=40, logged_at=STARTED, character="Exile", level=2),
        visit("G1_town", 90),
        visit("G1_2", 120),
        visit("G1_town", 400),
    )
    theirs = run(visit("G1_1", 0), visit("G1_town", 95), visit("G1_2", 110))

    assert differences(mine, theirs) == {0: 0, 2: -5, 3: 10}


def test_zones_only_one_run_entered_have_no_difference() -> None:
    mine = run(visit("G1_1", 0), visit("G1_3", 200))
    theirs = run(visit("G1_1", 0), visit("G1_2", 110))

    assert differences(mine, theirs) == {0: 0}
