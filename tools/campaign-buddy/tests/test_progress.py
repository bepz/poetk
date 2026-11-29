from pathlib import Path

import pytest
from poetk_campaign_buddy.progress import (
    Progress,
    active_level_note,
    advance,
    clamp,
    load_progress,
    save_progress,
)
from poetk_campaign_buddy.route import LevelNote, Route, Section, Step


def route(*zones: str, levels: tuple[int, ...] = ()) -> Route:
    """A route with one step per zone, across two sections."""
    steps = [Step(zone=zone) for zone in zones]
    return Route(
        name="Test",
        sections=[
            Section(name="First", steps=steps[:2]),
            Section(name="Rest", steps=steps[2:]),
        ],
        levels=[LevelNote(level=level, notes=[f"At {level}"]) for level in levels],
    )


class TestAdvance:
    def test_entering_the_next_steps_zone_moves_on(self) -> None:
        assert advance(route("G1_1", "G1_2"), 0, "G1_2") == 1

    def test_moves_on_across_sections(self) -> None:
        assert advance(route("G1_1", "G1_2", "G1_3"), 1, "G1_3") == 2

    @pytest.mark.parametrize(
        "area_id",
        [
            "G1_1",  # the current step's zone again, e.g. after a town portal
            "G1_town",  # a zone that isn't in the route
            "G1_3",  # a zone further ahead
        ],
    )
    def test_other_zones_keep_the_step(self, area_id: str) -> None:
        assert advance(route("G1_1", "G1_2", "G1_3"), 0, area_id) == 0

    def test_revisited_zone_is_a_step_of_its_own(self) -> None:
        there_and_back = route("G1_2", "G1_3", "G1_2", "G1_4")

        step = advance(there_and_back, 0, "G1_3")
        step = advance(there_and_back, step, "G1_2")

        assert step == 2

    def test_last_step_stays(self) -> None:
        assert advance(route("G1_1", "G1_2"), 1, "G1_1") == 1

    def test_route_without_steps_stays_at_the_start(self) -> None:
        assert advance(route(), 0, "G1_1") == 0


class TestClamp:
    @pytest.mark.parametrize(("step", "expected"), [(0, 0), (1, 1), (5, 2)])
    def test_keeps_the_step_within_the_route(self, step: int, expected: int) -> None:
        assert clamp(route("G1_1", "G1_2", "G1_3"), step) == expected

    def test_route_without_steps_clamps_to_the_start(self) -> None:
        assert clamp(route(), 3) == 0


class TestActiveLevelNote:
    def test_no_note_before_the_first_level_up(self) -> None:
        assert active_level_note(route(levels=(1,)), None, []) is None

    def test_no_note_below_the_lowest_level(self) -> None:
        assert active_level_note(route(levels=(12,)), 11, []) is None

    def test_highest_reached_note_applies(self) -> None:
        note = active_level_note(route(levels=(12, 5, 20)), 14, [])

        assert note == LevelNote(level=12, notes=["At 12"])

    def test_dismissed_note_is_not_replaced_by_a_lower_one(self) -> None:
        assert active_level_note(route(levels=(5, 12)), 14, [12]) is None

    def test_higher_note_replaces_a_dismissed_one(self) -> None:
        note = active_level_note(route(levels=(5, 12)), 14, [5])

        assert note is not None
        assert note.level == 12


class TestSaving:
    def test_saved_progress_loads_unchanged(self, tmp_path: Path) -> None:
        path = tmp_path / "progress.json"
        progress = Progress(
            route_file=tmp_path / "route.json", step=4, level=12, dismissed_levels=[5]
        )

        save_progress(progress, path)

        assert load_progress(path) == progress

    @pytest.mark.parametrize("content", [None, "not json", '{"step": -1}'])
    def test_missing_or_broken_progress_starts_fresh(
        self, tmp_path: Path, content: str | None
    ) -> None:
        path = tmp_path / "progress.json"
        if content is not None:
            path.write_text(content, encoding="utf-8")

        assert load_progress(path) == Progress()
