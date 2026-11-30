import pytest
from poetk_campaign_buddy.panel import (
    LevelNoteView,
    MarkdownView,
    StepView,
    add_group_header,
    step_title,
)
from poetk_campaign_buddy.route import LevelNote, Route, Section, Step
from poetk_campaign_buddy.zones import Zone, ZoneGroup, ZoneList
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox

ZONES = ZoneList(
    source="test",
    license="test",
    groups=[ZoneGroup(name="Act 1", zones=[Zone(id="G1_2", name="Clearfell")])],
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


class TestMarkdownView:
    def test_renders_markdown(self, qapp: object) -> None:
        view = MarkdownView()

        view.show_markdown("**Beira**: +10% *cold* res")

        assert view.text() == "Beira: +10% cold res"

    def test_plain_text_keeps_markdown_characters(self, qapp: object) -> None:
        view = MarkdownView()

        view.show_text("Can't read my_route*.json")

        assert view.text() == "Can't read my_route*.json"

    def test_is_as_tall_as_its_text(self, qapp: object) -> None:
        view = MarkdownView()
        view.show_markdown("One line")
        one_line = view.height()

        view.show_markdown("- One\n- Two\n- Three")

        assert view.height() > one_line


def is_enabled(combo: QComboBox, row: int) -> bool:
    model = combo.model()
    return bool(model.flags(model.index(row, 0)) & Qt.ItemFlag.ItemIsEnabled)


def test_group_header_cannot_be_selected(qapp: object) -> None:
    combo = QComboBox()

    add_group_header(combo, "Act 1")
    combo.addItem("Clearfell")

    assert not is_enabled(combo, 0)
    assert is_enabled(combo, 1)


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
