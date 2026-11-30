"""Widgets shared by the companion and the editor's preview."""

import math

from PySide6.QtCore import Qt
from PySide6.QtGui import QStandardItemModel
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QLabel,
    QSizePolicy,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from poetk_campaign_buddy.route import LevelNote, Route, Step
from poetk_campaign_buddy.zones import ZoneList

PANEL_WIDTH = 320
"""Notes wrap at this width, so long notes don't stretch the panel."""

DIM_STYLE = "color: #a09a8c;"
HEADING_STYLE = "color: #c8aa6e; font-weight: bold;"
TEXT_COLOR = "#e6e1d6"
"""The color of text on the overlay's panels."""

LIST_INDENT = 14
"""Qt indents lists by 40 pixels, too much for a narrow panel."""


def step_title(step: Step, zones: ZoneList) -> str:
    """The step's own title, else its zone's name, else the zone's id."""
    return step.title or zones.name(step.zone) or step.zone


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


class MarkdownView(QTextBrowser):
    """Shows Markdown like a label: no frame or scrolling, as tall as its text."""

    def __init__(self) -> None:
        """Create an empty view."""
        super().__init__()
        self.setFixedWidth(PANEL_WIDTH)
        # Text views like to grow, which would stretch the panel to the screen.
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse)
        self.setOpenExternalLinks(True)
        self.setStyleSheet(f"background: transparent; color: {TEXT_COLOR};")
        self.document().setDocumentMargin(0)

    def show_markdown(self, markdown: str) -> None:
        """Show ``markdown`` rendered."""
        self.document().setIndentWidth(LIST_INDENT)
        self.setMarkdown(markdown)
        self._fit_height()

    def show_text(self, text: str) -> None:
        """Show ``text`` as it is, e.g. a message that names a file."""
        self.setPlainText(text)
        self._fit_height()

    def text(self) -> str:
        """The text shown, without Markdown syntax."""
        return self.toPlainText()

    def _fit_height(self) -> None:
        self.document().setTextWidth(PANEL_WIDTH)
        self.setFixedHeight(math.ceil(self.document().size().height()))


class StepView(QWidget):
    """Shows a step of the route: where it is, its notes and what follows."""

    def __init__(self) -> None:
        """Create an empty view."""
        super().__init__()
        self.setFixedWidth(PANEL_WIDTH)
        self.breadcrumbs = _label(HEADING_STYLE)
        self.notes = MarkdownView()
        self.upcoming = _label(DIM_STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        for part in self._parts():
            layout.addWidget(part)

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
        self.setFixedWidth(PANEL_WIDTH)
        self.heading = _label(HEADING_STYLE)
        self.notes = MarkdownView()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.heading)
        layout.addWidget(self.notes)
        self.setVisible(False)

    def show_note(self, note: LevelNote | None) -> None:
        """Show ``note``, or hide the view if there is none."""
        if note is not None:
            self.heading.setText(f"Level {note.level}")
            self.notes.show_markdown(note.notes)
        self.setVisible(note is not None)
