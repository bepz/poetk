"""Widgets shared by the companion and the editor's preview."""

from collections.abc import Sequence

from PySide6.QtGui import QStandardItemModel
from PySide6.QtWidgets import QComboBox, QLabel, QVBoxLayout, QWidget

from poetk_campaign_buddy.route import LevelNote, Route, Step
from poetk_campaign_buddy.zones import ZoneList

PANEL_WIDTH = 320
"""Notes wrap at this width, so long notes don't stretch the panel."""

DIM_STYLE = "color: #a09a8c;"
HEADING_STYLE = "color: #c8aa6e; font-weight: bold;"


def step_title(step: Step, zones: ZoneList) -> str:
    """The step's own title, else its zone's name, else the zone's id."""
    return step.title or zones.name(step.zone) or step.zone


def step_title_with_zone(step: Step, zones: ZoneList) -> str:
    """The step's title followed by its zone, which is left out if it's the title."""
    zone = zones.name(step.zone) or step.zone
    return f"{step.title} ({zone})" if step.title else zone


def bullet_list(notes: Sequence[str]) -> str:
    """``notes`` as one line each, with a bullet."""
    return "\n".join(f"• {note}" for note in notes)


def add_group_header(combo: QComboBox, text: str) -> None:
    """Add ``text`` to ``combo`` as a header that can't be selected."""
    combo.addItem(text)
    model = combo.model()
    assert isinstance(model, QStandardItemModel)  # QComboBox's default model
    model.item(combo.count() - 1).setEnabled(False)


def _label(style: str = "") -> QLabel:
    label = QLabel()
    label.setWordWrap(True)
    label.setStyleSheet(style)
    return label


class StepView(QWidget):
    """Shows a step of the route: where it is, its notes and what follows."""

    def __init__(self) -> None:
        """Create an empty view."""
        super().__init__()
        self.setFixedWidth(PANEL_WIDTH)
        self.breadcrumbs = _label(HEADING_STYLE)
        self.notes = _label()
        self.upcoming = _label(DIM_STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        for label in self._labels():
            layout.addWidget(label)

    def show_message(self, text: str) -> None:
        """Show only ``text``, e.g. because there is no route."""
        self.breadcrumbs.setText("")
        self.notes.setText(text)
        self.upcoming.setText("")
        self._hide_empty()

    def show_step(
        self, route: Route, index: int, upcoming_steps: int, zones: ZoneList
    ) -> None:
        """Show the step at ``index`` and the titles of the next ``upcoming_steps``."""
        steps = route.steps()
        current = steps[index]
        following = steps[index + 1 : index + 1 + upcoming_steps]
        self.breadcrumbs.setText(
            " / ".join(
                (
                    route.name,
                    current.section.name,
                    step_title_with_zone(current.step, zones),
                )
            )
        )
        self.notes.setText(bullet_list(current.step.notes))
        self.upcoming.setText(
            "\n".join(f"Then: {step_title_with_zone(s.step, zones)}" for s in following)
        )
        self._hide_empty()

    def _labels(self) -> tuple[QLabel, ...]:
        return (self.breadcrumbs, self.notes, self.upcoming)

    def _hide_empty(self) -> None:
        for label in self._labels():
            label.setVisible(bool(label.text()))


class LevelNoteView(QWidget):
    """Shows a level note."""

    def __init__(self) -> None:
        """Create an empty, hidden view."""
        super().__init__()
        self.setFixedWidth(PANEL_WIDTH)
        self.heading = _label(HEADING_STYLE)
        self.notes = _label()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.heading)
        layout.addWidget(self.notes)
        self.setVisible(False)

    def show_note(self, note: LevelNote | None) -> None:
        """Show ``note``, or hide the view if there is none."""
        if note is not None:
            self.heading.setText(f"Level {note.level}")
            self.notes.setText(bullet_list(note.notes))
        self.setVisible(note is not None)
