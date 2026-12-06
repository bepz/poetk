"""Widgets shared by the companion and the editor's preview."""

from collections.abc import Callable, Sequence
from typing import override

from PySide6.QtCore import QSize
from PySide6.QtGui import QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from poetk import TOWN_ICON, MarkdownView, ZoneList, theme
from poetk_campaign_guide.route import LevelNote, Route, Step

PANEL_WIDTH = 320
"""Notes wrap at this width, so long notes don't stretch the panel. The
widgets grow into a panel the user made wider."""

_TOWN_MARK_SIZE = QSize(14, 14)
_TOWN_MARK_GAP = 4


def step_title(step: Step, zones: ZoneList) -> str:
    """The step's own title, else its zone's name, else the zone's id."""
    return step.title or zones.name(step.zone) or step.zone


def _label(style: Callable[[QLabel], None]) -> QLabel:
    """A wrapping label, styled by ``style``, e.g. `theme.style_dim`."""
    label = QLabel()
    label.setWordWrap(True)
    style(label)
    return label


def is_town(step: Step, zones: ZoneList) -> bool:
    """Whether the step's zone is a town."""
    zone = zones.zone(step.zone)
    return zone is not None and zone.town


class _TownMark(QWidget):
    """The house that marks a town, in the theme's accent like in the editor."""

    def __init__(self) -> None:
        super().__init__()
        self._icon = theme.icon(TOWN_ICON)
        self.setFixedSize(_TOWN_MARK_SIZE)

    @override
    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        self._icon.paint(painter, self.rect())
        painter.end()


class UpcomingSteps(QWidget):
    """The steps that come next, one line each, with a house before towns.

    Like a `QLabel`, `text` is what it shows, here without the houses.
    """

    def __init__(self) -> None:
        """Create an empty list."""
        super().__init__()
        self._rows: list[tuple[QWidget, _TownMark, QLabel]] = []
        self._shown = 0
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

    def show_steps(self, steps: Sequence[tuple[str, bool]]) -> None:
        """Show each step's title and whether it is a town, as ``(title, town)``."""
        while len(self._rows) < len(steps):
            self._add_row()
        for (row, mark, title), (text, town) in zip(self._rows, steps, strict=False):
            title.setText(text)
            mark.setVisible(town)
            row.setVisible(True)
        for row, _mark, _title in self._rows[len(steps) :]:
            row.setVisible(False)
        self._shown = len(steps)

    def text(self) -> str:
        """The lines shown, e.g. ``"Then: Mud Burrow"``."""
        return "\n".join(f"Then: {title.text()}" for _, _, title in self._shown_rows())

    @property
    def towns(self) -> list[bool]:
        """Whether each step shown is marked as a town."""
        return [not mark.isHidden() for _, mark, _ in self._shown_rows()]

    def _shown_rows(self) -> list[tuple[QWidget, _TownMark, QLabel]]:
        return self._rows[: self._shown]

    def _add_row(self) -> None:
        # In the list right away: shown before, a row would be a window of
        # its own, which takes the foreground from the game.
        row = QWidget()
        self._layout.addWidget(row)
        then, title = _label(theme.style_dim), _label(theme.style_dim)
        then.setText("Then:")
        mark = _TownMark()
        line = QHBoxLayout(row)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(_TOWN_MARK_GAP)
        line.addWidget(then)
        line.addWidget(mark)
        line.addWidget(title, stretch=1)
        self._rows.append((row, mark, title))


class StepView(QWidget):
    """Shows a step of the route: where it is, its notes and what follows."""

    def __init__(self) -> None:
        """Create an empty view."""
        super().__init__()
        self.breadcrumbs = _label(theme.style_heading)
        self.notes = MarkdownView(PANEL_WIDTH)
        self.upcoming = UpcomingSteps()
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
        self.upcoming.show_steps([])
        self._hide_empty()

    def show_step(
        self, route: Route, index: int, upcoming_steps: int, zones: ZoneList
    ) -> None:
        """Show the step at ``index`` and the titles of the next ``upcoming_steps``."""
        steps = route.steps
        current = steps[index]
        following = steps[index + 1 : index + 1 + upcoming_steps]
        self.breadcrumbs.setText(
            f"{current.section.name} / {step_title(current.step, zones)}"
        )
        self.notes.show_markdown(current.step.notes)
        self.upcoming.show_steps(
            [(step_title(s.step, zones), is_town(s.step, zones)) for s in following]
        )
        self._hide_empty()

    def _parts(self) -> tuple[QLabel | MarkdownView | UpcomingSteps, ...]:
        return (self.breadcrumbs, self.notes, self.upcoming)

    def _hide_empty(self) -> None:
        for part in self._parts():
            part.setVisible(bool(part.text()))


class LevelNoteView(QWidget):
    """Shows level notes, each under its level."""

    def __init__(self) -> None:
        """Create an empty, hidden view."""
        super().__init__()
        self.notes: list[tuple[QLabel, MarkdownView]] = []
        """The heading and the text of each note shown."""
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self.setVisible(False)

    @override
    def sizeHint(self) -> QSize:
        """``PANEL_WIDTH`` wide, until the user resizes the panel."""
        return QSize(PANEL_WIDTH, super().sizeHint().height())

    def show_notes(self, notes: Sequence[LevelNote]) -> None:
        """Show ``notes`` in their order, or hide the view if there are none."""
        for heading, text in self.notes:
            for widget in (heading, text):
                self._layout.removeWidget(widget)
                widget.deleteLater()
        self.notes = [self._add(note) for note in notes]
        self.setVisible(bool(notes))

    def _add(self, note: LevelNote) -> tuple[QLabel, MarkdownView]:
        heading = _label(theme.style_heading)
        heading.setText(f"Level {note.level}")
        text = MarkdownView(PANEL_WIDTH)
        text.show_markdown(note.notes)
        # A panel the user made taller gives the room to the step's notes.
        text.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._layout.addWidget(heading)
        self._layout.addWidget(text)
        # Only once it's in the view: shown before, it would be a window of
        # its own, which takes the foreground from the game.
        text.setVisible(bool(note.notes))
        return heading, text
