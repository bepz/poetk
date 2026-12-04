import time
from collections.abc import Callable, Iterator
from importlib.metadata import entry_points
from pathlib import Path
from typing import Any

import pytest
from poetk_notes.notes import NotesFolder
from poetk_notes.panel import NOTE_HEIGHT
from poetk_notes.tool import (
    NO_NOTES_MESSAGE,
    NOTES_FOLDER_NAME,
    NotePanel,
    Notes,
    NotesConfig,
)
from PySide6.QtCore import QModelIndex, QPoint, Qt, QUrl
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QFrame, QListWidget, QPushButton
from pytestqt.qtbot import QtBot

from poetk import OverlayMode
from poetk.testing import (
    ConfigSection,
    FakeHotkeys,
    Overlay,
    OverlayPanel,
    ToolTester,
)

type StartTool = Callable[[], Notes]


@pytest.fixture
def tester(qapp: object, tmp_path: Path) -> Iterator[ToolTester[Notes]]:
    tester = ToolTester(Notes, tmp_path, tool_id="notes")
    yield tester
    tester.stop()


@pytest.fixture
def hotkeys(tester: ToolTester[Notes]) -> FakeHotkeys:
    return tester.hotkeys


@pytest.fixture
def data_dir(tester: ToolTester[Notes]) -> Path:
    return tester.data_dir


@pytest.fixture
def overlay(tester: ToolTester[Notes]) -> Overlay:
    return tester.overlay


@pytest.fixture
def folder(data_dir: Path) -> NotesFolder:
    return NotesFolder(data_dir / NOTES_FOLDER_NAME)


@pytest.fixture
def add_notes(folder: NotesFolder) -> Callable[..., None]:
    """Write notes, given as title and Markdown, oldest first."""

    def add(**notes: str) -> None:
        for title, markdown in notes.items():
            folder.write(title.replace("_", " "), markdown)
            time.sleep(0.01)  # Files made within a millisecond share a time.

    return add


@pytest.fixture
def config(tester: ToolTester[Notes]) -> ConfigSection[Any]:
    return tester.config


@pytest.fixture
def start_tool(tester: ToolTester[Notes]) -> StartTool:
    """Start the tool, as poetk does. Can start it again, like a restart."""
    return tester.start


@pytest.fixture
def tool(start_tool: StartTool, overlay: Overlay) -> Notes:
    tool = start_tool()
    overlay.mode = OverlayMode.INTERACTIVE
    return tool


@pytest.fixture
def two_notes(
    add_notes: Callable[..., None], start_tool: StartTool, overlay: Overlay
) -> Notes:
    add_notes(Act_1="One", Act_2="Two")
    tool = start_tool()
    overlay.mode = OverlayMode.INTERACTIVE
    return tool


def click(qtbot: QtBot, button: QPushButton) -> None:
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)


def listed(tool: Notes) -> list[str]:
    """The notes in the editor's list."""
    notes = tool.controls.notes
    return [notes.item(row).text() for row in range(notes.count())]


def choose(tool: Notes, title: str) -> None:
    """Open the note ``title`` in the editor."""
    tool.controls.notes.setCurrentRow(listed(tool).index(title))


def switch_to_passive(overlay: Overlay) -> None:
    overlay.mode = OverlayMode.PASSIVE


def type_text(tool: Notes, markdown: str) -> None:
    tool.editor.setPlainText(markdown)


def offered(note_panel: NotePanel) -> list[str]:
    """The notes the panel's chooser offers."""
    notes = note_panel.chooser.notes
    return [notes.itemText(index) for index in range(notes.count())]


def pick(note_panel: NotePanel, title: str) -> None:
    """Choose the note ``title`` for ``note_panel``."""
    notes = note_panel.chooser.notes
    notes.setCurrentIndex(notes.findText(title))


def shown(tool: Notes) -> list[str]:
    """What the note panels show, rendered."""
    return [note_panel.view.text() for note_panel in tool.note_panels]


def overlay_panel(overlay: Overlay, panel_id: str) -> OverlayPanel:
    return next(panel for panel in overlay.panels if panel.id == panel_id)


def frame(overlay: Overlay, panel_id: str) -> QFrame:
    return overlay_panel(overlay, panel_id).frame


def close(overlay: Overlay, note_panel: NotePanel) -> None:
    """Click the close button in the title of ``note_panel``."""
    panel_id = f"notes.note-{note_panel.shown.key}"
    overlay_panel(overlay, panel_id).close_button.click()


def test_is_registered_as_poetk_tool() -> None:
    (entry_point,) = entry_points(group="poetk.tools", name="notes")

    assert entry_point.load() is Notes


class TestNotePanel:
    def test_without_notes_it_says_how_to_start(self, tool: Notes) -> None:
        [note_panel] = tool.note_panels

        assert note_panel.view.text() == NO_NOTES_MESSAGE
        assert note_panel.panel.title == "Notes"
        assert offered(note_panel) == []
        assert not tool.editor.isEnabled()
        for button in (tool.controls.rename, tool.controls.delete):
            assert not button.isEnabled()

    def test_shows_the_first_note_on_start(
        self, add_notes: Callable[..., None], start_tool: StartTool
    ) -> None:
        add_notes(Act_1="- Kill the **Devourer**", Act_2="")

        tool = start_tool()

        [note_panel] = tool.note_panels
        assert note_panel.view.text() == "Kill the Devourer"
        assert note_panel.panel.title == "Notes (Act 1)"
        assert offered(note_panel) == ["Act 1", "Act 2"]

    def test_choosing_a_note_shows_it(self, two_notes: Notes) -> None:
        pick(two_notes.note_panels[0], "Act 2")

        assert shown(two_notes) == ["Two"]
        assert two_notes.note_panels[0].panel.title == "Notes (Act 2)"
        assert two_notes.editing == "Act 1"

    def test_chosen_note_is_remembered(
        self, two_notes: Notes, start_tool: StartTool
    ) -> None:
        pick(two_notes.note_panels[0], "Act 2")

        assert shown(start_tool()) == ["Two"]

    def test_chooser_only_shows_in_interactive_mode(
        self, two_notes: Notes, overlay: Overlay
    ) -> None:
        chooser = two_notes.note_panels[0].chooser
        assert not chooser.isHidden()

        overlay.mode = OverlayMode.PASSIVE

        assert chooser.isHidden()

    def test_unreadable_note_says_why(
        self,
        add_notes: Callable[..., None],
        start_tool: StartTool,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        add_notes(Act_1="One")

        def read(self: NotesFolder, title: str) -> str:
            raise PermissionError(13, "Permission denied")

        monkeypatch.setattr(NotesFolder, "read", read)
        tool = start_tool()

        assert tool.controls.status.text() == "Can't read Act 1: Permission denied"

    def test_unreadable_note_on_a_panel_says_why(
        self,
        two_notes: Notes,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def read(self: NotesFolder, title: str) -> str:
            raise PermissionError(13, "Permission denied")

        monkeypatch.setattr(NotesFolder, "read", read)

        pick(two_notes.note_panels[0], "Act 2")

        assert shown(two_notes) == ["Can't read Act 2: Permission denied"]

    @pytest.mark.parametrize("mode", [OverlayMode.PASSIVE, OverlayMode.INTERACTIVE])
    def test_long_note_is_note_height_tall(
        self,
        add_notes: Callable[..., None],
        start_tool: StartTool,
        overlay: Overlay,
        qtbot: QtBot,
        mode: OverlayMode,
    ) -> None:
        add_notes(Long="\n".join(f"- Line {n}" for n in range(40)))
        tool = start_tool()
        overlay.show()
        overlay.mode = mode
        qtbot.waitExposed(overlay.window)

        view = tool.note_panels[0].view
        qtbot.waitUntil(lambda: view.height() == NOTE_HEIGHT)

    @pytest.mark.parametrize("mode", [OverlayMode.PASSIVE, OverlayMode.INTERACTIVE])
    def test_panel_is_as_small_as_its_content(
        self,
        add_notes: Callable[..., None],
        start_tool: StartTool,
        overlay: Overlay,
        qtbot: QtBot,
        mode: OverlayMode,
    ) -> None:
        add_notes(Act_1="A rather long line " * 10)
        start_tool()
        overlay.show()
        qtbot.waitExposed(overlay.window)

        overlay.mode = mode

        note = frame(overlay, "notes.note-1")
        qtbot.waitUntil(lambda: note.size() == note.sizeHint())

    def test_notes_folder_option_chooses_the_folder(
        self,
        config: ConfigSection[NotesConfig],
        tool: Notes,
        tmp_path: Path,
    ) -> None:
        NotesFolder(tmp_path / "mine").write("Mine", "Hello")

        config.update(NotesConfig(notes_folder=tmp_path / "mine"))

        assert listed(tool) == ["Mine"]
        assert shown(tool) == ["Hello"]
        assert tool.editor.toPlainText() == "Hello"


class TestSeveralNotePanels:
    def test_new_note_panel_shows_the_note_in_the_editor(
        self, two_notes: Notes, overlay: Overlay, qtbot: QtBot
    ) -> None:
        choose(two_notes, "Act 2")

        click(qtbot, two_notes.controls.new_panel)

        assert shown(two_notes) == ["One", "Two"]
        assert "notes.note-2" in [panel.id for panel in overlay.panels]

    def test_each_panel_shows_its_own_note(
        self, two_notes: Notes, qtbot: QtBot
    ) -> None:
        click(qtbot, two_notes.controls.new_panel)

        pick(two_notes.note_panels[1], "Act 2")

        assert shown(two_notes) == ["One", "Two"]

    def test_note_panels_are_remembered(
        self, two_notes: Notes, start_tool: StartTool, qtbot: QtBot
    ) -> None:
        click(qtbot, two_notes.controls.new_panel)
        pick(two_notes.note_panels[1], "Act 2")

        assert shown(start_tool()) == ["One", "Two"]

    def test_closing_removes_the_panel(
        self,
        two_notes: Notes,
        start_tool: StartTool,
        overlay: Overlay,
        qtbot: QtBot,
    ) -> None:
        click(qtbot, two_notes.controls.new_panel)
        pick(two_notes.note_panels[1], "Act 2")

        close(overlay, two_notes.note_panels[0])

        assert shown(two_notes) == ["Two"]
        assert "notes.note-1" not in [panel.id for panel in overlay.panels]
        assert shown(start_tool()) == ["Two"]

    def test_the_last_panel_can_be_closed_too(
        self,
        two_notes: Notes,
        start_tool: StartTool,
        overlay: Overlay,
        qtbot: QtBot,
    ) -> None:
        close(overlay, two_notes.note_panels[0])

        assert two_notes.note_panels == []
        assert [panel.id for panel in overlay.panels] == ["notes.editor"]
        assert start_tool().note_panels == []

    def test_new_note_panel_after_closing_all(
        self, two_notes: Notes, overlay: Overlay, qtbot: QtBot
    ) -> None:
        close(overlay, two_notes.note_panels[0])
        choose(two_notes, "Act 2")

        click(qtbot, two_notes.controls.new_panel)

        assert shown(two_notes) == ["Two"]
        assert [panel.id for panel in overlay.panels] == [
            "notes.editor",
            "notes.note-1",
        ]

    def test_hotkey_without_note_panels_does_nothing(
        self,
        config: ConfigSection[NotesConfig],
        two_notes: Notes,
        hotkeys: FakeHotkeys,
        overlay: Overlay,
        qtbot: QtBot,
    ) -> None:
        close(overlay, two_notes.note_panels[0])
        config.update(NotesConfig(toggle_hotkey="Ctrl+F5"))

        hotkeys.press("Ctrl+F5")

        assert overlay.hidden_panels == set()

    def test_new_panels_get_new_keys(
        self, two_notes: Notes, overlay: Overlay, qtbot: QtBot
    ) -> None:
        click(qtbot, two_notes.controls.new_panel)
        close(overlay, two_notes.note_panels[0])

        click(qtbot, two_notes.controls.new_panel)

        ids = [panel.id for panel in overlay.panels]
        assert ids == ["notes.editor", "notes.note-2", "notes.note-3"]


class TestEditing:
    def test_editor_shows_the_markdown(self, two_notes: Notes) -> None:
        assert two_notes.editing == "Act 1"
        assert two_notes.editor.toPlainText() == "One"
        assert two_notes.editor_panel.is_open

    def test_choosing_a_note_edits_it(self, two_notes: Notes) -> None:
        choose(two_notes, "Act 2")

        assert two_notes.editing == "Act 2"
        assert two_notes.editor.toPlainText() == "Two"
        assert shown(two_notes) == ["One"]

    def test_note_in_the_editor_is_remembered(
        self, two_notes: Notes, start_tool: StartTool
    ) -> None:
        choose(two_notes, "Act 2")

        assert start_tool().editing == "Act 2"

    def test_note_list_is_left_of_the_editor(
        self, two_notes: Notes, overlay: Overlay, qtbot: QtBot
    ) -> None:
        overlay.show()
        qtbot.waitExposed(overlay.window)

        controls, editor = two_notes.controls.geometry(), two_notes.editor.geometry()

        assert controls.right() < editor.left()
        assert controls.top() == editor.top()

    def test_edits_show_on_the_note_panels_right_away(
        self, two_notes: Notes, qtbot: QtBot
    ) -> None:
        click(qtbot, two_notes.controls.new_panel)

        type_text(two_notes, "- One, *edited*")

        assert shown(two_notes) == ["One, edited", "One, edited"]

    def test_edits_are_saved_after_a_pause(
        self, two_notes: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        type_text(two_notes, "One, edited")

        assert folder.read("Act 1") == "One"
        qtbot.waitUntil(lambda: folder.read("Act 1") == "One, edited", timeout=3000)

    @pytest.mark.parametrize(
        "leave",
        [
            lambda tool, overlay: choose(tool, "Act 2"),
            lambda tool, overlay: switch_to_passive(overlay),
            lambda tool, overlay: tool.stop(),
        ],
        ids=["other note", "passive mode", "stop"],
    )
    def test_edits_are_saved_right_away_when_leaving(
        self,
        two_notes: Notes,
        folder: NotesFolder,
        overlay: Overlay,
        leave: Callable[[Notes, Overlay], None],
    ) -> None:
        type_text(two_notes, "- One, *edited*")

        leave(two_notes, overlay)

        assert folder.read("Act 1") == "- One, *edited*"

    def test_failed_save_keeps_the_edits(
        self, two_notes: Notes, folder: NotesFolder, overlay: Overlay
    ) -> None:
        folder.delete("Act 1")
        (folder.path / "Act 1.md").mkdir()
        type_text(two_notes, "One, edited")

        overlay.mode = OverlayMode.PASSIVE

        assert two_notes.controls.status.text().startswith("Can't save Act 1:")
        assert two_notes.editor.toPlainText() == "One, edited"


class TestManaging:
    def test_new_note_opens_in_the_editor(
        self, tool: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        click(qtbot, tool.controls.new)
        click(qtbot, tool.controls.new)

        assert folder.titles() == ["Untitled", "Untitled 2"]
        assert tool.editing == "Untitled 2"
        assert tool.editor.isEnabled()
        assert offered(tool.note_panels[0]) == ["Untitled", "Untitled 2"]

    def test_failed_new_note_says_why(
        self,
        config: ConfigSection[NotesConfig],
        tool: Notes,
        tmp_path: Path,
        qtbot: QtBot,
    ) -> None:
        not_a_folder = tmp_path / "file"
        not_a_folder.touch()
        config.update(NotesConfig(notes_folder=not_a_folder))

        click(qtbot, tool.controls.new)

        assert tool.controls.status.text().startswith("Can't create a note:")

    def test_rename_renames_the_note_in_the_editor(
        self, two_notes: Notes, qtbot: QtBot
    ) -> None:
        click(qtbot, two_notes.controls.rename)
        assert two_notes.controls.renaming
        assert two_notes.controls.title.text() == "Act 1"
        two_notes.controls.title.setText("Clearfell")
        click(qtbot, two_notes.controls.confirm_rename)

        assert not two_notes.controls.renaming
        assert listed(two_notes) == ["Clearfell", "Act 2"]
        [note_panel] = two_notes.note_panels
        assert note_panel.shown.note == "Clearfell"
        assert note_panel.panel.title == "Notes (Clearfell)"

    def test_enter_renames_too(self, two_notes: Notes, qtbot: QtBot) -> None:
        click(qtbot, two_notes.controls.rename)
        two_notes.controls.title.setText("Clearfell")

        qtbot.keyClick(two_notes.controls.title, Qt.Key.Key_Return)

        assert two_notes.editing == "Clearfell"

    def test_rename_saves_edits_first(
        self, two_notes: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        type_text(two_notes, "One, edited")
        click(qtbot, two_notes.controls.rename)
        two_notes.controls.title.setText("Clearfell")

        click(qtbot, two_notes.controls.confirm_rename)

        assert folder.read("Clearfell") == "One, edited"

    def test_unusable_title_says_why(self, two_notes: Notes, qtbot: QtBot) -> None:
        click(qtbot, two_notes.controls.rename)
        two_notes.controls.title.setText("act 2")

        click(qtbot, two_notes.controls.confirm_rename)

        assert two_notes.controls.renaming
        assert two_notes.controls.title_problem.text() == (
            "There is a note called act 2 already."
        )

    def test_failed_rename_says_why(
        self, two_notes: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        (folder.path / "Taken.md").mkdir()
        click(qtbot, two_notes.controls.rename)
        two_notes.controls.title.setText("Taken")

        click(qtbot, two_notes.controls.confirm_rename)

        assert two_notes.controls.title_problem.text().startswith("Can't rename:")

    def test_rename_can_be_cancelled(self, two_notes: Notes, qtbot: QtBot) -> None:
        click(qtbot, two_notes.controls.rename)

        click(qtbot, two_notes.controls.cancel_rename)

        assert not two_notes.controls.renaming
        assert two_notes.editing == "Act 1"

    def test_delete_asks_then_edits_and_shows_the_next_note(
        self,
        add_notes: Callable[..., None],
        start_tool: StartTool,
        folder: NotesFolder,
        qtbot: QtBot,
    ) -> None:
        add_notes(Act_1="One", Act_2="Two", Act_3="Three")
        tool = start_tool()
        choose(tool, "Act 2")
        pick(tool.note_panels[0], "Act 2")

        click(qtbot, tool.controls.delete)
        assert tool.controls.deleting
        assert tool.controls.delete_question.text() == "Delete Act 2?"
        click(qtbot, tool.controls.confirm_delete)

        assert folder.titles() == ["Act 1", "Act 3"]
        assert tool.editing == "Act 3"
        assert shown(tool) == ["Three"]

    def test_deleting_the_last_note_edits_the_first(
        self, two_notes: Notes, qtbot: QtBot
    ) -> None:
        choose(two_notes, "Act 2")

        click(qtbot, two_notes.controls.delete)
        click(qtbot, two_notes.controls.confirm_delete)

        assert two_notes.editing == "Act 1"

    def test_deleting_the_only_note_leaves_none(
        self, add_notes: Callable[..., None], start_tool: StartTool, qtbot: QtBot
    ) -> None:
        add_notes(Act_1="One")
        tool = start_tool()

        click(qtbot, tool.controls.delete)
        click(qtbot, tool.controls.confirm_delete)

        assert tool.editing is None
        assert shown(tool) == [NO_NOTES_MESSAGE]

    def test_delete_can_be_cancelled(
        self, two_notes: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        click(qtbot, two_notes.controls.delete)

        click(qtbot, two_notes.controls.cancel_delete)

        assert not two_notes.controls.deleting
        assert folder.titles() == ["Act 1", "Act 2"]

    def test_failed_delete_says_why(
        self, two_notes: Notes, monkeypatch: pytest.MonkeyPatch, qtbot: QtBot
    ) -> None:
        def delete(self: NotesFolder, title: str) -> None:
            raise PermissionError(13, "Permission denied")

        monkeypatch.setattr(NotesFolder, "delete", delete)
        click(qtbot, two_notes.controls.delete)
        click(qtbot, two_notes.controls.confirm_delete)

        assert two_notes.controls.status.text() == (
            "Can't delete Act 1: Permission denied"
        )
        assert two_notes.editing == "Act 1"

    def test_passive_mode_cancels_renaming_and_deleting(
        self, two_notes: Notes, overlay: Overlay, qtbot: QtBot
    ) -> None:
        click(qtbot, two_notes.controls.rename)
        click(qtbot, two_notes.controls.delete)

        overlay.mode = OverlayMode.PASSIVE

        assert not two_notes.controls.renaming
        assert not two_notes.controls.deleting


class TestOrder:
    @pytest.fixture
    def ordered(self, add_notes: Callable[..., None], start_tool: StartTool) -> Notes:
        add_notes(Act_1="", Act_2="", Act_3="")
        return start_tool()

    def move(self, tool: Notes, row: int, before: int) -> None:
        """Move a row like dragging it in the list does."""
        model = tool.controls.notes.model()
        model.moveRow(QModelIndex(), row, QModelIndex(), before)

    def test_moved_note_keeps_its_place(
        self, ordered: Notes, start_tool: StartTool
    ) -> None:
        self.move(ordered, 2, 0)

        assert offered(ordered.note_panels[0]) == ["Act 3", "Act 1", "Act 2"]
        assert listed(start_tool()) == ["Act 3", "Act 1", "Act 2"]

    def test_new_notes_go_to_the_end(self, ordered: Notes, qtbot: QtBot) -> None:
        self.move(ordered, 2, 0)

        click(qtbot, ordered.controls.new)

        assert listed(ordered) == ["Act 3", "Act 1", "Act 2", "Untitled"]

    def test_renamed_note_keeps_its_place(self, ordered: Notes, qtbot: QtBot) -> None:
        self.move(ordered, 0, 3)
        choose(ordered, "Act 1")
        click(qtbot, ordered.controls.rename)
        ordered.controls.title.setText("Clearfell")

        click(qtbot, ordered.controls.confirm_rename)

        assert listed(ordered) == ["Act 2", "Act 3", "Clearfell"]

    def test_deleting_edits_the_next_note_in_order(
        self, ordered: Notes, qtbot: QtBot
    ) -> None:
        self.move(ordered, 2, 0)
        choose(ordered, "Act 3")

        click(qtbot, ordered.controls.delete)
        click(qtbot, ordered.controls.confirm_delete)

        assert ordered.editing == "Act 1"
        assert listed(ordered) == ["Act 1", "Act 2"]

    def test_notes_added_outside_go_to_the_end(
        self,
        ordered: Notes,
        add_notes: Callable[..., None],
        start_tool: StartTool,
    ) -> None:
        self.move(ordered, 2, 0)
        add_notes(Act_0="")

        assert listed(start_tool()) == ["Act 3", "Act 1", "Act 2", "Act 0"]


class TestChecklists:
    NOTE = "# Act 1\n- [ ] Get the gem\n- [x] Talk to Renly\n\n[Wiki](https://www.poe2wiki.net/)"

    @pytest.fixture
    def checklist(
        self,
        add_notes: Callable[..., None],
        start_tool: StartTool,
        overlay: Overlay,
        qtbot: QtBot,
    ) -> Notes:
        add_notes(Act_1=self.NOTE, Act_2="Two")
        tool = start_tool()
        overlay.show()
        overlay.mode = OverlayMode.INTERACTIVE
        qtbot.waitExposed(overlay.window)
        return tool

    def click_line(self, tool: Notes, qtbot: QtBot, text: str) -> None:
        """Click the line of the note panel that starts with ``text``, on its text."""
        rendered = tool.note_panels[0].view
        block = rendered.document().begin()
        while not block.text().startswith(text):
            block = block.next()
        # Just before the third character, wherever the fonts put it.
        cursor = QTextCursor(block)
        cursor.setPosition(block.position() + 2)
        caret = rendered.cursorRect(cursor).center()
        position = QPoint(caret.x() - 2, caret.y())
        qtbot.mouseClick(rendered.viewport(), Qt.MouseButton.LeftButton, pos=position)

    @pytest.mark.parametrize(
        ("line", "saved"),
        [
            ("Get the gem", "- [x] Get the gem\n- [x] Talk to Renly"),
            ("Talk to Renly", "- [ ] Get the gem\n- [ ] Talk to Renly"),
        ],
    )
    @pytest.mark.parametrize("editing", ["Act 1", "Act 2"])
    def test_clicking_a_task_toggles_and_saves_it(
        self,
        checklist: Notes,
        folder: NotesFolder,
        qtbot: QtBot,
        line: str,
        saved: str,
        editing: str,
    ) -> None:
        choose(checklist, editing)

        self.click_line(checklist, qtbot, line)

        assert saved in folder.read("Act 1")
        assert saved in checklist.note_panels[0].view.toMarkdown()

    def test_clicking_a_task_of_the_note_in_the_editor_changes_it_there(
        self, checklist: Notes, qtbot: QtBot
    ) -> None:
        self.click_line(checklist, qtbot, "Get the gem")

        assert "- [x] Get the gem" in checklist.editor.toPlainText()

    def test_clicking_a_task_shows_it_on_other_panels(
        self, checklist: Notes, qtbot: QtBot
    ) -> None:
        choose(checklist, "Act 2")
        click(qtbot, checklist.controls.new_panel)
        pick(checklist.note_panels[1], "Act 1")

        self.click_line(checklist, qtbot, "Get the gem")

        assert "- [x] Get the gem" in checklist.note_panels[1].view.toMarkdown()

    def test_failed_save_of_a_task_says_why(
        self,
        checklist: Notes,
        folder: NotesFolder,
        monkeypatch: pytest.MonkeyPatch,
        qtbot: QtBot,
    ) -> None:
        choose(checklist, "Act 2")

        def write(self: NotesFolder, title: str, markdown: str) -> None:
            raise PermissionError(13, "Permission denied")

        monkeypatch.setattr(NotesFolder, "write", write)
        self.click_line(checklist, qtbot, "Get the gem")

        assert checklist.controls.status.text() == (
            "Can't save Act 1: Permission denied"
        )
        assert folder.read("Act 1") == self.NOTE

    def test_clicking_other_text_changes_nothing(
        self, checklist: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        self.click_line(checklist, qtbot, "Act 1")

        assert folder.read("Act 1") == self.NOTE

    def test_clicking_a_link_follows_it(
        self, checklist: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        rendered = checklist.note_panels[0].view
        # Record the link instead of opening a browser.
        rendered.setOpenExternalLinks(False)
        rendered.setOpenLinks(False)
        clicked: list[QUrl] = []
        rendered.anchorClicked.connect(clicked.append)

        self.click_line(checklist, qtbot, "Wiki")

        assert folder.read("Act 1") == self.NOTE
        assert clicked == [QUrl("https://www.poe2wiki.net/")]


class TestSearch:
    @pytest.fixture
    def searchable(
        self, add_notes: Callable[..., None], start_tool: StartTool, overlay: Overlay
    ) -> Notes:
        add_notes(Act_1="Kill the Devourer", Act_2="Find the caravan", Bosses="")
        tool = start_tool()
        overlay.mode = OverlayMode.INTERACTIVE
        return tool

    def search(self, tool: Notes, query: str) -> None:
        tool.controls.search.setText(query)

    def test_search_filters_by_title_and_content(self, searchable: Notes) -> None:
        self.search(searchable, "CARAVAN")
        assert listed(searchable) == ["Act 2"]

        self.search(searchable, "act")
        assert listed(searchable) == ["Act 1", "Act 2"]

    def test_clearing_the_search_lists_all_notes(self, searchable: Notes) -> None:
        self.search(searchable, "caravan")

        self.search(searchable, "")

        assert listed(searchable) == ["Act 1", "Act 2", "Bosses"]

    def test_note_in_the_editor_stays_while_filtered_out(
        self, searchable: Notes
    ) -> None:
        self.search(searchable, "caravan")

        assert searchable.editing == "Act 1"
        assert searchable.controls.notes.currentItem() is None
        assert searchable.controls.rename.isEnabled()

    def test_choosing_a_result_edits_it(self, searchable: Notes) -> None:
        self.search(searchable, "caravan")

        choose(searchable, "Act 2")

        assert searchable.editing == "Act 2"

    def test_search_finds_unsaved_edits(self, searchable: Notes) -> None:
        type_text(searchable, "Kill Beira")

        self.search(searchable, "beira")

        assert listed(searchable) == ["Act 1"]

    def test_unreadable_notes_are_not_found(
        self, searchable: Notes, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def read(self: NotesFolder, title: str) -> str:
            raise PermissionError(13, "Permission denied")

        monkeypatch.setattr(NotesFolder, "read", read)

        self.search(searchable, "caravan")

        assert listed(searchable) == []

    def test_dragging_is_off_while_filtered(self, searchable: Notes) -> None:
        notes = searchable.controls.notes
        self.search(searchable, "act")
        assert notes.dragDropMode() is QListWidget.DragDropMode.NoDragDrop

        self.search(searchable, "")
        assert notes.dragDropMode() is QListWidget.DragDropMode.InternalMove


class TestChangesOutside:
    def test_edited_note_is_reloaded(
        self, two_notes: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        folder.file("Act 1").write_text("One, edited elsewhere", encoding="utf-8")

        qtbot.waitUntil(lambda: shown(two_notes) == ["One, edited elsewhere"])
        assert two_notes.editor.toPlainText() == "One, edited elsewhere"

    def test_shown_note_is_reloaded(
        self, two_notes: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        pick(two_notes.note_panels[0], "Act 2")

        folder.file("Act 2").write_text("Two, edited elsewhere", encoding="utf-8")

        qtbot.waitUntil(lambda: shown(two_notes) == ["Two, edited elsewhere"])

    def test_unsaved_edits_win(
        self,
        two_notes: Notes,
        folder: NotesFolder,
        overlay: Overlay,
        qtbot: QtBot,
    ) -> None:
        type_text(two_notes, "One, edited here")
        folder.write("Act 3", "")  # Something to wait for.

        folder.file("Act 1").write_text("One, edited elsewhere", encoding="utf-8")

        qtbot.waitUntil(lambda: "Act 3" in listed(two_notes))
        assert two_notes.editor.toPlainText() == "One, edited here"
        assert shown(two_notes) == ["One, edited here"]
        overlay.mode = OverlayMode.PASSIVE
        assert folder.read("Act 1") == "One, edited here"

    def test_added_note_is_listed_and_offered(
        self, two_notes: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        folder.write("Bosses", "")

        qtbot.waitUntil(lambda: listed(two_notes) == ["Act 1", "Act 2", "Bosses"])
        assert offered(two_notes.note_panels[0]) == ["Act 1", "Act 2", "Bosses"]

    @pytest.mark.parametrize(
        "change",
        [
            lambda folder: folder.file("Act 2").unlink(),
            lambda folder: folder.file("Act 2").rename(folder.file("Act 2b")),
        ],
        ids=["deleted", "renamed"],
    )
    def test_note_gone_shows_the_first(
        self,
        two_notes: Notes,
        folder: NotesFolder,
        qtbot: QtBot,
        change: Callable[[NotesFolder], object],
    ) -> None:
        choose(two_notes, "Act 2")
        pick(two_notes.note_panels[0], "Act 2")

        change(folder)

        qtbot.waitUntil(lambda: two_notes.editing == "Act 1")
        assert shown(two_notes) == ["One"]

    def test_unreadable_change_keeps_the_note(
        self,
        two_notes: Notes,
        folder: NotesFolder,
        qtbot: QtBot,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def read(self: NotesFolder, title: str) -> str:
            raise PermissionError(13, "Permission denied")

        monkeypatch.setattr(NotesFolder, "read", read)
        folder.write("Bosses", "")

        qtbot.waitUntil(lambda: "Bosses" in listed(two_notes))
        assert two_notes.editor.toPlainText() == "One"
        assert shown(two_notes) == ["One"]


class TestHotkeys:
    @pytest.fixture
    def with_hotkey(
        self, config: ConfigSection[NotesConfig], two_notes: Notes, qtbot: QtBot
    ) -> Notes:
        click(qtbot, two_notes.controls.new_panel)
        config.update(NotesConfig(toggle_hotkey="Ctrl+F5"))
        return two_notes

    def test_toggle_hides_and_shows_all_note_panels(
        self, with_hotkey: Notes, hotkeys: FakeHotkeys, overlay: Overlay
    ) -> None:
        hotkeys.press("Ctrl+F5")
        assert overlay.hidden_panels == {"notes.note-1", "notes.note-2"}

        hotkeys.press("Ctrl+F5")
        assert overlay.hidden_panels == set()

    def test_toggle_hides_all_if_some_show(
        self, with_hotkey: Notes, hotkeys: FakeHotkeys, overlay: Overlay
    ) -> None:
        with_hotkey.note_panels[0].panel.hidden_when_passive = True

        hotkeys.press("Ctrl+F5")

        assert overlay.hidden_panels == {"notes.note-1", "notes.note-2"}

    def test_no_hotkeys_by_default(self, tool: Notes, hotkeys: FakeHotkeys) -> None:
        assert hotkeys.handlers == {}

    def test_changed_hotkey_replaces_the_old_one(
        self,
        config: ConfigSection[NotesConfig],
        with_hotkey: Notes,
        hotkeys: FakeHotkeys,
    ) -> None:
        config.update(NotesConfig(toggle_hotkey="Ctrl+F8"))

        assert set(hotkeys.handlers) == {"Ctrl+F8"}

    def test_cleared_hotkey_is_removed(
        self,
        config: ConfigSection[NotesConfig],
        with_hotkey: Notes,
        hotkeys: FakeHotkeys,
    ) -> None:
        config.update(NotesConfig())

        assert hotkeys.handlers == {}

    def test_unusable_hotkey_is_reported(
        self,
        config: ConfigSection[NotesConfig],
        tool: Notes,
        hotkeys: FakeHotkeys,
    ) -> None:
        config.update(NotesConfig(toggle_hotkey="Ctrl+Shift+Space"))

        assert hotkeys.handlers == {}
        assert tool.controls.hotkey_problems.text() == (
            "Show/hide hotkey: The shortcut 'Ctrl+Shift+Space' is already in use."
        )

    def test_other_option_changes_keep_the_hotkey(
        self,
        config: ConfigSection[NotesConfig],
        with_hotkey: Notes,
        hotkeys: FakeHotkeys,
        tmp_path: Path,
    ) -> None:
        config.update(NotesConfig(toggle_hotkey="Ctrl+F5", notes_folder=tmp_path))

        assert set(hotkeys.handlers) == {"Ctrl+F5"}


def test_panels_have_their_icons(two_notes: Notes, tester: ToolTester[Notes]) -> None:
    icons = [panel.icon for panel in tester.overlay.panels]

    assert len(icons) == 2
    assert all(icon is not None and icon.is_file() for icon in icons)
