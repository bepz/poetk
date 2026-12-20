"""The Campaign Guide tool: follows the route and shows its notes."""

from collections.abc import Callable
from pathlib import Path
from typing import Annotated, override

from pydantic import BaseModel, Field, ValidationError
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from poetk import (
    AreaGenerated,
    GroupedComboBox,
    Hotkey,
    HotkeyError,
    LevelUp,
    Placeholder,
    Tool,
    ZoneList,
    bundled_zones,
    icon_button,
    theme,
)
from poetk_campaign_guide.editor import RouteEditor
from poetk_campaign_guide.panel import (
    PANEL_WIDTH,
    LevelNoteView,
    StepView,
    step_title,
)
from poetk_campaign_guide.progress import (
    Progress,
    active_level_notes,
    advance,
    clamp,
    starts_new_character,
    xp_level_gap,
)
from poetk_campaign_guide.route import LevelNote, Route, load_route

PROGRESS_FILE_NAME = "progress"
"""The name of the state file that keeps the progress."""

NO_ROUTE_MESSAGE = "Choose a route file in the options."


_ICONS = Path(__file__).with_name("icons")

PANEL_ICON = _ICONS / "campaign-guide.svg"
EDITOR_ICON = _ICONS / "route-editor.svg"
"""Shown on the buttons of the minimized panels."""


class CampaignGuideConfig(BaseModel):
    """Options of the Campaign Guide."""

    route_file: Annotated[Path | None, Placeholder("No route")] = Field(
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
    character: Annotated[str | None, Placeholder("Every character")] = Field(
        default=None,
        title="Character",
        description="Only this character's level-ups show level notes. "
        "Leave empty to count every level-up, including party members'.",
    )
    xp_warning: bool = Field(
        default=True,
        title="XP warning",
        description="Warn when the area level is too far from your character's "
        "level for full experience.",
    )
    next_step_hotkey: Hotkey | None = Field(
        default=None,
        title="Next step",
        description="Moves on to the next step, even while you play.",
    )
    previous_step_hotkey: Hotkey | None = Field(
        default=None,
        title="Previous step",
        description="Goes back to the previous step, even while you play.",
    )
    dismiss_hotkey: Hotkey | None = Field(
        default=None,
        title="Dismiss level notes",
        description="Hides the level notes shown, even while you play.",
    )


class StepControls(QWidget):
    """Buttons and a list to move through the route by hand, and to edit it."""

    def __init__(
        self,
        on_step_chosen: Callable[[int], None],
        on_dismiss: Callable[[], None],
        on_start_over: Callable[[], None],
        on_edit: Callable[[], None],
    ) -> None:
        """Create the controls. They call back with the step the user chose."""
        super().__init__()
        self._on_step_chosen = on_step_chosen
        self._step = 0
        self.previous = icon_button(_ICONS / "previous.svg", "Previous step")
        self.next = icon_button(_ICONS / "next.svg", "Next step")
        self.steps = GroupedComboBox()
        self.start_over = icon_button(
            _ICONS / "start-over.svg", "Start over, e.g. with a new character"
        )
        self.edit = icon_button(_ICONS / "edit.svg", "Edit route")
        self.dismiss = QPushButton("Dismiss level notes")

        route_row = QHBoxLayout()
        route_row.addWidget(self.previous)
        route_row.addWidget(self.steps)
        route_row.addWidget(self.next)
        route_row.addWidget(self.start_over)
        route_row.addWidget(self.edit)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(route_row)
        layout.addWidget(self.dismiss)

        self.previous.clicked.connect(lambda: on_step_chosen(self._step - 1))
        self.next.clicked.connect(lambda: on_step_chosen(self._step + 1))
        self.steps.activated.connect(self._choose)
        self.start_over.clicked.connect(on_start_over)
        self.edit.clicked.connect(on_edit)
        self.dismiss.clicked.connect(on_dismiss)

    @override
    def sizeHint(self) -> QSize:
        """``PANEL_WIDTH`` wide, until the user resizes the panel."""
        return QSize(PANEL_WIDTH, super().sizeHint().height())

    def show_route(
        self, route: Route, step: int, zones: ZoneList, has_level_notes: bool
    ) -> None:
        """List the route's steps grouped by section, with ``step`` selected."""
        self._step = step
        steps = route.steps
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
        self.start_over.setEnabled(True)
        self.dismiss.setVisible(has_level_notes)

    def show_no_route(self) -> None:
        """Leave only *Edit route* usable, e.g. to fix an invalid route."""
        self.steps.clear()
        for widget in (self.previous, self.next, self.steps, self.start_over):
            widget.setEnabled(False)
        self.dismiss.setVisible(False)

    def _choose(self, combo_index: int) -> None:
        self._on_step_chosen(self.steps.itemData(combo_index))


def _status_label() -> QLabel:
    """A label that tells the user something, hidden while it has no text."""
    label = QLabel()
    label.setWordWrap(True)
    label.hide()
    return label


def _show_status(label: QLabel, text: str) -> None:
    label.setText(text)
    label.setVisible(bool(text))


class CampaignGuide(Tool[CampaignGuideConfig]):
    """Shows the notes for where the player is on their route."""

    name = "Campaign Guide"
    icon = PANEL_ICON
    config_model = CampaignGuideConfig

    def start(self) -> None:
        """Load the route and progress, and follow the player."""
        self._zones = bundled_zones()
        self._progress_file = self.context.state_file(Progress, PROGRESS_FILE_NAME)
        self._progress = self._progress_file.load()
        self._route: Route | None = None
        self._route_file: Path | None = None
        self._problem = NO_ROUTE_MESSAGE
        self._level_notes: list[LevelNote] = []
        self._area: AreaGenerated | None = None

        panel = self.context.panel
        panel.icon = PANEL_ICON
        self.xp_warning = _status_label()
        theme.style(self.xp_warning, lambda colors: f"color: {colors.error};")
        self.step_view = StepView()
        self.level_view = LevelNoteView()
        self.controls = StepControls(
            self._go_to, self._dismiss_level_notes, self.start_over, self._edit_route
        )
        self.hotkey_status = _status_label()
        theme.style_dim(self.hotkey_status)
        for widget in (
            self.xp_warning,
            self.step_view,
            self.level_view,
            self.controls,
            self.hotkey_status,
        ):
            panel.add_widget(widget)
        panel.set_interactive_only(self.controls)
        self.editor = RouteEditor(self._zones)
        self._editor_panel = self.context.add_panel(
            "editor", "Route editor", on_demand=True
        )
        self._editor_panel.add_widget(self.editor)
        self._editor_panel.close_handler = self._close_editor
        self._editor_panel.icon = EDITOR_ICON

        self._watcher = self.context.add_file_watcher(self._reload)

        self.context.subscribe(AreaGenerated, self._enter_area)
        self.context.subscribe(LevelUp, self._level_up)
        self.context.on_config_changed(self._apply_config)
        self._remove_hotkeys: list[Callable[[], None]] = []
        self._hotkeys: tuple[str | None, ...] | None = None
        self._set_hotkeys(self.context.config)
        self.context.add_action("next_step_hotkey", lambda: self._move(1))
        self.context.add_action("previous_step_hotkey", lambda: self._move(-1))
        self.context.add_action("dismiss_hotkey", self._dismiss_level_notes)
        self._open_route(self.context.config.route_file)

    def start_over(self) -> None:
        """Go back to the route's first step, and forget the character's level.

        Level notes show again, also those the user dismissed.
        """
        self._progress = Progress(route_file=self._progress.route_file)
        self._save()
        self._render()

    def _open_route(self, path: Path | None) -> None:
        self._route_file = path
        self._watcher.paths = [] if path is None else [path]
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

    def _reload(self) -> None:
        self._open_route(self._route_file)

    def _apply_config(self, config: CampaignGuideConfig) -> None:
        self._set_hotkeys(config)
        if config.route_file != self._route_file:
            self._open_route(config.route_file)
        else:
            self._render()

    def _set_hotkeys(self, config: CampaignGuideConfig) -> None:
        hotkeys = (
            config.next_step_hotkey,
            config.previous_step_hotkey,
            config.dismiss_hotkey,
        )
        if hotkeys == self._hotkeys:
            return
        self._hotkeys = hotkeys
        for remove in self._remove_hotkeys:
            remove()
        self._remove_hotkeys.clear()
        problems = []
        for shortcut, action, name in (
            (config.next_step_hotkey, lambda: self._move(1), "Next step"),
            (config.previous_step_hotkey, lambda: self._move(-1), "Previous step"),
            (config.dismiss_hotkey, self._dismiss_level_notes, "Dismiss level notes"),
        ):
            if shortcut is None:
                continue
            try:
                self._remove_hotkeys.append(self.context.add_hotkey(shortcut, action))
            except HotkeyError as error:
                problems.append(f"{name} hotkey: {error}")
        _show_status(self.hotkey_status, "\n".join(problems))

    def _enter_area(self, event: AreaGenerated) -> None:
        previous = None if self._area is None else self._area.area_id
        self._area = event
        if starts_new_character(event.area_id, previous):
            self.start_over()
        if self._route is not None:
            step = advance(self._route, self._progress.step, event.area_id)
            if step != self._progress.step:
                self._go_to(step)
                return
        self._render()

    def _level_up(self, event: LevelUp) -> None:
        character = self.context.config.character
        if character and event.character != character:
            return
        self._progress.level = event.level
        self._save()
        self._render()

    def _move(self, offset: int) -> None:
        if self._route is not None:
            self._go_to(clamp(self._route, self._progress.step + offset))

    def _go_to(self, step: int) -> None:
        self._progress.step = step
        self._save()
        self._render()

    def _dismiss_level_notes(self) -> None:
        if self._level_notes:
            self._progress.dismissed_levels += [
                note.level for note in self._level_notes
            ]
            self._save()
            self._render()

    def _edit_route(self) -> None:
        # Unsaved changes in the editor win over the route that is followed.
        if not self.editor.dirty and self.editor.path != self._route_file:
            if self._route_file is None:
                self.editor.new_route()
            else:
                self.editor.open_route(self._route_file)
        self._editor_panel.open()

    def _close_editor(self) -> None:
        self._editor_panel.close()

    def _save(self) -> None:
        self._progress_file.save(self._progress)

    def _render(self) -> None:
        _show_status(self.xp_warning, self._xp_warning())
        route = self._route
        self.context.panel.title = (
            self.name if route is None else f"{self.name} ({route.name})"
        )
        if route is None:
            self.step_view.show_message(self._problem)
            self._level_notes = []
            self.level_view.show_notes([])
            self.controls.show_no_route()
            return
        if route.steps:
            self.step_view.show_step(
                route,
                self._progress.step,
                self.context.config.upcoming_steps,
                self._zones,
            )
        else:
            self.step_view.show_message(f"{route.name} has no steps yet.")
        self._level_notes = active_level_notes(
            route, self._progress.level, self._progress.dismissed_levels
        )
        self.level_view.show_notes(self._level_notes)
        self.controls.show_route(
            route, self._progress.step, self._zones, bool(self._level_notes)
        )

    def _xp_warning(self) -> str:
        """Tells if the area gives less experience, in campaign zones but towns."""
        area, level = self._area, self._progress.level
        if not self.context.config.xp_warning or area is None or level is None:
            return ""
        zone = self._zones.zone(area.area_id)
        gap = xp_level_gap(level, area.level)
        if zone is None or zone.town or gap is None:
            return ""
        direction = "above" if gap > 0 else "below"
        return f"Area level {area.level}, {abs(gap)} {direction} yours: less XP"


def _first(error: ValidationError) -> str:
    """The first problem of ``error``, with where in the file it is."""
    problem = error.errors()[0]
    location = ".".join(str(part) for part in problem["loc"])
    return f"{location}: {problem['msg']}" if location else problem["msg"]
