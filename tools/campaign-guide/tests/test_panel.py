from typing import override

import pytest
from poetk_campaign_guide.panel import (
    LevelNoteView,
    StepView,
    step_title,
)
from poetk_campaign_guide.route import LevelNote, Route, Section, Step
from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QApplication, QWidget

from poetk import Zone, ZoneGroup, ZoneList


def zone(zone_id: str, name: str, level: int, town: bool = False) -> Zone:
    """A zone with only what the tests look at."""
    return Zone(
        id=zone_id,
        name=name,
        level=level,
        town=town,
        waypoint=True,
        parent_town=None,
        bosses=[],
        connections=[],
        stage=1,
    )


ZONES = ZoneList(
    source="test",
    license="test",
    groups=[
        ZoneGroup(
            name="Act 1",
            zones=[
                zone("G1_town", "Clearfell Encampment", 15, town=True),
                zone("G1_2", "Clearfell", 2),
            ],
        )
    ],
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

    def test_marks_the_towns_that_follow_with_a_house(self, qapp: object) -> None:
        route = Route(
            name="Test",
            sections=[
                Section(
                    name="Act 1",
                    steps=[Step(zone="G1_2"), Step(zone="G1_town"), Step(zone="G1_9")],
                )
            ],
        )
        view = StepView()

        view.show_step(route, 0, 2, ZONES)

        assert view.upcoming.text() == "Then: Clearfell Encampment\nThen: G1_9"
        assert view.upcoming.towns == [True, False]
        assert not view.grab().isNull()

    def test_upcoming_steps_show_no_window_of_their_own(
        self, qapp: QApplication
    ) -> None:
        view = StepView()
        windows = WindowsShown()
        qapp.installEventFilter(windows)

        view.show_step(ROUTE, 0, 2, ZONES)

        qapp.removeEventFilter(windows)
        assert windows.shown == []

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


class WindowsShown(QObject):
    """Notes the widgets that show as windows of their own."""

    def __init__(self) -> None:
        super().__init__()
        self.shown: list[QWidget] = []

    @override
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            event.type() is QEvent.Type.Show
            and isinstance(watched, QWidget)
            and watched.isWindow()
        ):
            self.shown.append(watched)
        return False


class TestLevelNoteView:
    def test_is_hidden_without_notes(self, qapp: object) -> None:
        assert LevelNoteView().isHidden()

    def test_shows_each_note_under_its_level(self, qapp: object) -> None:
        view = LevelNoteView()

        view.show_notes(
            [
                LevelNote(level=5, notes="Get a second skill"),
                LevelNote(level=12, notes="Swap to **Lightning Arrow**"),
            ]
        )

        assert not view.isHidden()
        assert [(heading.text(), text.text()) for heading, text in view.notes] == [
            ("Level 5", "Get a second skill"),
            ("Level 12", "Swap to Lightning Arrow"),
        ]

    def test_hides_the_text_of_a_note_without_one(self, qapp: object) -> None:
        view = LevelNoteView()

        view.show_notes([LevelNote(level=12)])

        [(heading, text)] = view.notes
        assert not heading.isHidden()
        assert text.isHidden()

    def test_shows_no_window_of_its_own(self, qapp: QApplication) -> None:
        # A note shown before it's in the view would briefly be a window: it
        # takes the foreground from the game, which hides the overlay.
        panel = QWidget()
        view = LevelNoteView()
        view.setParent(panel)  # Like on the Campaign Guide's panel.
        windows = WindowsShown()
        qapp.installEventFilter(windows)

        view.show_notes([LevelNote(level=12, notes="Swap to *Lightning Arrow*")])

        qapp.removeEventFilter(windows)
        assert windows.shown == []

    def test_hides_when_the_notes_go_away(self, qapp: object) -> None:
        view = LevelNoteView()
        view.show_notes([LevelNote(level=12)])

        view.show_notes([])

        assert view.isHidden()
        assert view.notes == []
