"""The widgets of the Notes panels: the editor, and the notes it shows."""

from collections.abc import Sequence
from pathlib import Path
from typing import override

from PySide6.QtCore import QEvent, QObject, QPoint, QSize, Qt, Signal
from PySide6.QtGui import QMouseEvent, QTextBlock, QTextBlockFormat
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from poetk import MarkdownView, icon_button, theme

NOTE_WIDTH = 320
NOTE_HEIGHT = 400
"""How large a note is until the user resizes its panel. Longer notes scroll."""

CONTROLS_WIDTH = 180
"""The note list and its buttons, left of the editor."""

LIST_HEIGHT = 170
"""About five notes; more scroll, until the user makes the panel taller."""

LIST_MIN_HEIGHT = 60


CONTROLS_STYLE = "QListWidget::item { padding: 2px 6px; }"
"""Compact list rows."""


_ICONS = Path(__file__).with_name("icons")


class NoteView(MarkdownView):
    """A note, rendered. Its checkboxes can be clicked."""

    task_clicked = Signal(int)
    """A checkbox was clicked: the first is 0, and so on."""

    def __init__(self) -> None:
        """Create an empty view."""
        super().__init__(NOTE_WIDTH, NOTE_HEIGHT)
        self.viewport().installEventFilter(self)

    def show_note(self, markdown: str) -> None:
        """Show ``markdown``, rendered, and keep where it was scrolled to."""
        scrolled = self.verticalScrollBar().value()
        self.show_markdown(markdown)
        self.verticalScrollBar().setValue(scrolled)

    @override
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Report clicks on the checkboxes."""
        if (
            isinstance(event, QMouseEvent)
            and event.type() is QEvent.Type.MouseButtonRelease
            and event.button() is Qt.MouseButton.LeftButton
        ):
            task = self._task_at(event.position().toPoint())
            if task is not None:
                self.task_clicked.emit(task)
                return True
        return super().eventFilter(watched, event)

    def _task_at(self, position: QPoint) -> int | None:
        """The number of the task item at ``position``, if there is one."""
        if self.anchorAt(position):
            return None  # A link: let it open.
        clicked = self.cursorForPosition(position).block()
        if not _is_task(clicked):
            return None
        task = 0
        block = self.document().begin()
        while block != clicked:
            task += _is_task(block)
            block = block.next()
        return task


class NoteChooser(QWidget):
    """Chooses the note a note panel shows, and closes the panel."""

    def __init__(self) -> None:
        """Create the chooser. The tool connects its signals."""
        super().__init__()
        self.notes = QComboBox()
        self.close_panel = icon_button(_ICONS / "close.svg", "Close this note panel")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.notes, stretch=1)
        layout.addWidget(self.close_panel)

    def show_notes(self, titles: Sequence[str], shown: str | None) -> None:
        """Offer ``titles``, with ``shown`` chosen, without reporting a choice."""
        self.notes.blockSignals(True)
        self.notes.clear()
        self.notes.addItems(list(titles))
        self.notes.setCurrentIndex(-1 if shown is None else list(titles).index(shown))
        self.notes.blockSignals(False)


class NoteControls(QWidget):
    """The note list and buttons to manage notes, left of the editor."""

    def __init__(self) -> None:
        """Create the controls. The tool connects their signals."""
        super().__init__()
        self.setFixedWidth(CONTROLS_WIDTH)
        self.setStyleSheet(CONTROLS_STYLE)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search notes")
        self.search.setClearButtonEnabled(True)
        self.notes = _NoteList()
        self.notes.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.new = icon_button(_ICONS / "new.svg", "New note")
        self.rename = icon_button(_ICONS / "rename.svg", "Rename note")
        self.delete = icon_button(_ICONS / "delete.svg", "Delete note")
        self.new_panel = icon_button(
            _ICONS / "new-panel.svg", "New note panel, showing this note"
        )

        self.title = QLineEdit()
        self.confirm_rename = QPushButton("Rename")
        self.cancel_rename = QPushButton("Cancel")
        self.title_problem = _dim_label()
        self._renaming = _stack(
            self.title, _row(self.confirm_rename, self.cancel_rename)
        )

        self.delete_question = QLabel()
        self.confirm_delete = QPushButton("Delete")
        self.cancel_delete = QPushButton("Keep it")
        self.delete_question.setWordWrap(True)
        self._deleting = _stack(
            self.delete_question, _row(self.confirm_delete, self.cancel_delete)
        )

        self.status = _dim_label()
        self.hotkey_problems = _dim_label()

        buttons = QHBoxLayout()
        for button in (self.new, self.rename, self.delete):
            buttons.addWidget(button)
        buttons.addStretch()
        buttons.addWidget(self.new_panel)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.search)
        layout.addWidget(self.notes)
        layout.addLayout(buttons)
        for part in (
            self._renaming,
            self.title_problem,
            self._deleting,
            self.status,
            self.hotkey_problems,
        ):
            layout.addWidget(part)
        self.finish_renaming()
        self.finish_deleting()
        self.show_status("")
        self.show_hotkey_problems("")

    @property
    def renaming(self) -> bool:
        """Whether the title field for renaming shows."""
        return not self._renaming.isHidden()

    @property
    def deleting(self) -> bool:
        """Whether Delete waits for the user to confirm."""
        return not self._deleting.isHidden()

    def show_notes(
        self, titles: Sequence[str], current: str | None, *, filtered: bool
    ) -> None:
        """List ``titles``, with ``current`` selected if it is listed.

        Args:
            titles: The notes to list.
            current: The note in the editor, if any.
            filtered: Whether the search left out notes. Dragging notes is off
                then, as their order among the hidden ones isn't clear.
        """
        self.notes.blockSignals(True)
        self.notes.clear()
        self.notes.addItems(list(titles))
        if current is not None and current in titles:
            self.notes.setCurrentRow(list(titles).index(current))
        self.notes.blockSignals(False)
        self.notes.setDragDropMode(
            QListWidget.DragDropMode.NoDragDrop
            if filtered
            else QListWidget.DragDropMode.InternalMove
        )
        for button in (self.rename, self.delete):
            button.setEnabled(current is not None)

    def start_renaming(self, title: str) -> None:
        """Show the title field, filled with ``title``."""
        self.finish_deleting()
        self.title.setText(title)
        self.title.selectAll()
        self._renaming.setVisible(True)
        self.title.setFocus()

    def show_title_problem(self, problem: str) -> None:
        """Tell the user why the title can't be used."""
        self.title_problem.setText(problem)
        self.title_problem.setVisible(bool(problem))

    def finish_renaming(self) -> None:
        """Hide the title field."""
        self._renaming.setVisible(False)
        self.show_title_problem("")

    def start_deleting(self, title: str) -> None:
        """Ask whether to delete the note ``title``."""
        self.finish_renaming()
        self.delete_question.setText(f"Delete {title}?")
        self._deleting.setVisible(True)

    def finish_deleting(self) -> None:
        """Stop asking."""
        self._deleting.setVisible(False)

    def show_hotkey_problems(self, text: str) -> None:
        """Tell the user which hotkeys can't be used, or hide the message."""
        self.hotkey_problems.setText(text)
        self.hotkey_problems.setVisible(bool(text))

    def show_status(self, text: str) -> None:
        """Tell the user about a problem, or hide the message if ``text`` is empty."""
        self.status.setText(text)
        self.status.setVisible(bool(text))


class NoteEditor(QPlainTextEdit):
    """The Markdown of a note. As large as a note until the user resizes it."""

    def __init__(self) -> None:
        """Create an empty editor."""
        super().__init__()
        self.setPlaceholderText("Markdown, e.g.\n# Act 1\n- [ ] Get the gem")

    @override
    def sizeHint(self) -> QSize:
        return QSize(NOTE_WIDTH, NOTE_HEIGHT)

    @override
    def minimumSizeHint(self) -> QSize:
        return QSize(theme.MIN_TEXT_WIDTH, theme.MIN_TEXT_HEIGHT)


def _is_task(block: QTextBlock) -> bool:
    return block.blockFormat().marker() in (
        QTextBlockFormat.MarkerType.Checked,
        QTextBlockFormat.MarkerType.Unchecked,
    )


class _NoteList(QListWidget):
    """About five notes tall until the user makes the panel taller."""

    @override
    def sizeHint(self) -> QSize:
        return QSize(CONTROLS_WIDTH, LIST_HEIGHT)

    @override
    def minimumSizeHint(self) -> QSize:
        return QSize(CONTROLS_WIDTH, LIST_MIN_HEIGHT)


def _dim_label() -> QLabel:
    label = QLabel()
    label.setStyleSheet(theme.DIM_STYLE)
    label.setWordWrap(True)
    return label


def _row(*widgets: QWidget) -> QWidget:
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    for widget in widgets:
        layout.addWidget(widget)
    return row


def _stack(*widgets: QWidget) -> QWidget:
    stack = QWidget()
    layout = QVBoxLayout(stack)
    layout.setContentsMargins(0, 0, 0, 0)
    for widget in widgets:
        layout.addWidget(widget)
    return stack
