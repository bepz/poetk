"""The Campaign Buddy tool: follows the route and shows its notes."""

from collections.abc import Callable
from pathlib import Path
from typing import override

from pydantic import BaseModel, Field, ValidationError
from PySide6.QtCore import QFileSystemWatcher, QSize
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from poetk import (
    AreaGenerated,
    GroupedComboBox,
    LevelUp,
    OverlayMode,
    Tool,
    ZoneList,
    bundled_zones,
)
from poetk_campaign_buddy.editor import RouteEditor
from poetk_campaign_buddy.panel import (
    PANEL_WIDTH,
    LevelNoteView,
    StepView,
    step_title,
)
from poetk_campaign_buddy.progress import (
    Progress,
    active_level_note,
    advance,
    clamp,
    load_progress,
    save_progress,
)
from poetk_campaign_buddy.route import LevelNote, Route, load_route

PROGRESS_FILE_NAME = "progress.json"
"""Kept in the tool's data folder."""

NO_ROUTE_MESSAGE = "Choose a route file in the options."

ICON_BUTTON_WIDTH = 30
ICON_SIZE = QSize(18, 18)
"""As large as the icons of the overlay's own buttons."""

_ICONS = Path(__file__).with_name("icons")


class CampaignBuddyConfig(BaseModel):
    """Options of the Campaign Buddy."""

    route_file: Path | None = Field(
        default=None,
        title="Route file",
        description="The route to follow, a JSON file written with the editor.",
    )
    upcoming_steps: int = Field(
        default=3,
        ge=0,
        le=10,
        title="Upcoming steps",
        description="How many of the following steps to list.",
    )
    character: str | None = Field(
        default=None,
        title="Character",
        description="Only this character's level-ups show level notes. "
        "Leave empty to count every level-up, including party members'.",
    )


class StepControls(QWidget):
    """Buttons and a list to move through the route by hand, and to edit it."""

    def __init__(
        self,
        on_step_chosen: Callable[[int], None],
        on_dismiss: Callable[[], None],
        on_edit: Callable[[], None],
    ) -> None:
        """Create the controls. They call back with the step the user chose."""
        super().__init__()
        self._on_step_chosen = on_step_chosen
        self._step = 0
        self.previous = _icon_button("previous.svg", "Previous step")
        self.next = _icon_button("next.svg", "Next step")
        self.steps = GroupedComboBox()
        self.edit = _icon_button("edit.svg", "Edit route")
        self.dismiss = QPushButton("Dismiss level note")

        route_row = QHBoxLayout()
        route_row.addWidget(self.previous)
        route_row.addWidget(self.steps)
        route_row.addWidget(self.next)
        route_row.addWidget(self.edit)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(route_row)
        layout.addWidget(self.dismiss)

        self.previous.clicked.connect(lambda: on_step_chosen(self._step - 1))
        self.next.clicked.connect(lambda: on_step_chosen(self._step + 1))
        self.steps.activated.connect(self._choose)
        self.edit.clicked.connect(on_edit)
        self.dismiss.clicked.connect(on_dismiss)

    @override
    def sizeHint(self) -> QSize:
        """``PANEL_WIDTH`` wide, until the user resizes the panel."""
        return QSize(PANEL_WIDTH, super().sizeHint().height())

    def show_route(
        self, route: Route, step: int, zones: ZoneList, has_level_note: bool
    ) -> None:
        """List the route's steps grouped by section, with ``step`` selected."""
        self._step = step
        steps = route.steps()
        self.steps.clear()
        section = None
        for index, route_step in enumerate(steps):
            if route_step.section is not section:
                section = route_step.section
                self.steps.add_header(section.name)
            self.steps.addItem(f"  {step_title(route_step.step, zones)}", index)
        self.steps.setCurrentIndex(self.steps.findData(step))
        self.previous.setEnabled(step > 0)
        self.next.setEnabled(step < len(steps) - 1)
        self.steps.setEnabled(bool(steps))
        self.dismiss.setVisible(has_level_note)

    def show_no_route(self) -> None:
        """Leave only *Edit route* usable, e.g. to fix an invalid route."""
        self.steps.clear()
        for widget in (self.previous, self.next, self.steps):
            widget.setEnabled(False)
        self.dismiss.setVisible(False)

    def _choose(self, combo_index: int) -> None:
        self._on_step_chosen(self.steps.itemData(combo_index))


class CampaignBuddy(Tool[CampaignBuddyConfig]):
    """Shows the notes for where the player is on their route."""

    name = "Campaign Buddy"
    config_model = CampaignBuddyConfig

    def start(self) -> None:
        """Load the route and progress, and follow the player."""
        self._zones = bundled_zones()
        self._progress_file = self.context.data_dir / PROGRESS_FILE_NAME
        self._progress = load_progress(self._progress_file)
        self._route: Route | None = None
        self._route_file: Path | None = None
        self._problem = NO_ROUTE_MESSAGE
        self._level_note: LevelNote | None = None

        panel = self.context.panel
        self.step_view = StepView()
        self.level_view = LevelNoteView()
        self.controls = StepControls(
            self._go_to, self._dismiss_level_note, self._edit_route
        )
        for widget in (self.step_view, self.level_view, self.controls):
            panel.add_widget(widget)
        self.editor = RouteEditor(self._zones, self._close_editor)
        self._editor_panel = self.context.add_panel(
            "editor", "Route editor", on_demand=True
        )
        self._editor_panel.add_widget(self.editor)

        self._watcher = QFileSystemWatcher()
        self._watcher.fileChanged.connect(self._reload)
        self._watcher.directoryChanged.connect(self._reload)

        self.context.subscribe(AreaGenerated, self._enter_area)
        self.context.subscribe(LevelUp, self._level_up)
        self.context.on_config_changed(self._apply_config)
        self.context.on_mode_changed(self._show_controls)
        self._open_route(self.context.config.route_file)
        self._show_controls(self.context.mode)

    def stop(self) -> None:
        """Stop watching the route file."""
        self._watcher.blockSignals(True)
        self._watcher.deleteLater()

    def _open_route(self, path: Path | None) -> None:
        self._route_file = path
        self._watch(path)
        self._route = None
        if path is None:
            self._problem = NO_ROUTE_MESSAGE
        else:
            try:
                self._route = load_route(path)
            except OSError as error:
                self._problem = f"Can't read {path.name}: {error.strerror}"
            except ValidationError as error:
                self._problem = f"{path.name} isn't a valid route: {_first(error)}"
        if self._route is not None:
            self._follow(self._route, path)
        self._render()

    def _follow(self, route: Route, path: Path | None) -> None:
        if self._progress.route_file != path:
            # Another route: its steps and level notes start over, but the
            # character keeps its level.
            self._progress = Progress(route_file=path, level=self._progress.level)
        self._progress.step = clamp(route, self._progress.step)
        self._save()

    def _watch(self, path: Path | None) -> None:
        # Editors often replace a file when saving, which ends watching it,
        # so watch its folder as well and start over on every change.
        watched = self._watcher.files() + self._watcher.directories()
        if watched:
            self._watcher.removePaths(watched)
        if path is not None:
            existing = [str(p) for p in (path, path.parent) if p.exists()]
            if existing:
                self._watcher.addPaths(existing)

    def _reload(self) -> None:
        self._open_route(self._route_file)

    def _apply_config(self, config: CampaignBuddyConfig) -> None:
        if config.route_file != self._route_file:
            self._open_route(config.route_file)
        else:
            self._render()

    def _enter_area(self, event: AreaGenerated) -> None:
        if self._route is None:
            return
        step = advance(self._route, self._progress.step, event.area_id)
        if step != self._progress.step:
            self._go_to(step)

    def _level_up(self, event: LevelUp) -> None:
        character = self.context.config.character
        if character and event.character != character:
            return
        self._progress.level = event.level
        self._save()
        self._render()

    def _go_to(self, step: int) -> None:
        self._progress.step = step
        self._save()
        self._render()

    def _dismiss_level_note(self) -> None:
        if self._level_note is not None:
            self._progress.dismissed_levels.append(self._level_note.level)
            self._save()
            self._render()

    def _edit_route(self) -> None:
        # Unsaved changes in the editor win over the route that is followed.
        if not self.editor.dirty and self.editor.path != self._route_file:
            if self._route_file is None:
                self.editor.new_route()
            else:
                self.editor.open_route(self._route_file)
        self.context.open_panel(self._editor_panel)

    def _close_editor(self) -> None:
        self.context.close_panel(self._editor_panel)

    def _save(self) -> None:
        save_progress(self._progress, self._progress_file)

    def _render(self) -> None:
        route = self._route
        self.context.panel.set_title(
            self.name if route is None else f"{self.name} ({route.name})"
        )
        if route is None:
            self.step_view.show_message(self._problem)
            self._level_note = None
            self.level_view.show_note(None)
            self.controls.show_no_route()
            return
        if route.steps():
            self.step_view.show_step(
                route,
                self._progress.step,
                self.context.config.upcoming_steps,
                self._zones,
            )
        else:
            self.step_view.show_message(f"{route.name} has no steps yet.")
        self._level_note = active_level_note(
            route, self._progress.level, self._progress.dismissed_levels
        )
        self.level_view.show_note(self._level_note)
        self.controls.show_route(
            route, self._progress.step, self._zones, self._level_note is not None
        )

    def _show_controls(self, mode: OverlayMode) -> None:
        self.controls.setVisible(mode is OverlayMode.INTERACTIVE)


def _icon_button(icon_file: str, tooltip: str) -> QPushButton:
    button = QPushButton(QIcon(str(_ICONS / icon_file)), "")
    button.setIconSize(ICON_SIZE)
    button.setToolTip(tooltip)
    button.setFixedWidth(ICON_BUTTON_WIDTH)
    return button


def _first(error: ValidationError) -> str:
    """The first problem of ``error``, with where in the file it is."""
    problem = error.errors()[0]
    location = ".".join(str(part) for part in problem["loc"])
    return f"{location}: {problem['msg']}" if location else problem["msg"]
