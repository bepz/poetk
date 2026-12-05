import pytest
from poetk_campaign_buddy.progress import (
    active_level_notes,
    advance,
    clamp,
    starts_new_character,
    xp_level_gap,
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
        levels=[LevelNote(level=level, notes=f"At {level}") for level in levels],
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


def levels(notes: list[LevelNote]) -> list[int]:
    return [note.level for note in notes]


class TestActiveLevelNotes:
    def test_no_notes_before_the_first_level_up(self) -> None:
        assert active_level_notes(route(levels=(1,)), None, []) == []

    def test_no_notes_below_the_lowest_level(self) -> None:
        assert active_level_notes(route(levels=(12,)), 11, []) == []

    def test_every_reached_note_applies_lowest_first(self) -> None:
        notes = active_level_notes(route(levels=(12, 5, 20)), 14, [])

        assert notes == [
            LevelNote(level=5, notes="At 5"),
            LevelNote(level=12, notes="At 12"),
        ]

    def test_dismissed_notes_dont_apply(self) -> None:
        assert levels(active_level_notes(route(levels=(5, 12)), 14, [5])) == [12]


class TestStartsNewCharacter:
    @pytest.mark.parametrize("previous", [None, "G4_town", "HideoutFelled"])
    def test_entering_the_riverbank_from_elsewhere(self, previous: str | None) -> None:
        assert starts_new_character("G1_1", previous)

    def test_not_entering_the_riverbank_again(self) -> None:
        assert not starts_new_character("G1_1", "G1_1")

    def test_not_entering_other_zones(self) -> None:
        assert not starts_new_character("G1_2", None)


class TestXpLevelGap:
    @pytest.mark.parametrize(
        ("character", "area", "gap"),
        [
            (10, 13, None),  # 3 levels are fine
            (10, 7, None),
            (10, 14, 4),
            (10, 6, -4),
            (32, 37, None),  # 5 levels are fine from level 32 on
            (32, 38, 6),
        ],
    )
    def test_gap_beyond_the_levels_for_full_experience(
        self, character: int, area: int, gap: int | None
    ) -> None:
        assert xp_level_gap(character, area) == gap
