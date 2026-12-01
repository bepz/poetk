"""Widgets shared by the companion and the editor's preview."""

from typing import override

from PySide6.QtCore import QSize
from PySide6.QtWidgets import (
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from poetk import MarkdownView, ZoneList
from poetk_campaign_buddy.route import LevelNote, Route, Step

PANEL_WIDTH = 320
"""Notes wrap at this width, so long notes don't stretch the panel. The
widgets grow into a panel the user made wider."""

DIM_STYLE = "color: #a09a8c;"
HEADING_STYLE = "color: #c8aa6e; font-weight: bold;"


def step_title(step: Step, zones: ZoneList) -> str:
    """The step's own title, else its zone's name, else the zone's id."""
    return step.title or zones.name(step.zone) or step.zone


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
        self.breadcrumbs = _label(HEADING_STYLE)
        self.notes = MarkdownView(PANEL_WIDTH)
        self.upcoming = _label(DIM_STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        for part in self._parts():
            layout.addWidget(part)

    @override
    def sizeHint(self) -> QSize:
        """``PANEL_WIDTH`` wide, until the user resizes the panel."""
        return QSize(PANEL_WIDTH, super().sizeHint().height())

    def show_message(self, text: str) -> None:
        """Show only ``text``, e.g. because there is no route."""
        self.breadcrumbs.setText("")
        self.notes.show_text(text)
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
            f"{current.section.name} / {step_title(current.step, zones)}"
        )
        self.notes.show_markdown(current.step.notes)
        self.upcoming.setText(
            "\n".join(f"Then: {step_title(s.step, zones)}" for s in following)
        )
        self._hide_empty()

    def _parts(self) -> tuple[QLabel | MarkdownView, ...]:
        return (self.breadcrumbs, self.notes, self.upcoming)

    def _hide_empty(self) -> None:
        for part in self._parts():
            part.setVisible(bool(part.text()))


class LevelNoteView(QWidget):
    """Shows a level note."""

    def __init__(self) -> None:
        """Create an empty, hidden view."""
        super().__init__()
        self.heading = _label(HEADING_STYLE)
        self.notes = MarkdownView(PANEL_WIDTH)
        # A panel the user made taller gives the room to the step's notes.
        self.notes.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.heading)
        layout.addWidget(self.notes)
        self.setVisible(False)

    @override
    def sizeHint(self) -> QSize:
        """``PANEL_WIDTH`` wide, until the user resizes the panel."""
        return QSize(PANEL_WIDTH, super().sizeHint().height())

    def show_note(self, note: LevelNote | None) -> None:
        """Show ``note``, or hide the view if there is none."""
        if note is not None:
            self.heading.setText(f"Level {note.level}")
            self.notes.show_markdown(note.notes)
        self.setVisible(note is not None)
