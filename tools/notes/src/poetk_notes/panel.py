"""The widgets on the Notes panel."""

from collections.abc import Sequence
from pathlib import Path
from typing import override

from PySide6.QtCore import QEvent, QObject, QPoint, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QMouseEvent, QTextBlock, QTextBlockFormat
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from poetk import MarkdownView

PANEL_WIDTH = 320
"""Notes wrap at this width, so long lines don't stretch the panel."""

CONTROLS_WIDTH = 180
"""The note list and its buttons, left of the note."""

NO_MAXIMUM = 16_777_215
"""Qt's largest widget size (QWIDGETSIZE_MAX), which PySide6 doesn't export."""

LIST_HEIGHT = 170
"""About five notes; more scroll."""

DIM_STYLE = "color: #a09a8c;"

CONTROLS_STYLE = """
QListWidget::item { padding: 2px 6px; }
QPushButton:checked { background-color: rgba(200, 170, 110, 90); }
"""
"""Compact list rows, and a pressed look for the Edit toggle."""

ICON_BUTTON_WIDTH = 30
ICON_SIZE = QSize(18, 18)
"""As large as the icons of the overlay's own buttons."""

_ICONS = Path(__file__).with_name("icons")


class NoteView(QWidget):
    """The current note: rendered, or as Markdown in an editor."""

    task_clicked = Signal(int)
    """A checkbox in the rendered note was clicked: the first is 0, and so on."""

    def __init__(self, max_height: int) -> None:
        """Create an empty view that grows up to ``max_height`` before scrolling."""
        super().__init__()
        _fix_width(self, PANEL_WIDTH)
        self._max_height = max_height
        self._interactive = False
        self.rendered = MarkdownView(PANEL_WIDTH, max_height)
        self.rendered.viewport().installEventFilter(self)
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("Markdown, e.g.\n# Act 1\n- [ ] Get the gem")
        self.editor.setFixedWidth(PANEL_WIDTH)
        self.editor.setFixedHeight(max_height)
        self.editor.setVisible(False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.rendered)
        layout.addWidget(self.editor)
        layout.addStretch()  # A short note stays at the top.

    @property
    def editing(self) -> bool:
        """Whether the editor shows instead of the rendered note."""
        return not self.editor.isHidden()

    def show_note(self, markdown: str) -> None:
        """Show ``markdown``, rendered and in the editor."""
        scrolled = self.rendered.verticalScrollBar().value()
        self.rendered.show_markdown(markdown)
        self.rendered.verticalScrollBar().setValue(scrolled)
        if self.editor.toPlainText() != markdown:
            self.editor.setPlainText(markdown)

    def show_message(self, text: str) -> None:
        """Show ``text`` instead of a note, e.g. because there are none."""
        self.rendered.show_text(text)
        self.editor.clear()

    def set_editing(self, editing: bool) -> None:
        """Show the editor, or the rendered note."""
        self.editor.setVisible(editing)
        self.rendered.setVisible(not editing)

    def set_max_height(self, max_height: int) -> None:
        """Let notes grow up to ``max_height`` before they scroll."""
        self._max_height = max_height
        self.rendered.set_max_height(max_height)
        self.editor.setFixedHeight(max_height)
        self._fit_height()

    def set_interactive(self, interactive: bool) -> None:
        """Take the editor's height in interactive mode, so Edit keeps the size.

        In passive mode, the view is only as tall as the note.
        """
        self._interactive = interactive
        self._fit_height()

    def _fit_height(self) -> None:
        if self._interactive:
            self.setFixedHeight(self._max_height)
        else:
            self.setMinimumHeight(0)
            self.setMaximumHeight(NO_MAXIMUM)

    @override
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Report clicks on the rendered note's checkboxes."""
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
        if self.rendered.anchorAt(position):
            return None  # A link: let it open.
        clicked = self.rendered.cursorForPosition(position).block()
        if not _is_task(clicked):
            return None
        task = 0
        block = self.rendered.document().begin()
        while block != clicked:
            task += _is_task(block)
            block = block.next()
        return task


class NoteControls(QWidget):
    """The note list and buttons to manage notes, for interactive mode."""

    def __init__(self) -> None:
        """Create the controls. The tool connects their signals."""
        super().__init__()
        _fix_width(self, CONTROLS_WIDTH)
        self.setStyleSheet(CONTROLS_STYLE)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search notes")
        self.search.setClearButtonEnabled(True)
        self.notes = QListWidget()
        self.notes.setFixedHeight(LIST_HEIGHT)
        self.notes.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.new = _icon_button("new.svg", "New note")
        self.rename = _icon_button("rename.svg", "Rename note")
        self.delete = _icon_button("delete.svg", "Delete note")
        self.edit = _icon_button("edit.svg", "Edit note")
        self.edit.setCheckable(True)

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
        for button in (self.new, self.rename, self.delete, self.edit):
            buttons.addWidget(button)
        buttons.addStretch()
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
            current: The note shown, if any.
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
        for button in (self.rename, self.delete, self.edit):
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


def _is_task(block: QTextBlock) -> bool:
    return block.blockFormat().marker() in (
        QTextBlockFormat.MarkerType.Checked,
        QTextBlockFormat.MarkerType.Unchecked,
    )


def _fix_width(widget: QWidget, width: int) -> None:
    widget.setFixedWidth(width)
    # Stretch inside the widget would otherwise stretch the panel to the screen.
    widget.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Maximum)


def _dim_label() -> QLabel:
    label = QLabel()
    label.setStyleSheet(DIM_STYLE)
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


def _icon_button(icon_file: str, tooltip: str) -> QPushButton:
    button = QPushButton(QIcon(str(_ICONS / icon_file)), "")
    button.setIconSize(ICON_SIZE)
    button.setToolTip(tooltip)
    button.setFixedWidth(ICON_BUTTON_WIDTH)
    return button
