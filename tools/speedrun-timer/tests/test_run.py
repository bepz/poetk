from datetime import datetime
from pathlib import Path

import pytest
from poetk_speedrun_timer.run import (
    AreaVisit,
    Death,
    LevelReached,
    Run,
    file_name,
    load_run,
    save_run,
)
from pydantic import ValidationError

STARTED = datetime(2026, 12, 12, 18, 3, 12)


def test_events_are_read_by_type() -> None:
    run = Run.model_validate(
        {
            "started_at": "2026-12-12T18:03:12",
            "events": [
                {
                    "type": "area",
                    "time": 0,
                    "logged_at": "2026-12-12T18:03:12",
                    "area_id": "G1_1",
                },
                {
                    "type": "level",
                    "time": 40.1,
                    "logged_at": "2026-12-12T18:03:52",
                    "character": "Exile",
                    "level": 2,
                },
                {
                    "type": "death",
                    "time": 61.8,
                    "logged_at": "2026-12-12T18:04:14",
                    "character": "Exile",
                },
            ],
        }
    )

    assert [type(event) for event in run.events] == [AreaVisit, LevelReached, Death]


@pytest.mark.parametrize(
    "data",
    [
        {"started_at": "2026-12-12T18:03:12", "splits": []},
        {
            "started_at": "2026-12-12T18:03:12",
            "events": [{"type": "boss", "time": 0, "logged_at": "2026-12-12T18:03:12"}],
        },
        {
            "started_at": "2026-12-12T18:03:12",
            "events": [
                {
                    "type": "death",
                    "time": 0,
                    "logged_at": "2026-12-12T18:03:12",
                    "character": "Exile",
                    "cause": "Devourer",
                }
            ],
        },
    ],
    ids=["unknown key", "unknown event type", "unknown event key"],
)
def test_invalid_runs_are_rejected(data: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Run.model_validate(data)


def visit(area_id: str, duration: float | None = None) -> AreaVisit:
    return AreaVisit(time=0, logged_at=STARTED, area_id=area_id, duration=duration)


def test_current_visit_is_the_last_one_still_going_on() -> None:
    run = Run(started_at=STARTED, events=[visit("G1_1", 95), visit("G1_2")])

    assert run.current_visit() is run.events[1]


@pytest.mark.parametrize(
    ("run"),
    [
        Run(started_at=STARTED),
        Run(started_at=STARTED, events=[visit("G1_1", 95)]),
        Run(started_at=STARTED, events=[visit("G1_1")], finished=True),
    ],
    ids=["no visits", "visit ended", "run finished"],
)
def test_no_current_visit(run: Run) -> None:
    assert run.current_visit() is None


@pytest.mark.parametrize(
    ("characters", "name"),
    [
        (["Exile"], "Exile_2026-12-12_18-03-12.json"),
        ([], None),
        (["Exile", "Friend"], None),
    ],
    ids=["one character", "no character", "party"],
)
def test_file_name_is_the_character_and_start(
    characters: list[str], name: str | None
) -> None:
    assert file_name(Run(started_at=STARTED, characters=characters)) == name


def test_round_trip_through_a_file(tmp_path: Path) -> None:
    run = Run(started_at=STARTED, time=95, events=[visit("G1_1", 95)])
    path = tmp_path / "runs" / "run.json"

    save_run(run, path)

    assert load_run(path) == run
