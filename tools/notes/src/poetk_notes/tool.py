"""The Notes tool: Markdown notes on the overlay."""

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, Field
from PySide6.QtCore import QFileSystemWatcher, QTimer
from PySide6.QtWidgets import QHBoxLayout, QWidget

from poetk import Hotkey, HotkeyError, OverlayMode, Panel, Placeholder, Tool
from poetk_notes.checklist import toggle_task
from poetk_notes.notes import NotesFolder, TitleError, in_order, matches
from poetk_notes.panel import (
    EDITOR_ICON,
    NOTE_ICON,
    NoteChooser,
    NoteControls,
    NoteEditor,
    NoteView,
)

NOTES_FOLDER_NAME = "notes"
"""Where notes are kept unless the options say otherwise, in the data folder."""

AUTOSAVE_DELAY_MS = 1000
"""Edits are saved this long after the last keystroke."""

NO_NOTES_MESSAGE = "No notes yet. Create one in interactive mode."


class NotesConfig(BaseModel):
    """Options of the Notes tool."""

    notes_folder: Annotated[Path | None, Placeholder(in_data_dir=NOTES_FOLDER_NAME)] = (
        Field(
            default=None,
            title="Notes folder",
            description="Where notes are kept, one Markdown file per note. "
            "Leave empty for the notes folder in poetk's data.",
        )
    )
    toggle_hotkey: Hotkey | None = Field(
        default=None,
        title="Show/hide",
        description="Shows or hides the note panels while you play.",
    )


class ShownNote(BaseModel):
    """A note panel, and the note it shows."""

    key: int = Field(description="Tells the note panels apart, also on restarts.")
    note: str | None = Field(default=None, description="The title of the note.")


class NotesState(BaseModel):
    """What the tool remembers between sessions."""

    editing: str | None = Field(default=None, description="The note in the editor.")
    order: list[str] = Field(
        default_factory=list,
        description="The titles of the notes, in the user's order.",
    )
    panels: list[ShownNote] = Field(
        default_factory=lambda: [ShownNote(key=1)],
        description="The note panels, in the order they were added. "
        "One at first; the user may close all of them.",
    )


class NotePanel:
    """A panel that shows one note. In interactive mode, the user chooses which."""

    def __init__(self, panel: Panel, shown: ShownNote) -> None:
        """Fill ``panel`` to show the note of ``shown``."""
        self.panel = panel
        self.shown = shown
        self.chooser = NoteChooser()
        self.view = NoteView()
        panel.add_widget(self.chooser)
        panel.add_widget(self.view)
        panel.set_interactive_only(self.chooser)
        panel.set_icon(NOTE_ICON)


class Notes(Tool[NotesConfig]):
    """Shows Markdown notes, and lets the user write and manage them."""

    name = "Notes"
    config_model = NotesConfig

    def start(self) -> None:
        """Show the note panels and the editor as they were last time."""
        self._state_file = self.context.state_file(NotesState)
        self._state = self._state_file.load()
        self.folder = NotesFolder(self._notes_path(self.context.config))
        self._saved_markdown = ""

        self.controls = NoteControls()
        self.editor = NoteEditor()
        columns = QWidget()
        layout = QHBoxLayout(columns)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.controls)
        layout.addWidget(self.editor, stretch=1)
        self.editor_panel = self.context.add_panel(
            "editor", f"{self.name} editor", on_demand=True
        )
        self.editor_panel.add_widget(columns)
        self.editor_panel.set_icon(EDITOR_ICON)
        self.editor_panel.open()
        self.note_panels: list[NotePanel] = []

        self._autosave = QTimer()
        self._autosave.setSingleShot(True)
        self._autosave.setInterval(AUTOSAVE_DELAY_MS)
        self._autosave.timeout.connect(self._save_note)

        self._watcher = QFileSystemWatcher()
        self._watcher.fileChanged.connect(self._changed_outside)
        self._watcher.directoryChanged.connect(self._changed_outside)

        controls = self.controls
        controls.notes.currentTextChanged.connect(self._open)
        controls.new.clicked.connect(lambda: self._new())
        controls.rename.clicked.connect(lambda: self._start_renaming())
        controls.title.returnPressed.connect(self._rename)
        controls.confirm_rename.clicked.connect(lambda: self._rename())
        controls.cancel_rename.clicked.connect(lambda: controls.finish_renaming())
        controls.delete.clicked.connect(lambda: self._start_deleting())
        controls.confirm_delete.clicked.connect(lambda: self._delete())
        controls.cancel_delete.clicked.connect(lambda: controls.finish_deleting())
        controls.new_panel.clicked.connect(lambda: self._new_note_panel())
        controls.search.textChanged.connect(lambda: self._list_notes())
        controls.notes.model().rowsMoved.connect(lambda: self._reordered())
        self.editor.textChanged.connect(self._edited)

        self.context.on_config_changed(self._apply_config)
        self._hotkey: str | None = None
        self._remove_hotkey: Callable[[], None] | None = None
        self._set_hotkey(self.context.config)
        self.context.on_mode_changed(self._apply_mode)
        for shown in self._state.panels:
            self._add_note_panel(shown)
        self._edit(self._state.editing)

    def stop(self) -> None:
        """Save unsaved edits, and stop watching the notes folder."""
        self._save_note()
        self._watcher.blockSignals(True)
        self._watcher.deleteLater()

    @property
    def editing(self) -> str | None:
        """The title of the note in the editor, if there is one."""
        return self._state.editing

    def _notes_path(self, config: NotesConfig) -> Path:
        return config.notes_folder or self.context.data_dir / NOTES_FOLDER_NAME

    def _apply_config(self, config: NotesConfig) -> None:
        self._set_hotkey(config)
        path = self._notes_path(config)
        if path != self.folder.path:
            self._save_note()
            self.folder = NotesFolder(path)
            self._edit(None)

    def _set_hotkey(self, config: NotesConfig) -> None:
        if config.toggle_hotkey == self._hotkey:
            return
        self._hotkey = config.toggle_hotkey
        if self._remove_hotkey is not None:
            self._remove_hotkey()
            self._remove_hotkey = None
        problem = ""
        if self._hotkey:
            try:
                self._remove_hotkey = self.context.add_hotkey(
                    self._hotkey, self._toggle_note_panels
                )
            except HotkeyError as error:
                problem = f"Show/hide hotkey: {error}"
        self.controls.show_hotkey_problems(problem)

    def _toggle_note_panels(self) -> None:
        """Hide all note panels in passive mode, or show them if all are hidden."""
        panels = [note_panel.panel for note_panel in self.note_panels]
        hide = any(not panel.hidden_when_passive for panel in panels)
        for panel in panels:
            panel.hidden_when_passive = hide

    def _apply_mode(self, mode: OverlayMode) -> None:
        if mode is OverlayMode.PASSIVE:
            self._save_note()
            self.controls.finish_renaming()
            self.controls.finish_deleting()

    # The note panels.

    def _add_note_panel(self, shown: ShownNote) -> None:
        panel = self.context.add_panel(f"note-{shown.key}", self.name)
        note_panel = NotePanel(panel, shown)
        note_panel.chooser.notes.currentTextChanged.connect(
            lambda title: self._choose(note_panel, title)
        )
        panel.set_close_handler(lambda: self._close_note_panel(note_panel))
        note_panel.view.task_clicked.connect(
            lambda task: self._toggle_task(note_panel, task)
        )
        self.note_panels.append(note_panel)

    def _new_note_panel(self) -> None:
        """Add a note panel that shows the note in the editor."""
        key = max((shown.key for shown in self._state.panels), default=0) + 1
        shown = ShownNote(key=key, note=self.editing)
        self._state.panels.append(shown)
        self._add_note_panel(shown)
        self._refresh()

    def _close_note_panel(self, note_panel: NotePanel) -> None:
        self.note_panels.remove(note_panel)
        self._state.panels.remove(note_panel.shown)
        self.context.remove_panel(note_panel.panel)
        self._refresh()

    def _choose(self, note_panel: NotePanel, title: str) -> None:
        note_panel.shown.note = title
        self._show_note_on(note_panel)
        self._state_file.save(self._state)
        self._watch()

    def _show_note_on(self, note_panel: NotePanel) -> None:
        title = note_panel.shown.note
        note_panel.panel.set_title(
            self.name if title is None else f"{self.name} ({title})"
        )
        if title is None:
            note_panel.view.show_text(NO_NOTES_MESSAGE)
            return
        try:
            note_panel.view.show_note(self._read(title))
        except OSError as error:
            note_panel.view.show_text(f"Can't read {title}: {error.strerror}")

    def _show_everywhere(self, title: str, markdown: str) -> None:
        """Show ``markdown`` on the note panels that show the note ``title``."""
        for note_panel in self.note_panels:
            if note_panel.shown.note == title:
                note_panel.view.show_note(markdown)

    def _toggle_task(self, note_panel: NotePanel, task: int) -> None:
        title = note_panel.shown.note
        assert title is not None  # Without a note, there is no task to click.
        try:
            markdown = toggle_task(self._markdown(title), task)
        except IndexError:  # pragma: no cover - the checklist tests show they agree
            return  # The rendered note and its Markdown disagree: leave both.
        if title == self.editing:
            self.editor.setPlainText(markdown)
            self._save_note()
            return
        try:
            self.folder.write(title, markdown)
        except OSError as error:
            self.controls.show_status(f"Can't save {title}: {error.strerror}")
            return
        self._show_everywhere(title, markdown)

    # The editor.

    def _open(self, title: str) -> None:
        self._save_note()
        self._edit(title)

    def _edit(self, title: str | None) -> None:
        """Edit the note ``title``, or the first note if there is no such note."""
        titles = self._titles()
        if title not in titles:
            title = titles[0] if titles else None
        self._state.editing = title
        self.controls.show_status("")
        markdown = ""
        if title is not None:
            try:
                markdown = self.folder.read(title)
            except OSError as error:
                self.controls.show_status(f"Can't read {title}: {error.strerror}")
        self._saved_markdown = markdown
        self.editor.setPlainText(markdown)
        self.editor.setEnabled(title is not None)
        self._refresh()

    def _edited(self) -> None:
        if self.editing is None:
            return
        markdown = self._editor_text()
        if markdown != self._saved_markdown:
            self._autosave.start()
        self._show_everywhere(self.editing, markdown)

    def _save_note(self) -> None:
        self._autosave.stop()
        markdown = self._editor_text()
        if self.editing is None or markdown == self._saved_markdown:
            return
        try:
            self.folder.write(self.editing, markdown)
        except OSError as error:
            self.controls.show_status(f"Can't save {self.editing}: {error.strerror}")
            return
        self._saved_markdown = markdown
        self.controls.show_status("")

    def _new(self) -> None:
        self._save_note()
        try:
            title = self.folder.create()
        except OSError as error:
            self.controls.show_status(f"Can't create a note: {error.strerror}")
            return
        self._state.order.append(title)
        self._edit(title)
        self.editor.setFocus()

    def _start_renaming(self) -> None:
        assert self.editing is not None  # Rename is disabled without a note.
        self.controls.start_renaming(self.editing)

    def _rename(self) -> None:
        old = self.editing
        assert old is not None  # Rename is disabled without a note.
        self._save_note()
        try:
            title = self.folder.rename(old, self.controls.title.text())
        except TitleError as problem:
            self.controls.show_title_problem(str(problem))
            return
        except OSError as error:
            self.controls.show_title_problem(f"Can't rename: {error.strerror}")
            return
        self.controls.finish_renaming()
        order = self._state.order
        order[order.index(old)] = title
        self._replace_shown(old, title)
        self._edit(title)

    def _start_deleting(self) -> None:
        assert self.editing is not None  # Delete is disabled without a note.
        self.controls.start_deleting(self.editing)

    def _delete(self) -> None:
        self.controls.finish_deleting()
        title = self.editing
        assert title is not None  # Delete is disabled without a note.
        self._autosave.stop()
        titles = self._titles()
        try:
            self.folder.delete(title)
        except OSError as error:
            self.controls.show_status(f"Can't delete {title}: {error.strerror}")
            return
        following = titles[titles.index(title) + 1 :] + titles[: titles.index(title)]
        next_title = following[0] if following else None
        self._replace_shown(title, next_title)
        self._edit(next_title)

    def _replace_shown(self, old: str, new: str | None) -> None:
        """Let the note panels that show the note ``old`` show ``new``."""
        for shown in self._state.panels:
            if shown.note == old:
                shown.note = new

    # Everything together.

    def _refresh(self) -> None:
        """Show the notes as they are now, in the editor's list and the panels."""
        titles = self._titles()
        self._state.order = titles
        for note_panel in self.note_panels:
            shown = note_panel.shown
            if shown.note not in titles:
                shown.note = titles[0] if titles else None
            note_panel.chooser.show_notes(titles, shown.note)
            self._show_note_on(note_panel)
        self._state_file.save(self._state)
        self._list_notes()
        self._watch()

    def _watch(self) -> None:
        """Watch the notes folder, and the files of the notes shown or edited."""
        watched = self._watcher.files() + self._watcher.directories()
        if watched:
            self._watcher.removePaths(watched)
        notes = {self.editing} | {shown.note for shown in self._state.panels}
        paths = [self.folder.path]
        paths += [self.folder.file(title) for title in notes if title is not None]
        existing = [str(path) for path in paths if path.exists()]
        if existing:
            self._watcher.addPaths(existing)

    def _changed_outside(self) -> None:
        """Follow notes added, edited, renamed or deleted outside poetk."""
        if self.editing not in self._titles():
            self._edit(None)
            return
        if self._editor_text() == self._saved_markdown:
            # Unsaved edits win: they overwrite the file on the next save.
            try:
                markdown = self.folder.read(self.editing)
            except OSError:
                markdown = self._saved_markdown
            if markdown != self._saved_markdown:
                self._saved_markdown = markdown
                self.editor.setPlainText(markdown)
        self._refresh()

    def _list_notes(self) -> None:
        """List the notes that match the search, or all of them."""
        titles = self._titles()
        query = self.controls.search.text()
        if query:
            titles = [
                title
                for title in titles
                if matches(query, title, self._markdown(title))
            ]
        self.controls.show_notes(titles, self.editing, filtered=bool(query))

    def _read(self, title: str) -> str:
        """The Markdown of the note ``title``, with the edits not saved yet."""
        if title == self.editing:
            return self._editor_text()
        return self.folder.read(title)

    def _markdown(self, title: str) -> str:
        try:
            return self._read(title)
        except OSError:
            return ""

    def _titles(self) -> list[str]:
        return in_order(self.folder.titles(), self._state.order)

    def _reordered(self) -> None:
        notes = self.controls.notes
        self._state.order = [notes.item(row).text() for row in range(notes.count())]
        self._state_file.save(self._state)
        for note_panel in self.note_panels:
            note_panel.chooser.show_notes(self._state.order, note_panel.shown.note)

    def _editor_text(self) -> str:
        return self.editor.toPlainText()
