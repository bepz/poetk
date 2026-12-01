"""The Notes tool: Markdown notes on the overlay."""

from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError
from PySide6.QtCore import QFileSystemWatcher, Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QWidget

from poetk import Hotkey, HotkeyError, OverlayMode, Tool
from poetk_notes.checklist import toggle_task
from poetk_notes.notes import NotesFolder, TitleError, in_order, matches
from poetk_notes.panel import NoteControls, NoteView

STATE_FILE_NAME = "state.json"
"""Kept in the tool's data folder."""

NOTES_FOLDER_NAME = "notes"
"""Where notes are kept unless the options say otherwise, in the data folder."""

AUTOSAVE_DELAY_MS = 1000
"""Edits are saved this long after the last keystroke."""

NO_NOTES_MESSAGE = "No notes yet. Create one in interactive mode."


class NotesConfig(BaseModel):
    """Options of the Notes tool."""

    notes_folder: Path | None = Field(
        default=None,
        title="Notes folder",
        description="Where notes are kept, one Markdown file per note. "
        "Leave empty for the notes folder in poetk's data.",
    )
    max_height: int = Field(
        default=400,
        ge=100,
        le=1500,
        title="Max height",
        description="Notes grow up to this height in pixels, then scroll.",
    )
    toggle_hotkey: Hotkey | None = Field(
        default=None,
        title="Show/hide",
        description="Shows or hides the notes while you play.",
    )
    next_hotkey: Hotkey | None = Field(
        default=None,
        title="Next note",
        description="Switches to the next note.",
    )
    previous_hotkey: Hotkey | None = Field(
        default=None,
        title="Previous note",
        description="Switches to the previous note.",
    )


class NotesState(BaseModel):
    """What the tool remembers between sessions."""

    current: str | None = Field(default=None, description="The note shown.")
    order: list[str] = Field(
        default_factory=list,
        description="The titles of the notes, in the user's order.",
    )


class Notes(Tool[NotesConfig]):
    """Shows a Markdown note, and lets the user write and manage notes."""

    name = "Notes"
    config_model = NotesConfig

    def start(self) -> None:
        """Show the note shown last time."""
        self._state_file = self.context.data_dir / STATE_FILE_NAME
        self._state = _load_state(self._state_file)
        self.folder = NotesFolder(self._notes_path(self.context.config))
        self._saved_markdown = ""

        self.controls = NoteControls()
        self.view = NoteView(self.context.config.max_height)
        # In interactive mode, the note list goes left of the note.
        columns = QWidget()
        layout = QHBoxLayout(columns)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.controls, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.view, alignment=Qt.AlignmentFlag.AlignTop)
        self.context.panel.add_widget(columns)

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
        controls.edit.toggled.connect(self._set_editing)
        controls.search.textChanged.connect(lambda: self._list_notes())
        controls.notes.model().rowsMoved.connect(lambda: self._reordered())
        self.view.editor.textChanged.connect(self._edited)
        self.view.task_clicked.connect(self._toggle_task)

        self.context.on_config_changed(self._apply_config)
        self._remove_hotkeys: list[Callable[[], None]] = []
        self._hotkeys: tuple[str | None, ...] | None = None
        self._set_hotkeys(self.context.config)
        self.context.on_mode_changed(self._apply_mode)
        self._show(self._state.current)
        self._apply_mode(self.context.mode)

    def stop(self) -> None:
        """Save unsaved edits, and stop watching the notes folder."""
        self._save_note()
        self._watcher.blockSignals(True)
        self._watcher.deleteLater()

    @property
    def current(self) -> str | None:
        """The title of the note shown, if there is one."""
        return self._state.current

    def _notes_path(self, config: NotesConfig) -> Path:
        return config.notes_folder or self.context.data_dir / NOTES_FOLDER_NAME

    def _apply_config(self, config: NotesConfig) -> None:
        self._set_hotkeys(config)
        self.view.set_max_height(config.max_height)
        path = self._notes_path(config)
        if path != self.folder.path:
            self._save_note()
            self.folder = NotesFolder(path)
            self._show(None)

    def _set_hotkeys(self, config: NotesConfig) -> None:
        hotkeys = (config.toggle_hotkey, config.next_hotkey, config.previous_hotkey)
        if hotkeys == self._hotkeys:
            return
        self._hotkeys = hotkeys
        for remove in self._remove_hotkeys:
            remove()
        self._remove_hotkeys.clear()
        problems = []
        for shortcut, action, name in (
            (config.toggle_hotkey, self._toggle_panel, "Show/hide"),
            (config.next_hotkey, lambda: self._step(1), "Next note"),
            (config.previous_hotkey, lambda: self._step(-1), "Previous note"),
        ):
            if not shortcut:
                continue
            try:
                self._remove_hotkeys.append(self.context.add_hotkey(shortcut, action))
            except HotkeyError as error:
                problems.append(f"{name} hotkey: {error}")
        self.controls.show_hotkey_problems("\n".join(problems))

    def _toggle_panel(self) -> None:
        panel = self.context.panel
        hidden = self.context.is_hidden_when_passive(panel)
        self.context.set_hidden_when_passive(panel, not hidden)

    def _step(self, steps: int) -> None:
        """Show the note ``steps`` after the current one, wrapping around."""
        titles = self._titles()
        if self.current is None:
            return
        self._save_note()
        self._show(titles[(titles.index(self.current) + steps) % len(titles)])

    def _apply_mode(self, mode: OverlayMode) -> None:
        interactive = mode is OverlayMode.INTERACTIVE
        if not interactive:
            self.controls.edit.setChecked(False)
            self.controls.finish_renaming()
            self.controls.finish_deleting()
        self.controls.setVisible(interactive)
        self.view.set_interactive(interactive)

    def _open(self, title: str) -> None:
        self._save_note()
        self._show(title)

    def _show(self, title: str | None) -> None:
        """Show the note ``title``, or the first note if there is no such note."""
        titles = self._titles()
        if title not in titles:
            title = titles[0] if titles else None
        self._state.current = title
        self._state.order = titles
        _save_state(self._state, self._state_file)
        self._saved_markdown = ""
        self.controls.show_status("")
        if title is None:
            self.view.show_message(NO_NOTES_MESSAGE)
        else:
            try:
                self._saved_markdown = self.folder.read(title)
            except OSError as error:
                self.controls.show_status(f"Can't read {title}: {error.strerror}")
            self.view.show_note(self._saved_markdown)
        self._list_notes()
        self._watch()
        self.context.panel.set_title(
            self.name if title is None else f"{self.name} ({title})"
        )
        if title is None:
            self.controls.edit.setChecked(False)

    def _edited(self) -> None:
        if self.current is not None and self._editor_text() != self._saved_markdown:
            self._autosave.start()

    def _save_note(self) -> None:
        self._autosave.stop()
        markdown = self._editor_text()
        if self.current is None or markdown == self._saved_markdown:
            return
        try:
            self.folder.write(self.current, markdown)
        except OSError as error:
            self.controls.show_status(f"Can't save {self.current}: {error.strerror}")
            return
        self._saved_markdown = markdown
        self.controls.show_status("")

    def _set_editing(self, editing: bool) -> None:
        if not editing:
            self._save_note()
            # What's in the editor, also if saving it failed, so it isn't lost.
            self.view.show_note(self._editor_text())
        self.view.set_editing(editing)

    def _toggle_task(self, task: int) -> None:
        try:
            markdown = toggle_task(self._editor_text(), task)
        except IndexError:  # pragma: no cover - the checklist tests show they agree
            return  # The rendered note and its Markdown disagree: leave both.
        self.view.show_note(markdown)
        self._save_note()

    def _new(self) -> None:
        self._save_note()
        try:
            title = self.folder.create()
        except OSError as error:
            self.controls.show_status(f"Can't create a note: {error.strerror}")
            return
        self._state.order.append(title)
        self._show(title)
        self.controls.edit.setChecked(True)

    def _start_renaming(self) -> None:
        assert self.current is not None  # Rename is disabled without a note.
        self.controls.start_renaming(self.current)

    def _rename(self) -> None:
        assert self.current is not None  # Rename is disabled without a note.
        self._save_note()
        try:
            title = self.folder.rename(self.current, self.controls.title.text())
        except TitleError as problem:
            self.controls.show_title_problem(str(problem))
            return
        except OSError as error:
            self.controls.show_title_problem(f"Can't rename: {error.strerror}")
            return
        self.controls.finish_renaming()
        order = self._state.order
        order[order.index(self.current)] = title
        self._show(title)

    def _start_deleting(self) -> None:
        assert self.current is not None  # Delete is disabled without a note.
        self.controls.start_deleting(self.current)

    def _delete(self) -> None:
        self.controls.finish_deleting()
        title = self.current
        assert title is not None  # Delete is disabled without a note.
        self._autosave.stop()
        titles = self._titles()
        try:
            self.folder.delete(title)
        except OSError as error:
            self.controls.show_status(f"Can't delete {title}: {error.strerror}")
            return
        following = titles[titles.index(title) + 1 :] + titles[: titles.index(title)]
        self._show(following[0] if following else None)

    def _watch(self) -> None:
        """Watch the notes folder, and the current note's file for edits."""
        watched = self._watcher.files() + self._watcher.directories()
        if watched:
            self._watcher.removePaths(watched)
        paths = [self.folder.path]
        if self.current is not None:
            paths.append(self.folder.file(self.current))
        existing = [str(path) for path in paths if path.exists()]
        if existing:
            self._watcher.addPaths(existing)

    def _changed_outside(self) -> None:
        """Follow notes added, edited, renamed or deleted outside poetk."""
        if self.current not in self._titles():
            self._show(None)
            return
        if self._editor_text() == self._saved_markdown:
            # Unsaved edits win: they overwrite the file on the next save.
            try:
                markdown = self.folder.read(self.current)
            except OSError:
                markdown = self._saved_markdown
            if markdown != self._saved_markdown:
                self._saved_markdown = markdown
                self.view.show_note(markdown)
        self._list_notes()
        self._watch()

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
        self.controls.show_notes(titles, self.current, filtered=bool(query))

    def _markdown(self, title: str) -> str:
        if title == self.current:
            return self._editor_text()
        try:
            return self.folder.read(title)
        except OSError:
            return ""

    def _titles(self) -> list[str]:
        return in_order(self.folder.titles(), self._state.order)

    def _reordered(self) -> None:
        notes = self.controls.notes
        self._state.order = [notes.item(row).text() for row in range(notes.count())]
        _save_state(self._state, self._state_file)

    def _editor_text(self) -> str:
        return self.view.editor.toPlainText()


def _load_state(path: Path) -> NotesState:
    try:
        return NotesState.model_validate_json(path.read_text(encoding="utf-8"))
    except OSError, ValidationError:
        return NotesState()


def _save_state(state: NotesState, path: Path) -> None:
    path.write_text(state.model_dump_json(indent=2) + "\n", encoding="utf-8")
