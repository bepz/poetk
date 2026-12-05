import pytest
from poetk_campaign_guide.editing import (
    Position,
    add_level_note,
    add_section,
    add_step,
    move,
    remove,
    remove_level_note,
    sort_level_notes,
)
from poetk_campaign_guide.route import LevelNote, Route, Section, Step


def route(*sections: list[str]) -> Route:
    """A route with a section per list of zones, named A, B, …"""
    return Route(
        name="Test",
        sections=[
            Section(name=chr(ord("A") + index), steps=[Step(zone=z) for z in zones])
            for index, zones in enumerate(sections)
        ],
    )


def layout(route: Route) -> list[list[str]]:
    """The route's zones, per section."""
    return [[step.zone for step in section.steps] for section in route.sections]


def section_names(route: Route) -> list[str]:
    return [section.name for section in route.sections]


class TestAddSection:
    def test_adds_after_the_selected_section(self) -> None:
        changed = route(["1"], ["2"])

        assert add_section(changed, Position(0, 0)) == Position(1)
        assert section_names(changed) == ["A", "Section 3", "B"]

    def test_adds_at_the_end_without_a_selection(self) -> None:
        changed = route(["1"])

        assert add_section(changed, None) == Position(1)
        assert section_names(changed) == ["A", "Section 2"]


class TestAddStep:
    def test_adds_after_the_selected_step(self) -> None:
        changed = route(["1", "2"])

        assert add_step(changed, Position(0, 0), "new") == Position(0, 1)
        assert layout(changed) == [["1", "new", "2"]]

    def test_adds_to_the_end_of_the_selected_section(self) -> None:
        changed = route(["1", "2"])

        assert add_step(changed, Position(0), "new") == Position(0, 2)
        assert layout(changed) == [["1", "2", "new"]]


class TestRemove:
    def test_selects_the_following_step(self) -> None:
        changed = route(["1", "2", "3"])

        assert remove(changed, Position(0, 1)) == Position(0, 1)
        assert layout(changed) == [["1", "3"]]

    def test_selects_the_previous_step_after_the_last_one(self) -> None:
        changed = route(["1", "2"])

        assert remove(changed, Position(0, 1)) == Position(0, 0)

    def test_selects_the_section_after_its_only_step(self) -> None:
        changed = route(["1"])

        assert remove(changed, Position(0, 0)) == Position(0)
        assert layout(changed) == [[]]

    def test_removes_a_section_with_its_steps(self) -> None:
        changed = route(["1"], ["2"], ["3"])

        assert remove(changed, Position(1)) == Position(1)
        assert layout(changed) == [["1"], ["3"]]

    def test_selects_the_previous_section_after_the_last_one(self) -> None:
        changed = route(["1"], ["2"])

        assert remove(changed, Position(1)) == Position(0)

    def test_selects_nothing_after_the_only_section(self) -> None:
        changed = route(["1"])

        assert remove(changed, Position(0)) is None
        assert changed.sections == []


class TestMove:
    @pytest.mark.parametrize(
        ("at", "offset", "expected", "zones"),
        [
            (Position(0, 1), -1, Position(0, 0), [["2", "1"], ["3"]]),
            (Position(0, 0), 1, Position(0, 1), [["2", "1"], ["3"]]),
            (Position(0, 1), 1, Position(1, 0), [["1"], ["2", "3"]]),
            (Position(1, 0), -1, Position(0, 2), [["1", "2", "3"], []]),
        ],
        ids=["up", "down", "down into next section", "up into previous section"],
    )
    def test_moves_steps(
        self, at: Position, offset: int, expected: Position, zones: list[list[str]]
    ) -> None:
        changed = route(["1", "2"], ["3"])

        assert move(changed, at, offset) == expected
        assert layout(changed) == zones

    @pytest.mark.parametrize(
        ("at", "offset"), [(Position(0, 0), -1), (Position(1, 0), 1)]
    )
    def test_steps_stay_at_the_ends_of_the_route(
        self, at: Position, offset: int
    ) -> None:
        changed = route(["1", "2"], ["3"])

        assert move(changed, at, offset) == at
        assert layout(changed) == [["1", "2"], ["3"]]

    def test_moves_sections_with_their_steps(self) -> None:
        changed = route(["1"], ["2"])

        assert move(changed, Position(1), -1) == Position(0)
        assert layout(changed) == [["2"], ["1"]]

    @pytest.mark.parametrize(("at", "offset"), [(Position(0), -1), (Position(1), 1)])
    def test_sections_stay_at_the_ends_of_the_route(
        self, at: Position, offset: int
    ) -> None:
        changed = route(["1"], ["2"])

        assert move(changed, at, offset) == at
        assert section_names(changed) == ["A", "B"]


def levels(route: Route) -> list[int]:
    return [note.level for note in route.levels]


class TestLevelNotes:
    def test_add_takes_the_level_after_the_highest(self) -> None:
        changed = Route(name="Test", levels=[LevelNote(level=12), LevelNote(level=3)])

        assert add_level_note(changed) == 2
        assert levels(changed) == [3, 12, 13]

    def test_add_starts_at_level_1(self) -> None:
        changed = Route(name="Test")

        assert add_level_note(changed) == 0
        assert levels(changed) == [1]

    def test_add_takes_the_lowest_free_level_after_level_100(self) -> None:
        changed = Route(name="Test", levels=[LevelNote(level=1), LevelNote(level=100)])

        assert add_level_note(changed) == 1
        assert levels(changed) == [1, 2, 100]

    def test_add_does_nothing_if_every_level_has_a_note(self) -> None:
        changed = Route(name="Test", levels=[LevelNote(level=n) for n in range(1, 101)])

        assert add_level_note(changed) is None
        assert len(changed.levels) == 100

    def test_remove_selects_the_following_note(self) -> None:
        changed = Route(name="Test", levels=[LevelNote(level=n) for n in (1, 2, 3)])

        assert remove_level_note(changed, 1) == 1
        assert levels(changed) == [1, 3]

    def test_remove_selects_the_previous_note_after_the_last_one(self) -> None:
        changed = Route(name="Test", levels=[LevelNote(level=n) for n in (1, 2)])

        assert remove_level_note(changed, 1) == 0

    def test_remove_selects_nothing_after_the_only_note(self) -> None:
        changed = Route(name="Test", levels=[LevelNote(level=1)])

        assert remove_level_note(changed, 0) is None

    def test_sort_returns_the_notes_new_place(self) -> None:
        note = LevelNote(level=20)
        changed = Route(name="Test", levels=[note, LevelNote(level=5)])

        assert sort_level_notes(changed, note) == 1
        assert levels(changed) == [5, 20]
