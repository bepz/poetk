import time
from collections.abc import Callable, Iterator
from importlib.metadata import entry_points
from pathlib import Path

import pytest
from poetk_notes.notes import NotesFolder
from poetk_notes.panel import LIST_HEIGHT, NOTE_HEIGHT, NOTE_WIDTH
from poetk_notes.tool import (
    NO_NOTES_MESSAGE,
    NOTES_FOLDER_NAME,
    Notes,
    NotesConfig,
)
from PySide6.QtCore import QModelIndex, QPoint, Qt, QUrl
from PySide6.QtWidgets import QListWidget, QPushButton
from pytestqt.qtbot import QtBot

from poetk.client_log import ClientLog
from poetk.config import ConfigSection, ConfigStore
from poetk.overlay import Overlay, OverlayMode
from poetk.tool import HotkeyError, ToolContext

type StartTool = Callable[[], Notes]


class FakeHotkeys:
    """Hotkeys that the test presses. Shortcuts in ``taken`` can't be added."""

    def __init__(self) -> None:
        self.handlers: dict[str, Callable[[], None]] = {}
        self.taken = {"Ctrl+Shift+Space"}

    def add(self, shortcut: str, handler: Callable[[], None]) -> Callable[[], None]:
        if shortcut in self.taken:
            raise HotkeyError(f"The shortcut {shortcut!r} is already in use.")
        self.handlers[shortcut] = handler

        def remove() -> None:
            self.handlers.pop(shortcut, None)

        return remove

    def press(self, shortcut: str) -> None:
        self.handlers[shortcut]()


@pytest.fixture
def hotkeys() -> FakeHotkeys:
    return FakeHotkeys()


@pytest.fixture
def data_dir(tool_data_root: Path) -> Path:
    return tool_data_root / "notes"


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
def config(config_store: ConfigStore) -> ConfigSection[NotesConfig]:
    section = config_store.register("tools.notes", NotesConfig)
    config_store.load()
    return section


@pytest.fixture
def start_tool(
    config: ConfigSection[NotesConfig],
    client_log: ClientLog,
    overlay: Overlay,
    data_dir: Path,
    hotkeys: FakeHotkeys,
) -> Iterator[StartTool]:
    """Start the tool, as poetk does. Can start it again, like a restart."""
    started: list[tuple[Notes, ToolContext[NotesConfig]]] = []

    def stop_all() -> None:
        for tool, context in started:
            tool.stop()
            context.close()
        started.clear()

    def start() -> Notes:
        stop_all()
        context = ToolContext(
            Notes.name,
            config,
            client_log,
            overlay,
            data_dir=data_dir,
            hotkeys=hotkeys,
        )
        tool = Notes(context)
        tool.start()
        started.append((tool, context))
        return tool

    yield start
    stop_all()


@pytest.fixture
def tool(start_tool: StartTool, overlay: Overlay) -> Notes:
    tool = start_tool()
    overlay.set_mode(OverlayMode.INTERACTIVE)
    return tool


def click(qtbot: QtBot, button: QPushButton) -> None:
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)


def listed(tool: Notes) -> list[str]:
    notes = tool.controls.notes
    return [notes.item(row).text() for row in range(notes.count())]


def choose(tool: Notes, title: str) -> None:
    tool.controls.notes.setCurrentRow(listed(tool).index(title))


def type_text(tool: Notes, markdown: str) -> None:
    tool.view.editor.setPlainText(markdown)


def test_is_registered_as_poetk_tool() -> None:
    (entry_point,) = entry_points(group="poetk.tools", name="notes")

    assert entry_point.load() is Notes


class TestShowing:
    def test_without_notes_it_says_how_to_start(self, tool: Notes) -> None:
        assert tool.view.rendered.text() == NO_NOTES_MESSAGE
        assert tool.context.panel.title == "Notes"
        for button in (tool.controls.rename, tool.controls.delete, tool.controls.edit):
            assert not button.isEnabled()

    def test_shows_the_first_note_on_start(
        self, add_notes: Callable[..., None], start_tool: StartTool
    ) -> None:
        add_notes(Act_1="- Kill the **Devourer**", Act_2="")

        tool = start_tool()

        assert tool.view.rendered.text() == "Kill the Devourer"
        assert tool.context.panel.title == "Notes (Act 1)"
        assert listed(tool) == ["Act 1", "Act 2"]

    def test_choosing_a_note_shows_it(
        self, add_notes: Callable[..., None], start_tool: StartTool
    ) -> None:
        add_notes(Act_1="One", Act_2="Two")
        tool = start_tool()

        choose(tool, "Act 2")

        assert tool.current == "Act 2"
        assert tool.view.rendered.text() == "Two"

    def test_current_note_is_remembered(
        self, add_notes: Callable[..., None], start_tool: StartTool
    ) -> None:
        add_notes(Act_1="One", Act_2="Two")
        choose(start_tool(), "Act 2")

        assert start_tool().current == "Act 2"

    def test_controls_only_show_in_interactive_mode(
        self, start_tool: StartTool, overlay: Overlay
    ) -> None:
        tool = start_tool()
        assert tool.controls.isHidden()

        overlay.set_mode(OverlayMode.INTERACTIVE)

        assert not tool.controls.isHidden()

    def test_note_list_is_left_of_the_note(
        self,
        add_notes: Callable[..., None],
        start_tool: StartTool,
        overlay: Overlay,
        qtbot: QtBot,
    ) -> None:
        add_notes(Act_1="One")
        tool = start_tool()
        overlay.show()
        overlay.set_mode(OverlayMode.INTERACTIVE)
        qtbot.waitExposed(overlay.window)

        controls, view = tool.controls.geometry(), tool.view.geometry()

        assert controls.right() < view.left()
        assert controls.top() == view.top()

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
        overlay.set_mode(mode)
        qtbot.waitExposed(overlay.window)

        qtbot.waitUntil(lambda: tool.view.rendered.height() == NOTE_HEIGHT)

    def test_note_fills_a_resized_panel(
        self,
        add_notes: Callable[..., None],
        start_tool: StartTool,
        overlay: Overlay,
        qtbot: QtBot,
    ) -> None:
        add_notes(Long="\n".join(f"- Line {n}" for n in range(40)))
        tool = start_tool()
        overlay.show()
        overlay.set_mode(OverlayMode.INTERACTIVE)
        qtbot.waitExposed(overlay.window)

        overlay.restore_panel_sizes({"Notes": (900, 700)})

        view = tool.view
        qtbot.waitUntil(lambda: view.height() > NOTE_HEIGHT)
        assert view.width() > NOTE_WIDTH
        assert tool.controls.notes.height() > LIST_HEIGHT
        tool.controls.edit.setChecked(True)
        qtbot.waitUntil(lambda: view.editor.height() > NOTE_HEIGHT)

    def test_notes_folder_option_chooses_the_folder(
        self,
        config: ConfigSection[NotesConfig],
        tool: Notes,
        tmp_path: Path,
    ) -> None:
        NotesFolder(tmp_path / "mine").write("Mine", "Hello")

        config.update(NotesConfig(notes_folder=tmp_path / "mine"))

        assert listed(tool) == ["Mine"]
        assert tool.view.rendered.text() == "Hello"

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

        overlay.set_mode(mode)

        frame = overlay.panels[0].frame
        qtbot.waitUntil(lambda: frame.size() == frame.sizeHint())


class TestEditing:
    @pytest.fixture
    def editing(
        self, add_notes: Callable[..., None], start_tool: StartTool, overlay: Overlay
    ) -> Notes:
        add_notes(Act_1="One", Act_2="Two")
        tool = start_tool()
        overlay.set_mode(OverlayMode.INTERACTIVE)
        tool.controls.edit.setChecked(True)
        return tool

    def test_edit_keeps_the_size_of_the_panel(
        self, editing: Notes, overlay: Overlay, qtbot: QtBot
    ) -> None:
        overlay.show()
        qtbot.waitExposed(overlay.window)
        frame = overlay.panels[0].frame
        qtbot.waitUntil(lambda: frame.size() == frame.sizeHint())
        editing_size = frame.size()

        editing.controls.edit.setChecked(False)

        qtbot.waitUntil(lambda: frame.size() == frame.sizeHint())
        assert frame.size() == editing_size

    def test_passive_note_is_as_tall_as_its_text(
        self, editing: Notes, overlay: Overlay
    ) -> None:
        overlay.set_mode(OverlayMode.PASSIVE)

        assert editing.view.sizeHint().height() < editing.view.editor.height()

    def test_edit_shows_the_markdown(self, editing: Notes) -> None:
        assert editing.view.editing
        assert editing.view.editor.toPlainText() == "One"

    def test_edits_are_saved_after_a_pause(
        self, editing: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        type_text(editing, "One, edited")

        assert folder.read("Act 1") == "One"
        qtbot.waitUntil(lambda: folder.read("Act 1") == "One, edited", timeout=3000)

    @pytest.mark.parametrize(
        "leave",
        [
            lambda tool, overlay: tool.controls.edit.setChecked(False),
            lambda tool, overlay: choose(tool, "Act 2"),
            lambda tool, overlay: overlay.set_mode(OverlayMode.PASSIVE),
            lambda tool, overlay: tool.stop(),
        ],
        ids=["edit off", "other note", "passive mode", "stop"],
    )
    def test_edits_are_saved_right_away_when_leaving(
        self,
        editing: Notes,
        folder: NotesFolder,
        overlay: Overlay,
        leave: Callable[[Notes, Overlay], None],
    ) -> None:
        type_text(editing, "- One, *edited*")

        leave(editing, overlay)

        assert folder.read("Act 1") == "- One, *edited*"

    def test_edit_off_shows_the_rendered_note(self, editing: Notes) -> None:
        type_text(editing, "- One, *edited*")

        editing.controls.edit.setChecked(False)

        assert not editing.view.editing
        assert editing.view.rendered.text() == "One, edited"

    def test_passive_mode_ends_editing(self, editing: Notes, overlay: Overlay) -> None:
        overlay.set_mode(OverlayMode.PASSIVE)

        assert not editing.view.editing
        assert not editing.controls.edit.isChecked()

    def test_failed_save_keeps_the_edits(
        self, editing: Notes, folder: NotesFolder
    ) -> None:
        folder.delete("Act 1")
        (folder.path / "Act 1.md").mkdir()
        type_text(editing, "One, edited")

        editing.controls.edit.setChecked(False)

        assert editing.controls.status.text().startswith("Can't save Act 1:")
        assert editing.view.editor.toPlainText() == "One, edited"


class TestManaging:
    def test_new_note_opens_in_the_editor(
        self, tool: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        click(qtbot, tool.controls.new)
        click(qtbot, tool.controls.new)

        assert folder.titles() == ["Untitled", "Untitled 2"]
        assert tool.current == "Untitled 2"
        assert tool.view.editing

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

    def test_rename_renames_the_current_note(
        self, add_notes: Callable[..., None], start_tool: StartTool, qtbot: QtBot
    ) -> None:
        add_notes(Untitled="One")
        tool = start_tool()

        click(qtbot, tool.controls.rename)
        assert tool.controls.renaming
        assert tool.controls.title.text() == "Untitled"
        tool.controls.title.setText("Act 1")
        click(qtbot, tool.controls.confirm_rename)

        assert not tool.controls.renaming
        assert listed(tool) == ["Act 1"]
        assert tool.context.panel.title == "Notes (Act 1)"

    def test_enter_renames_too(
        self, add_notes: Callable[..., None], start_tool: StartTool, qtbot: QtBot
    ) -> None:
        add_notes(Untitled="One")
        tool = start_tool()
        click(qtbot, tool.controls.rename)
        tool.controls.title.setText("Act 1")

        qtbot.keyClick(tool.controls.title, Qt.Key.Key_Return)

        assert tool.current == "Act 1"

    def test_rename_saves_edits_first(
        self,
        add_notes: Callable[..., None],
        start_tool: StartTool,
        folder: NotesFolder,
        qtbot: QtBot,
    ) -> None:
        add_notes(Untitled="One")
        tool = start_tool()
        type_text(tool, "One, edited")
        click(qtbot, tool.controls.rename)
        tool.controls.title.setText("Act 1")

        click(qtbot, tool.controls.confirm_rename)

        assert folder.read("Act 1") == "One, edited"

    def test_unusable_title_says_why(
        self, add_notes: Callable[..., None], start_tool: StartTool, qtbot: QtBot
    ) -> None:
        add_notes(Act_1="One", Act_2="Two")
        tool = start_tool()
        click(qtbot, tool.controls.rename)
        tool.controls.title.setText("act 2")

        click(qtbot, tool.controls.confirm_rename)

        assert tool.controls.renaming
        assert tool.controls.title_problem.text() == (
            "There is a note called act 2 already."
        )

    def test_failed_rename_says_why(
        self,
        add_notes: Callable[..., None],
        start_tool: StartTool,
        folder: NotesFolder,
        qtbot: QtBot,
    ) -> None:
        add_notes(Act_1="One")
        (folder.path / "Taken.md").mkdir()
        tool = start_tool()
        click(qtbot, tool.controls.rename)
        tool.controls.title.setText("Taken")

        click(qtbot, tool.controls.confirm_rename)

        assert tool.controls.title_problem.text().startswith("Can't rename:")

    def test_rename_can_be_cancelled(
        self, add_notes: Callable[..., None], start_tool: StartTool, qtbot: QtBot
    ) -> None:
        add_notes(Act_1="One")
        tool = start_tool()
        click(qtbot, tool.controls.rename)

        click(qtbot, tool.controls.cancel_rename)

        assert not tool.controls.renaming
        assert tool.current == "Act 1"

    def test_delete_asks_then_shows_the_next_note(
        self,
        add_notes: Callable[..., None],
        start_tool: StartTool,
        folder: NotesFolder,
        qtbot: QtBot,
    ) -> None:
        add_notes(Act_1="One", Act_2="Two", Act_3="Three")
        tool = start_tool()
        choose(tool, "Act 2")

        click(qtbot, tool.controls.delete)
        assert tool.controls.deleting
        assert tool.controls.delete_question.text() == "Delete Act 2?"
        click(qtbot, tool.controls.confirm_delete)

        assert folder.titles() == ["Act 1", "Act 3"]
        assert tool.current == "Act 3"

    def test_deleting_the_last_note_shows_the_first(
        self, add_notes: Callable[..., None], start_tool: StartTool, qtbot: QtBot
    ) -> None:
        add_notes(Act_1="One", Act_2="Two")
        tool = start_tool()
        choose(tool, "Act 2")

        click(qtbot, tool.controls.delete)
        click(qtbot, tool.controls.confirm_delete)

        assert tool.current == "Act 1"

    def test_deleting_the_only_note_leaves_none(
        self, add_notes: Callable[..., None], start_tool: StartTool, qtbot: QtBot
    ) -> None:
        add_notes(Act_1="One")
        tool = start_tool()

        click(qtbot, tool.controls.delete)
        click(qtbot, tool.controls.confirm_delete)

        assert tool.current is None
        assert tool.view.rendered.text() == NO_NOTES_MESSAGE

    def test_delete_can_be_cancelled(
        self,
        add_notes: Callable[..., None],
        start_tool: StartTool,
        folder: NotesFolder,
        qtbot: QtBot,
    ) -> None:
        add_notes(Act_1="One")
        tool = start_tool()
        click(qtbot, tool.controls.delete)

        click(qtbot, tool.controls.cancel_delete)

        assert not tool.controls.deleting
        assert folder.titles() == ["Act 1"]

    def test_failed_delete_says_why(
        self,
        add_notes: Callable[..., None],
        start_tool: StartTool,
        monkeypatch: pytest.MonkeyPatch,
        qtbot: QtBot,
    ) -> None:
        add_notes(Act_1="One")
        tool = start_tool()

        def delete(self: NotesFolder, title: str) -> None:
            raise PermissionError(13, "Permission denied")

        monkeypatch.setattr(NotesFolder, "delete", delete)
        click(qtbot, tool.controls.delete)
        click(qtbot, tool.controls.confirm_delete)

        assert tool.controls.status.text() == "Can't delete Act 1: Permission denied"
        assert tool.current == "Act 1"

    def test_passive_mode_cancels_renaming_and_deleting(
        self,
        add_notes: Callable[..., None],
        start_tool: StartTool,
        overlay: Overlay,
        qtbot: QtBot,
    ) -> None:
        add_notes(Act_1="One")
        tool = start_tool()
        overlay.set_mode(OverlayMode.INTERACTIVE)
        click(qtbot, tool.controls.rename)
        click(qtbot, tool.controls.delete)

        overlay.set_mode(OverlayMode.PASSIVE)

        assert not tool.controls.renaming
        assert not tool.controls.deleting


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

        assert listed(start_tool()) == ["Act 3", "Act 1", "Act 2"]

    def test_new_notes_go_to_the_end(self, ordered: Notes, qtbot: QtBot) -> None:
        self.move(ordered, 2, 0)

        click(qtbot, ordered.controls.new)

        assert listed(ordered) == ["Act 3", "Act 1", "Act 2", "Untitled"]

    def test_renamed_note_keeps_its_place(self, ordered: Notes, qtbot: QtBot) -> None:
        self.move(ordered, 0, 3)
        click(qtbot, ordered.controls.rename)
        ordered.controls.title.setText("Clearfell")

        click(qtbot, ordered.controls.confirm_rename)

        assert listed(ordered) == ["Act 2", "Act 3", "Clearfell"]

    def test_deleting_shows_the_next_note_in_order(
        self, ordered: Notes, qtbot: QtBot
    ) -> None:
        self.move(ordered, 2, 0)
        choose(ordered, "Act 3")

        click(qtbot, ordered.controls.delete)
        click(qtbot, ordered.controls.confirm_delete)

        assert ordered.current == "Act 1"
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
        add_notes(Act_1=self.NOTE)
        tool = start_tool()
        overlay.show()
        overlay.set_mode(OverlayMode.INTERACTIVE)
        qtbot.waitExposed(overlay.window)
        return tool

    def click_line(self, tool: Notes, qtbot: QtBot, text: str) -> None:
        """Click the rendered line that starts with ``text``."""
        rendered = tool.view.rendered
        block = rendered.document().begin()
        while not block.text().startswith(text):
            block = block.next()
        line = rendered.document().documentLayout().blockBoundingRect(block)
        position = QPoint(int(line.left()) + 30, int(line.center().y()))
        qtbot.mouseClick(rendered.viewport(), Qt.MouseButton.LeftButton, pos=position)

    @pytest.mark.parametrize(
        ("line", "saved"),
        [
            ("Get the gem", "- [x] Get the gem\n- [x] Talk to Renly"),
            ("Talk to Renly", "- [ ] Get the gem\n- [ ] Talk to Renly"),
        ],
    )
    def test_clicking_a_task_toggles_and_saves_it(
        self,
        checklist: Notes,
        folder: NotesFolder,
        qtbot: QtBot,
        line: str,
        saved: str,
    ) -> None:
        self.click_line(checklist, qtbot, line)

        assert saved in folder.read("Act 1")
        assert saved in checklist.view.editor.toPlainText()

    def test_clicking_other_text_changes_nothing(
        self, checklist: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        self.click_line(checklist, qtbot, "Act 1")

        assert folder.read("Act 1") == self.NOTE

    def test_clicking_a_link_follows_it(
        self, checklist: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        rendered = checklist.view.rendered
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
        overlay.set_mode(OverlayMode.INTERACTIVE)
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

    def test_current_note_stays_while_filtered_out(self, searchable: Notes) -> None:
        self.search(searchable, "caravan")

        assert searchable.current == "Act 1"
        assert searchable.controls.notes.currentItem() is None
        assert searchable.controls.edit.isEnabled()

    def test_choosing_a_result_shows_it(self, searchable: Notes) -> None:
        self.search(searchable, "caravan")

        choose(searchable, "Act 2")

        assert searchable.current == "Act 2"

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
    @pytest.fixture
    def watching(
        self, add_notes: Callable[..., None], start_tool: StartTool, overlay: Overlay
    ) -> Notes:
        add_notes(Act_1="One", Act_2="Two")
        tool = start_tool()
        overlay.set_mode(OverlayMode.INTERACTIVE)
        return tool

    def test_edited_note_is_reloaded(
        self, watching: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        folder.file("Act 1").write_text("One, edited elsewhere", encoding="utf-8")

        qtbot.waitUntil(
            lambda: watching.view.rendered.text() == "One, edited elsewhere"
        )
        assert watching.view.editor.toPlainText() == "One, edited elsewhere"

    def test_unsaved_edits_win(
        self, watching: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        type_text(watching, "One, edited here")
        folder.write("Act 3", "")  # Something to wait for.

        folder.file("Act 1").write_text("One, edited elsewhere", encoding="utf-8")

        qtbot.waitUntil(lambda: "Act 3" in listed(watching))
        assert watching.view.editor.toPlainText() == "One, edited here"
        watching.controls.edit.setChecked(True)
        watching.controls.edit.setChecked(False)
        assert folder.read("Act 1") == "One, edited here"

    def test_added_note_is_listed(
        self, watching: Notes, folder: NotesFolder, qtbot: QtBot
    ) -> None:
        folder.write("Bosses", "")

        qtbot.waitUntil(lambda: listed(watching) == ["Act 1", "Act 2", "Bosses"])

    @pytest.mark.parametrize(
        "change",
        [
            lambda folder: folder.file("Act 2").unlink(),
            lambda folder: folder.file("Act 2").rename(folder.file("Act 2b")),
        ],
        ids=["deleted", "renamed"],
    )
    def test_current_note_gone_shows_the_first(
        self,
        watching: Notes,
        folder: NotesFolder,
        qtbot: QtBot,
        change: Callable[[NotesFolder], object],
    ) -> None:
        choose(watching, "Act 2")

        change(folder)

        qtbot.waitUntil(lambda: watching.current == "Act 1")

    def test_unreadable_change_keeps_the_note(
        self,
        watching: Notes,
        folder: NotesFolder,
        qtbot: QtBot,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def read(self: NotesFolder, title: str) -> str:
            raise PermissionError(13, "Permission denied")

        monkeypatch.setattr(NotesFolder, "read", read)
        folder.write("Bosses", "")

        qtbot.waitUntil(lambda: "Bosses" in listed(watching))
        assert watching.view.rendered.text() == "One"


class TestHotkeys:
    @pytest.fixture
    def with_hotkeys(
        self,
        config: ConfigSection[NotesConfig],
        add_notes: Callable[..., None],
        start_tool: StartTool,
    ) -> Notes:
        add_notes(Act_1="One", Act_2="Two", Act_3="Three")
        tool = start_tool()
        config.update(
            NotesConfig(
                toggle_hotkey="Ctrl+F5",
                next_hotkey="Ctrl+F6",
                previous_hotkey="Ctrl+F7",
            )
        )
        return tool

    def test_toggle_hides_and_shows_the_panel(
        self, with_hotkeys: Notes, hotkeys: FakeHotkeys, overlay: Overlay
    ) -> None:
        panel = with_hotkeys.context.panel

        hotkeys.press("Ctrl+F5")
        assert panel.hidden_when_passive
        assert overlay.hidden_panels == {"Notes"}

        hotkeys.press("Ctrl+F5")
        assert not panel.hidden_when_passive

    def test_next_and_previous_wrap_around(
        self, with_hotkeys: Notes, hotkeys: FakeHotkeys
    ) -> None:
        hotkeys.press("Ctrl+F7")
        assert with_hotkeys.current == "Act 3"

        hotkeys.press("Ctrl+F6")
        hotkeys.press("Ctrl+F6")
        assert with_hotkeys.current == "Act 2"

    def test_next_ignores_the_search(
        self, with_hotkeys: Notes, hotkeys: FakeHotkeys
    ) -> None:
        with_hotkeys.controls.search.setText("three")

        hotkeys.press("Ctrl+F6")

        assert with_hotkeys.current == "Act 2"

    def test_next_saves_edits_first(
        self, with_hotkeys: Notes, hotkeys: FakeHotkeys, folder: NotesFolder
    ) -> None:
        type_text(with_hotkeys, "One, edited")

        hotkeys.press("Ctrl+F6")

        assert folder.read("Act 1") == "One, edited"

    def test_next_without_notes_does_nothing(
        self, config: ConfigSection[NotesConfig], tool: Notes, hotkeys: FakeHotkeys
    ) -> None:
        config.update(NotesConfig(next_hotkey="Ctrl+F6"))

        hotkeys.press("Ctrl+F6")

        assert tool.current is None

    def test_no_hotkeys_by_default(self, tool: Notes, hotkeys: FakeHotkeys) -> None:
        assert hotkeys.handlers == {}

    def test_changed_hotkey_replaces_the_old_one(
        self,
        config: ConfigSection[NotesConfig],
        with_hotkeys: Notes,
        hotkeys: FakeHotkeys,
    ) -> None:
        config.update(NotesConfig(next_hotkey="Ctrl+F8"))

        assert set(hotkeys.handlers) == {"Ctrl+F8"}

    def test_unusable_hotkey_is_reported(
        self,
        config: ConfigSection[NotesConfig],
        tool: Notes,
        hotkeys: FakeHotkeys,
    ) -> None:
        config.update(
            NotesConfig(toggle_hotkey="Ctrl+Shift+Space", next_hotkey="Ctrl+F6")
        )

        assert set(hotkeys.handlers) == {"Ctrl+F6"}
        assert tool.controls.hotkey_problems.text() == (
            "Show/hide hotkey: The shortcut 'Ctrl+Shift+Space' is already in use."
        )

    def test_other_option_changes_keep_the_hotkeys(
        self,
        config: ConfigSection[NotesConfig],
        with_hotkeys: Notes,
        hotkeys: FakeHotkeys,
        tmp_path: Path,
    ) -> None:
        config.update(
            NotesConfig(
                toggle_hotkey="Ctrl+F5",
                next_hotkey="Ctrl+F6",
                previous_hotkey="Ctrl+F7",
                notes_folder=tmp_path,
            )
        )

        assert set(hotkeys.handlers) == {"Ctrl+F5", "Ctrl+F6", "Ctrl+F7"}
