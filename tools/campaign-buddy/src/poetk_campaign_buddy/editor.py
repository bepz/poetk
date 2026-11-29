"""The Campaign Buddy Editor tool: writes routes on the overlay."""

from collections import Counter
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel, ValidationError
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from poetk import Tool
from poetk_campaign_buddy.editing import (
    Position,
    add_level_note,
    add_section,
    add_step,
    move,
    remove,
    remove_level_note,
    sort_level_notes,
)
from poetk_campaign_buddy.panel import DIM_STYLE, StepView, add_group_header, step_title
from poetk_campaign_buddy.route import LevelNote, Route, load_route, save_route
from poetk_campaign_buddy.zones import ZoneList, bundled_zones

EDITOR_STATE_FILE_NAME = "editor.json"
"""Kept in the tool's data folder."""

FILE_FILTER = "Routes (*.json)"
PREVIEW_UPCOMING_STEPS = 3
NOTES_HEIGHT = 110


class EditorState(BaseModel):
    """What the editor remembers between sessions."""

    route_file: Path | None = None


def notes_from_text(text: str) -> list[str]:
    """One note per non-empty line of ``text``."""
    return [line.strip() for line in text.splitlines() if line.strip()]


def _notes_edit() -> QPlainTextEdit:
    edit = QPlainTextEdit()
    edit.setPlaceholderText("One note per line")
    edit.setFixedHeight(NOTES_HEIGHT)
    return edit


class ZonePicker(QComboBox):
    """Chooses a zone by name, grouped by act. Typing jumps to a zone."""

    def __init__(self, zones: ZoneList) -> None:
        """List the zones of ``zones``, showing ids for names used twice."""
        super().__init__()
        names = Counter(zone.name for group in zones.groups for zone in group.zones)
        for group in zones.groups:
            add_group_header(self, group.name)
            for zone in group.zones:
                text = (
                    zone.name if names[zone.name] == 1 else f"{zone.name} ({zone.id})"
                )
                self.addItem(f"  {text}", zone.id)

    def zone(self) -> str:
        """The id of the chosen zone."""
        return self.currentData()

    def set_zone(self, zone_id: str) -> None:
        """Choose ``zone_id``, adding it first if the zone list doesn't know it."""
        if self.findData(zone_id) < 0:
            self.insertItem(0, f"{zone_id} (unknown zone)", zone_id)
        self.setCurrentIndex(self.findData(zone_id))


class RouteEditor(QWidget):
    """Edits a route: its name, sections, steps and level notes, with a preview."""

    def __init__(
        self, zones: ZoneList, on_file_changed: Callable[[Path], None]
    ) -> None:
        """Create the editor with a new, empty route.

        Args:
            zones: The zones to choose from and to name steps by.
            on_file_changed: Called with the file the route was opened from
                or saved to.
        """
        super().__init__()
        self._zones = zones
        self._on_file_changed = on_file_changed
        self.route = Route(name="New route")
        self.path: Path | None = None
        self.dirty = False
        self._loading = False

        self.file_label = QLabel()
        self.status = QLabel()
        self.status.setStyleSheet(DIM_STYLE)
        self.status.setWordWrap(True)
        self.name = QLineEdit()
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_steps_page(), "Steps")
        self.tabs.addTab(self._build_levels_page(), "Level notes")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self._build_file_row())
        form = QFormLayout()
        form.addRow("Route name", self.name)
        layout.addLayout(form)
        layout.addWidget(self.tabs)
        layout.addWidget(self.status)

        self.name.textEdited.connect(self._rename_route)
        self._show_route()

    def _build_file_row(self) -> QHBoxLayout:
        self.new_button = QPushButton("New")
        self.open_button = QPushButton("Open…")
        self.save_button = QPushButton("Save")
        self.save_as_button = QPushButton("Save as…")
        self.new_button.clicked.connect(self.new_route)
        self.open_button.clicked.connect(self._ask_open)
        self.save_button.clicked.connect(self.save)
        self.save_as_button.clicked.connect(self.save_as)
        row = QHBoxLayout()
        row.addWidget(self.file_label, stretch=1)
        for button in (
            self.new_button,
            self.open_button,
            self.save_button,
            self.save_as_button,
        ):
            row.addWidget(button)
        return row

    def _build_steps_page(self) -> QWidget:
        self.outline = QListWidget()
        self.outline.setFixedWidth(220)
        self.add_section_button = QPushButton("Add section")
        self.add_step_button = QPushButton("Add step")
        self.remove_button = QPushButton("Remove")
        self.up_button = QPushButton("Up")
        self.down_button = QPushButton("Down")

        self.section_name = QLineEdit()
        section_form = QWidget()
        QFormLayout(section_form).addRow("Section name", self.section_name)

        self.zone = ZonePicker(self._zones)
        self.step_title = QLineEdit()
        self.step_notes = _notes_edit()
        step_form = QWidget()
        form = QFormLayout(step_form)
        form.addRow("Zone", self.zone)
        form.addRow("Title", self.step_title)
        form.addRow("Notes", self.step_notes)

        self.details = QStackedWidget()
        self.details.addWidget(QLabel("Add a section to start."))
        self.details.addWidget(section_form)
        self.details.addWidget(step_form)
        self.preview = StepView()

        buttons = QHBoxLayout()
        for button in (
            self.add_section_button,
            self.add_step_button,
            self.remove_button,
            self.up_button,
            self.down_button,
        ):
            buttons.addWidget(button)
        right = QVBoxLayout()
        right.addWidget(self.details)
        right.addWidget(QLabel("Preview"))
        right.addWidget(self.preview)
        right.addStretch()
        columns = QHBoxLayout()
        columns.addWidget(self.outline)
        columns.addLayout(right)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addLayout(buttons)
        layout.addLayout(columns)

        self.outline.currentRowChanged.connect(lambda row: self._show_selection())
        self.add_section_button.clicked.connect(self._add_section)
        self.add_step_button.clicked.connect(self._add_step)
        self.remove_button.clicked.connect(self._remove)
        self.up_button.clicked.connect(lambda: self._move(-1))
        self.down_button.clicked.connect(lambda: self._move(1))
        self.section_name.textEdited.connect(self._rename_section)
        self.zone.currentIndexChanged.connect(lambda index: self._edit_step())
        self.step_title.textEdited.connect(lambda text: self._edit_step())
        self.step_notes.textChanged.connect(self._edit_step)
        return page

    def _build_levels_page(self) -> QWidget:
        self.level_list = QListWidget()
        self.level_list.setFixedWidth(220)
        self.add_level_button = QPushButton("Add level note")
        self.remove_level_button = QPushButton("Remove")
        self.level = QSpinBox()
        self.level.setRange(1, 100)
        self.level_notes = _notes_edit()
        form_widget = QWidget()
        form = QFormLayout(form_widget)
        form.addRow("Level", self.level)
        form.addRow("Notes", self.level_notes)

        buttons = QHBoxLayout()
        buttons.addWidget(self.add_level_button)
        buttons.addWidget(self.remove_level_button)
        buttons.addStretch()
        right = QVBoxLayout()
        right.addWidget(form_widget)
        right.addStretch()
        columns = QHBoxLayout()
        columns.addWidget(self.level_list)
        columns.addLayout(right)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addLayout(buttons)
        layout.addLayout(columns)

        self.level_list.currentRowChanged.connect(lambda row: self._show_level())
        self.add_level_button.clicked.connect(self._add_level)
        self.remove_level_button.clicked.connect(self._remove_level)
        self.level.valueChanged.connect(self._change_level)
        self.level_notes.textChanged.connect(self._edit_level_notes)
        return page

    def new_route(self) -> None:
        """Start a new, empty route, if the user lets go of unsaved changes."""
        if self._may_discard():
            self._replace(Route(name="New route"), None)

    def open_route(self, path: Path) -> bool:
        """Edit the route at ``path``. Keeps the current route if it can't be read."""
        try:
            route = load_route(path)
        except OSError as error:
            self.status.setText(f"Can't read {path.name}: {error.strerror}")
            return False
        except ValidationError as error:
            self.status.setText(
                f"{path.name} isn't a valid route: {error.errors()[0]['msg']}"
            )
            return False
        self._replace(route, path)
        self._on_file_changed(path)
        return True

    def save(self) -> bool:
        """Save to the route's file, or ask for one if it has none yet."""
        if self.path is None:
            return self.save_as()
        return self._write(self.path)

    def save_as(self) -> bool:
        """Ask for a file and save the route there."""
        path, _ = QFileDialog.getSaveFileName(
            self, "Save route", str(self.path or ""), FILE_FILTER
        )
        return bool(path) and self._write(Path(path))

    def _ask_open(self) -> None:
        if not self._may_discard():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Open route", str(self.path or ""), FILE_FILTER
        )
        if path:
            self.open_route(Path(path))

    def _may_discard(self) -> bool:
        if not self.dirty:
            return True
        answer = QMessageBox.question(
            self, "Unsaved changes", f"Discard the changes to {self.route.name}?"
        )
        return answer == QMessageBox.StandardButton.Yes

    def _write(self, path: Path) -> bool:
        try:
            route = Route.model_validate(self.route.model_dump())
        except ValidationError as error:
            problem = error.errors()[0]
            location = ".".join(str(part) for part in problem["loc"])
            self.status.setText(f"Can't save: {location}: {problem['msg']}")
            return False
        try:
            save_route(route, path)
        except OSError as error:
            self.status.setText(f"Can't save {path.name}: {error.strerror}")
            return False
        self.path = path
        self.dirty = False
        self.status.setText(f"Saved {path.name}.")
        self._show_file()
        self._on_file_changed(path)
        return True

    def _replace(self, route: Route, path: Path | None) -> None:
        self.route = route
        self.path = path
        self.dirty = False
        self.status.setText("")
        self._show_route()

    def _changed(self) -> None:
        self.dirty = True
        self._show_file()

    def _show_route(self) -> None:
        self._show_file()
        self.name.setText(self.route.name)
        self._fill_outline(Position(0) if self.route.sections else None)
        self._fill_levels(0 if self.route.levels else None)

    def _show_file(self) -> None:
        name = self.path.name if self.path else "Unsaved route"
        self.file_label.setText(f"{name} *" if self.dirty else name)

    def _fill_outline(self, select: Position | None) -> None:
        self._loading = True
        self.outline.clear()
        for section_index, section in enumerate(self.route.sections):
            self._add_outline_item(section.name, Position(section_index))
            for step_index, step in enumerate(section.steps):
                self._add_outline_item(
                    f"    {step_title(step, self._zones)}",
                    Position(section_index, step_index),
                )
        self._loading = False
        rows = [self._position(row) for row in range(self.outline.count())]
        self.outline.setCurrentRow(rows.index(select) if select in rows else -1)
        self._show_selection()

    def _add_outline_item(self, text: str, position: Position) -> None:
        item = QListWidgetItem(text)
        item.setData(Qt.ItemDataRole.UserRole, position)
        self.outline.addItem(item)

    def _position(self, row: int) -> Position:
        return self.outline.item(row).data(Qt.ItemDataRole.UserRole)

    def selected(self) -> Position | None:
        """The section or step selected in the outline."""
        row = self.outline.currentRow()
        return self._position(row) if row >= 0 else None

    def _show_selection(self) -> None:
        if self._loading:
            return
        at = self.selected()
        self._loading = True
        if at is None:
            self.details.setCurrentIndex(0)
            self.preview.show_message("")
        elif at.step is None:
            section = self.route.sections[at.section]
            self.details.setCurrentIndex(1)
            self.section_name.setText(section.name)
            self._preview_section(at.section)
        else:
            step = self.route.sections[at.section].steps[at.step]
            self.details.setCurrentIndex(2)
            self.zone.set_zone(step.zone)
            self.step_title.setText(step.title or "")
            self.step_title.setPlaceholderText(self._zones.name(step.zone) or "")
            self.step_notes.setPlainText("\n".join(step.notes))
            self._preview_step(at.section, at.step)
        self._loading = False
        self.add_step_button.setEnabled(at is not None)
        for button in (self.remove_button, self.up_button, self.down_button):
            button.setEnabled(at is not None)

    def _preview_section(self, section: int) -> None:
        if self.route.sections[section].steps:
            self._preview_step(section, 0)
        else:
            self.preview.show_message("This section has no steps yet.")

    def _preview_step(self, section: int, step: int) -> None:
        index = sum(len(s.steps) for s in self.route.sections[:section]) + step
        self.preview.show_step(self.route, index, PREVIEW_UPCOMING_STEPS, self._zones)

    def _rename_route(self, name: str) -> None:
        self.route.name = name
        self._changed()

    def _add_section(self) -> None:
        self._apply(add_section(self.route, self.selected()))

    def _add_step(self) -> None:
        at = self.selected()
        assert at is not None  # The button is disabled without a selection.
        self._apply(add_step(self.route, at, self._first_zone()))

    def _remove(self) -> None:
        at = self.selected()
        assert at is not None  # The button is disabled without a selection.
        self._apply(remove(self.route, at))

    def _move(self, offset: int) -> None:
        at = self.selected()
        assert at is not None  # The button is disabled without a selection.
        self._apply(move(self.route, at, offset))

    def _apply(self, select: Position | None) -> None:
        self._changed()
        self._fill_outline(select)

    def _first_zone(self) -> str:
        return self._zones.groups[0].zones[0].id

    def _rename_section(self, name: str) -> None:
        # Only typing renames, and the field is only shown for a section.
        at = self.selected()
        assert at is not None
        self.route.sections[at.section].name = name
        self.outline.currentItem().setText(name)
        self._changed()

    def _edit_step(self) -> None:
        if self._loading:
            return
        # The step's fields are only shown while a step is selected.
        at = self.selected()
        assert at is not None and at.step is not None
        step = self.route.sections[at.section].steps[at.step]
        step.zone = self.zone.zone()
        step.title = self.step_title.text() or None
        step.notes = notes_from_text(self.step_notes.toPlainText())
        self.step_title.setPlaceholderText(self._zones.name(step.zone) or "")
        self.outline.currentItem().setText(f"    {step_title(step, self._zones)}")
        self._preview_step(at.section, at.step)
        self._changed()

    def _fill_levels(self, select: int | None) -> None:
        self._loading = True
        self.level_list.clear()
        for note in self.route.levels:
            self.level_list.addItem(f"Level {note.level}")
        self._loading = False
        self.level_list.setCurrentRow(-1 if select is None else select)
        self._show_level()

    def selected_level_note(self) -> LevelNote | None:
        """The level note selected in the list."""
        row = self.level_list.currentRow()
        return self.route.levels[row] if row >= 0 else None

    def _show_level(self) -> None:
        if self._loading:
            return
        note = self.selected_level_note()
        self._loading = True
        self.level.setValue(note.level if note else 1)
        self.level_notes.setPlainText("\n".join(note.notes) if note else "")
        self._loading = False
        for widget in (self.level, self.level_notes, self.remove_level_button):
            widget.setEnabled(note is not None)

    def _add_level(self) -> None:
        index = add_level_note(self.route)
        if index is not None:
            self._changed()
            self._fill_levels(index)

    def _remove_level(self) -> None:
        row = self.level_list.currentRow()
        self._changed()
        self._fill_levels(remove_level_note(self.route, row))

    def _change_level(self, level: int) -> None:
        if self._loading:
            return
        # The field is disabled while no level note is selected.
        note = self.selected_level_note()
        assert note is not None
        note.level = level
        self._changed()
        self._fill_levels(sort_level_notes(self.route, note))

    def _edit_level_notes(self) -> None:
        if self._loading:
            return
        # The field is disabled while no level note is selected.
        note = self.selected_level_note()
        assert note is not None
        note.notes = notes_from_text(self.level_notes.toPlainText())
        self._changed()


class CampaignBuddyEditor(Tool):
    """Edits Campaign Buddy routes on an overlay panel."""

    name = "Campaign Buddy Editor"

    def start(self) -> None:
        """Show the editor with the route that was open last time."""
        self._state_file = self.context.data_dir / EDITOR_STATE_FILE_NAME
        self.editor = RouteEditor(bundled_zones(), self._remember)
        self.context.panel.add_widget(self.editor)
        last = self._load_state().route_file
        if last is not None:
            self.editor.open_route(last)

    def _load_state(self) -> EditorState:
        try:
            return EditorState.model_validate_json(
                self._state_file.read_text(encoding="utf-8")
            )
        except OSError, ValidationError:
            return EditorState()

    def _remember(self, path: Path) -> None:
        state = EditorState(route_file=path)
        self._state_file.write_text(
            state.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
