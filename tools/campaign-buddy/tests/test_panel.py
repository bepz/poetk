import pytest
from poetk_campaign_buddy.panel import (
    LevelNoteView,
    StepView,
    step_title,
)
from poetk_campaign_buddy.route import LevelNote, Route, Section, Step

from poetk import Zone, ZoneGroup, ZoneList


def zone(zone_id: str, name: str, level: int) -> Zone:
    """A zone with only what the tests look at."""
    return Zone(
        id=zone_id,
        name=name,
        level=level,
        town=False,
        waypoint=True,
        parent_town=None,
        bosses=[],
        connections=[],
        stage=1,
    )


ZONES = ZoneList(
    source="test",
    license="test",
    groups=[ZoneGroup(name="Act 1", zones=[zone("G1_2", "Clearfell", 2)])],
)

ROUTE = Route(
    name="Test",
    sections=[
        Section(
            name="Act 1",
            steps=[
                Step(zone="G1_2", notes="- Find **Mud Burrow**\n- Skip the altar"),
                Step(zone="G1_3", title="The Burrow"),
                Step(zone="G1_9"),
            ],
        )
    ],
)


@pytest.mark.parametrize(
    ("step", "title"),
    [
        (Step(zone="G1_2", title="Clearfell, again"), "Clearfell, again"),
        (Step(zone="G1_2"), "Clearfell"),
        (Step(zone="G9_9"), "G9_9"),
    ],
)
def test_step_title_prefers_own_title_then_zone_name_then_id(
    step: Step, title: str
) -> None:
    assert step_title(step, ZONES) == title


class TestStepView:
    def test_shows_breadcrumbs_notes_and_upcoming_steps(self, qapp: object) -> None:
        view = StepView()

        view.show_step(ROUTE, 0, 2, ZONES)

        assert view.breadcrumbs.text() == "Act 1 / Clearfell"
        assert view.notes.text() == "Find Mud Burrow\nSkip the altar"
        assert view.upcoming.text() == "Then: The Burrow\nThen: G1_9"

    def test_lists_only_the_steps_that_follow(self, qapp: object) -> None:
        view = StepView()

        view.show_step(ROUTE, 2, 3, ZONES)

        assert view.upcoming.text() == ""
        assert view.upcoming.isHidden()

    def test_hides_empty_notes(self, qapp: object) -> None:
        view = StepView()

        view.show_step(ROUTE, 1, 0, ZONES)

        assert view.notes.isHidden()
        assert not view.breadcrumbs.isHidden()

    def test_message_replaces_the_step(self, qapp: object) -> None:
        view = StepView()
        view.show_step(ROUTE, 0, 1, ZONES)

        view.show_message("No route")

        assert view.notes.text() == "No route"
        assert view.breadcrumbs.isHidden()
        assert view.upcoming.isHidden()


class TestLevelNoteView:
    def test_is_hidden_without_a_note(self, qapp: object) -> None:
        assert LevelNoteView().isHidden()

    def test_shows_the_note(self, qapp: object) -> None:
        view = LevelNoteView()

        view.show_note(LevelNote(level=12, notes="Swap to **Lightning Arrow**"))

        assert not view.isHidden()
        assert view.heading.text() == "Level 12"
        assert view.notes.text() == "Swap to Lightning Arrow"

    def test_hides_when_the_note_goes_away(self, qapp: object) -> None:
        view = LevelNoteView()
        view.show_note(LevelNote(level=12))

        view.show_note(None)

        assert view.isHidden()
