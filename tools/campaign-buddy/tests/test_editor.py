from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from poetk_campaign_buddy.editing import Position
from poetk_campaign_buddy.editor import (
    EDITOR_STATE_FILE_NAME,
    CampaignBuddyEditor,
    RouteEditor,
    ZonePicker,
    notes_from_text,
)
from poetk_campaign_buddy.route import (
    LevelNote,
    Route,
    Section,
    Step,
    load_route,
    save_route,
)
from poetk_campaign_buddy.zones import Zone, ZoneGroup, ZoneList
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QMessageBox
from pytestqt.qtbot import QtBot

from poetk import NoConfig
from poetk.client_log import ClientLog
from poetk.config import ConfigStore
from poetk.overlay import Overlay
from poetk.tool import ToolContext

ZONES = ZoneList(
    source="test",
    license="test",
    groups=[
        ZoneGroup(
            name="Act 1",
            zones=[
                Zone(id="G1_1", name="The Riverbank"),
                Zone(id="G1_2", name="Clearfell"),
                Zone(id="G1_3", name="Mud Burrow"),
            ],
        ),
        ZoneGroup(
            name="Act 4",
            zones=[Zone(id="G4_8a", name="Arastas"), Zone(id="G4_8b", name="Arastas")],
        ),
    ],
)

ROUTE = Route(
    name="League start",
    sections=[
        Section(
            name="Act 1",
            steps=[
                Step(zone="G1_2", notes=["Find Mud Burrow"]),
                Step(zone="G1_3", title="The Burrow", notes=["Kill the Devourer"]),
            ],
        ),
        Section(name="Act 4", steps=[]),
    ],
    levels=[LevelNote(level=5, notes=["Second skill"]), LevelNote(level=12)],
)


@pytest.fixture
def route_file(tmp_path: Path) -> Path:
    path = tmp_path / "route.json"
    save_route(ROUTE, path)
    return path


@pytest.fixture
def files() -> list[Path]:
    """The files the editor reported opening or saving."""
    return []


@pytest.fixture
def editor(qtbot: QtBot, files: list[Path]) -> RouteEditor:
    editor = RouteEditor(ZONES, files.append)
    qtbot.addWidget(editor)
    return editor


@pytest.fixture
def opened(editor: RouteEditor, route_file: Path) -> RouteEditor:
    editor.open_route(route_file)
    return editor


def outline(editor: RouteEditor) -> list[str]:
    return [editor.outline.item(row).text() for row in range(editor.outline.count())]


def select(editor: RouteEditor, position: Position) -> None:
    rows = [
        editor.outline.item(row).data(Qt.ItemDataRole.UserRole)
        for row in range(editor.outline.count())
    ]
    editor.outline.setCurrentRow(rows.index(position))


def answer_dialogs(
    monkeypatch: pytest.MonkeyPatch,
    *,
    save: Path | None = None,
    open_: Path | None = None,
    discard: bool = True,
) -> None:
    """Answer the editor's file and question dialogs instead of the user."""
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *args: (str(save or ""), "")
    )
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", lambda *args: (str(open_ or ""), "")
    )
    answer = (
        QMessageBox.StandardButton.Yes if discard else QMessageBox.StandardButton.No
    )
    monkeypatch.setattr(QMessageBox, "question", lambda *args: answer)


def test_notes_are_the_non_empty_lines() -> None:
    assert notes_from_text("  One \n\n Two\n") == ["One", "Two"]


class TestZonePicker:
    def test_groups_zones_and_tells_apart_names_used_twice(self, qapp: object) -> None:
        picker = ZonePicker(ZONES)

        assert [picker.itemText(row) for row in range(picker.count())] == [
            "Act 1",
            "  The Riverbank",
            "  Clearfell",
            "  Mud Burrow",
            "Act 4",
            "  Arastas (G4_8a)",
            "  Arastas (G4_8b)",
        ]

    def test_keeps_unknown_zones(self, qapp: object) -> None:
        picker = ZonePicker(ZONES)

        picker.set_zone("G9_1")

        assert picker.currentText() == "G9_1 (unknown zone)"
        assert picker.zone() == "G9_1"


class TestFiles:
    def test_starts_with_a_new_empty_route(self, editor: RouteEditor) -> None:
        assert editor.file_label.text() == "Unsaved route"
        assert editor.name.text() == "New route"
        assert outline(editor) == []
        assert not editor.add_step_button.isEnabled()

    def test_opening_shows_the_route(
        self, opened: RouteEditor, files: list[Path], route_file: Path
    ) -> None:
        assert opened.file_label.text() == "route.json"
        assert opened.name.text() == "League start"
        assert outline(opened) == [
            "Act 1",
            "    Clearfell",
            "    The Burrow",
            "Act 4",
        ]
        assert opened.selected() == Position(0)
        assert files == [route_file]

    def test_opening_a_missing_file_keeps_the_route(
        self, editor: RouteEditor, tmp_path: Path
    ) -> None:
        assert not editor.open_route(tmp_path / "gone.json")

        assert editor.status.text().startswith("Can't read gone.json: ")
        assert editor.name.text() == "New route"

    def test_opening_an_invalid_file_keeps_the_route(
        self, editor: RouteEditor, route_file: Path
    ) -> None:
        route_file.write_text('{"name": ""}', encoding="utf-8")

        assert not editor.open_route(route_file)

        assert editor.status.text().startswith("route.json isn't a valid route: ")

    def test_changes_are_marked_until_saved(
        self, opened: RouteEditor, route_file: Path, files: list[Path], qtbot: QtBot
    ) -> None:
        qtbot.keyClicks(opened.name, "!")

        assert opened.file_label.text() == "route.json *"
        assert opened.save()

        assert opened.file_label.text() == "route.json"
        assert opened.status.text() == "Saved route.json."
        assert load_route(route_file).name == "League start!"
        assert files == [route_file, route_file]

    def test_saving_a_new_route_asks_for_a_file(
        self, editor: RouteEditor, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        answer_dialogs(monkeypatch, save=tmp_path / "new.json")

        editor.save_button.click()

        assert editor.path == tmp_path / "new.json"
        assert load_route(tmp_path / "new.json").name == "New route"

    def test_cancelling_save_as_saves_nothing(
        self, opened: RouteEditor, monkeypatch: pytest.MonkeyPatch, route_file: Path
    ) -> None:
        answer_dialogs(monkeypatch, save=None)

        assert not opened.save_as()
        assert opened.path == route_file

    def test_invalid_route_isnt_saved(
        self, opened: RouteEditor, qtbot: QtBot, route_file: Path
    ) -> None:
        opened.section_name.selectAll()
        qtbot.keyClick(opened.section_name, "\b")

        assert not opened.save()

        assert opened.status.text() == (
            "Can't save: sections.0.name: String should have at least 1 character"
        )
        assert load_route(route_file) == ROUTE

    def test_tells_if_the_file_cant_be_written(
        self, editor: RouteEditor, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        answer_dialogs(monkeypatch, save=tmp_path / "gone" / "route.json")

        assert not editor.save()

        assert editor.status.text().startswith("Can't save route.json: ")

    def test_open_button_opens_the_chosen_file(
        self, editor: RouteEditor, route_file: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        answer_dialogs(monkeypatch, open_=route_file)

        editor.open_button.click()

        assert editor.name.text() == "League start"

    def test_cancelling_open_keeps_the_route(
        self, editor: RouteEditor, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        answer_dialogs(monkeypatch, open_=None)

        editor.open_button.click()

        assert editor.path is None

    def test_unsaved_changes_are_kept_unless_discarded(
        self,
        opened: RouteEditor,
        qtbot: QtBot,
        monkeypatch: pytest.MonkeyPatch,
        route_file: Path,
    ) -> None:
        qtbot.keyClicks(opened.name, "!")
        answer_dialogs(monkeypatch, open_=route_file, discard=False)

        opened.new_button.click()
        opened.open_button.click()

        assert opened.name.text() == "League start!"

    def test_new_route_after_discarding_changes(
        self, opened: RouteEditor, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        qtbot.keyClicks(opened.name, "!")
        answer_dialogs(monkeypatch, discard=True)

        opened.new_button.click()

        assert opened.name.text() == "New route"
        assert opened.path is None
        assert opened.file_label.text() == "Unsaved route"


class TestSteps:
    def test_selected_section_shows_its_name_and_first_step(
        self, opened: RouteEditor
    ) -> None:
        assert opened.section_name.text() == "Act 1"
        assert opened.preview.title.text() == "Clearfell"

    def test_empty_section_previews_a_message(self, opened: RouteEditor) -> None:
        select(opened, Position(1))

        assert opened.preview.notes.text() == "This section has no steps yet."

    def test_selected_step_shows_its_fields_and_preview(
        self, opened: RouteEditor
    ) -> None:
        select(opened, Position(0, 1))

        assert opened.zone.zone() == "G1_3"
        assert opened.step_title.text() == "The Burrow"
        assert opened.step_title.placeholderText() == "Mud Burrow"
        assert opened.step_notes.toPlainText() == "Kill the Devourer"
        assert opened.preview.title.text() == "The Burrow"

    def test_renaming_a_section(self, opened: RouteEditor, qtbot: QtBot) -> None:
        qtbot.keyClicks(opened.section_name, " start")

        assert opened.route.sections[0].name == "Act 1 start"
        assert outline(opened)[0] == "Act 1 start"

    def test_editing_a_steps_notes_and_title(
        self, opened: RouteEditor, qtbot: QtBot
    ) -> None:
        select(opened, Position(0, 0))

        opened.step_notes.setPlainText("Find Mud Burrow\n\nSkip the altar")
        qtbot.keyClicks(opened.step_title, "Clearfell first")

        step = opened.route.sections[0].steps[0]
        assert step.notes == ["Find Mud Burrow", "Skip the altar"]
        assert step.title == "Clearfell first"
        assert outline(opened)[1] == "    Clearfell first"
        assert opened.preview.notes.text() == "• Find Mud Burrow\n• Skip the altar"

    def test_choosing_a_zone(self, opened: RouteEditor) -> None:
        select(opened, Position(0, 0))

        opened.zone.setCurrentIndex(opened.zone.findData("G1_1"))

        assert opened.route.sections[0].steps[0].zone == "G1_1"
        assert outline(opened)[1] == "    The Riverbank"
        assert opened.step_title.placeholderText() == "The Riverbank"

    def test_adding_sections_and_steps(self, editor: RouteEditor) -> None:
        editor.add_section_button.click()
        editor.add_step_button.click()

        assert outline(editor) == ["Section 1", "    The Riverbank"]
        assert editor.selected() == Position(0, 0)
        assert editor.file_label.text() == "Unsaved route *"

    def test_removing_and_moving(self, opened: RouteEditor) -> None:
        select(opened, Position(0, 1))

        opened.down_button.click()
        assert outline(opened) == ["Act 1", "    Clearfell", "Act 4", "    The Burrow"]

        opened.up_button.click()
        opened.up_button.click()
        assert outline(opened)[:3] == ["Act 1", "    The Burrow", "    Clearfell"]

        opened.remove_button.click()
        assert outline(opened) == ["Act 1", "    Clearfell", "Act 4"]

    def test_removing_the_last_section_leaves_nothing_selected(
        self, editor: RouteEditor
    ) -> None:
        editor.add_section_button.click()

        editor.remove_button.click()

        assert editor.selected() is None
        assert editor.details.currentIndex() == 0
        assert not editor.remove_button.isEnabled()


class TestLevelNotes:
    def test_lists_level_notes_with_the_first_selected(
        self, opened: RouteEditor
    ) -> None:
        levels = opened.level_list

        assert [levels.item(row).text() for row in range(levels.count())] == [
            "Level 5",
            "Level 12",
        ]
        assert opened.level.value() == 5
        assert opened.level_notes.toPlainText() == "Second skill"

    def test_fields_are_disabled_without_level_notes(self, editor: RouteEditor) -> None:
        assert not editor.level.isEnabled()
        assert not editor.remove_level_button.isEnabled()

    def test_adding_and_editing_a_level_note(self, opened: RouteEditor) -> None:
        opened.add_level_button.click()
        opened.level_notes.setPlainText("Respec")

        assert opened.route.levels[-1] == LevelNote(level=13, notes=["Respec"])

    def test_changing_the_level_keeps_the_notes_sorted(
        self, opened: RouteEditor
    ) -> None:
        opened.level.setValue(20)

        assert [note.level for note in opened.route.levels] == [12, 20]
        assert opened.selected_level_note() == LevelNote(
            level=20, notes=["Second skill"]
        )

    def test_removing_a_level_note(self, opened: RouteEditor) -> None:
        opened.remove_level_button.click()

        assert [note.level for note in opened.route.levels] == [12]
        assert opened.level.value() == 12

    def test_add_does_nothing_if_every_level_has_a_note(
        self, editor: RouteEditor
    ) -> None:
        for _ in range(101):
            editor.add_level_button.click()

        assert editor.level_list.count() == 100


type StartTool = Callable[[], CampaignBuddyEditor]


@pytest.fixture
def start_tool(
    config_store: ConfigStore,
    client_log: ClientLog,
    overlay: Overlay,
    tool_data_root: Path,
) -> Iterator[StartTool]:
    """Start the editor tool, as poetk does. Can start it again, like a restart."""
    section = config_store.register("tools.campaign-buddy-editor", NoConfig)
    contexts: list[ToolContext[NoConfig]] = []

    def start() -> CampaignBuddyEditor:
        for context in contexts:
            context.close()
        context = ToolContext(
            CampaignBuddyEditor.name,
            section,
            client_log,
            overlay,
            data_dir=tool_data_root / "campaign-buddy-editor",
        )
        contexts.append(context)
        tool = CampaignBuddyEditor(context)
        tool.start()
        return tool

    yield start
    for context in contexts:
        context.close()


class TestTool:
    def test_starts_with_a_new_route(self, start_tool: StartTool) -> None:
        tool = start_tool()

        assert tool.editor.path is None

    def test_reopens_the_last_file(
        self, start_tool: StartTool, route_file: Path
    ) -> None:
        start_tool().editor.open_route(route_file)

        tool = start_tool()

        assert tool.editor.path == route_file

    def test_ignores_an_unreadable_state_file(
        self, start_tool: StartTool, tool_data_root: Path
    ) -> None:
        state = tool_data_root / "campaign-buddy-editor" / EDITOR_STATE_FILE_NAME
        state.parent.mkdir(parents=True)
        state.write_text("not json", encoding="utf-8")

        tool = start_tool()

        assert tool.editor.path is None
