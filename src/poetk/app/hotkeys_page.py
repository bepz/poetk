"""The options page with the hotkeys of poetk and every tool, and the user's own."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QWidget,
)

from poetk import theme
from poetk.app.model_form import create_editor
from poetk.hotkeys import HotkeyEditor
from poetk.options import Editor, EditorContext, field_title, option_editor
from poetk.theme import ICON_SIZE

CUSTOM_HEADING = "Your hotkeys"
CUSTOM_GROUP = "poetk.custom"
"""The key of the user's own hotkeys, for `HotkeysPage.show_group`."""

_TRANSPARENT = """
QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }
"""


def hotkey_options(model: type[BaseModel]) -> list[str]:
    """The names of the options of ``model`` that are hotkeys."""
    return [
        name
        for name, field in model.model_fields.items()
        if isinstance(option_editor(field), HotkeyEditor)
    ]


@dataclass(frozen=True)
class HotkeyGroup:
    """The hotkeys of poetk or of one tool, as the page lists them."""

    key: str
    """Tells the groups apart, like the tool's id."""

    title: str
    icon: Path | None
    value: BaseModel | None
    """The options that the hotkeys are part of. `None` while they are invalid,
    which ``problem`` then explains."""

    problem: str = ""


class HotkeysPage(QScrollArea):
    """Lists the hotkeys of poetk and the tools, grouped, then the user's own.

    The hotkeys of poetk and the tools stay part of their options: the page
    only edits them, see `values_of`.
    """

    def __init__(
        self,
        groups: Sequence[HotkeyGroup],
        custom: QWidget,
        on_recording: Callable[[bool], None] = lambda recording: None,
    ) -> None:
        """Create a page with ``groups`` first, then ``custom``, the user's hotkeys.

        ``on_recording`` is called with `True` when a hotkey field starts to
        record keys, and with `False` when it stops.
        """
        super().__init__()
        self.custom = custom
        self._context = EditorContext(on_recording=on_recording)
        self._headings: dict[str, QWidget] = {}
        self._editors: dict[str, dict[str, Editor]] = {}
        self._content = QWidget()
        # One grid for all groups, so that their fields line up.
        self._grid = QGridLayout(self._content)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setColumnStretch(1, 1)
        for group in groups:
            self._add_group(group)
        self._headings[CUSTOM_GROUP] = self._add_heading(CUSTOM_HEADING, None)
        self._add_row(custom)
        self._grid.setRowStretch(self._grid.rowCount(), 1)
        self.setWidget(self._content)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet(_TRANSPARENT)

    @property
    def group_titles(self) -> list[str]:
        """The titles of the groups, in order, then that of the user's hotkeys."""
        return [_title_of(heading) for heading in self._headings.values()]

    def values_of(self, key: str) -> dict[str, Any]:
        """The hotkeys of the group ``key`` as edited, by option name.

        Empty for a group that the page doesn't have, or doesn't edit.
        """
        editors = self._editors.get(key, {})
        return {name: editor.value() for name, editor in editors.items()}

    def show_group(self, key: str) -> None:
        """Scroll to the group ``key``."""
        self._content.adjustSize()  # Places the headings, also before it shows.
        self.verticalScrollBar().setValue(self._headings[key].y())

    def _add_group(self, group: HotkeyGroup) -> None:
        self._headings[group.key] = self._add_heading(group.title, group.icon)
        if group.value is None:
            problem = QLabel(group.problem)
            problem.setWordWrap(True)
            theme.style_dim(problem)
            self._add_row(problem)
            return
        editors: dict[str, Editor] = {}
        model = type(group.value)
        for name in hotkey_options(model):
            field = model.model_fields[name]
            editor = create_editor(field, getattr(group.value, name), self._context)
            label = QLabel(field_title(name, field))
            label.setToolTip(field.description or "")
            editor.widget.setToolTip(field.description or "")
            self._add_row(editor.widget, label)
            editors[name] = editor
        self._editors[group.key] = editors

    def _add_row(self, widget: QWidget, label: QLabel | None = None) -> None:
        """Add ``widget`` below the others, after ``label`` or across both columns."""
        row = self._grid.rowCount()
        if label is None:
            self._grid.addWidget(widget, row, 0, 1, 2)
        else:
            self._grid.addWidget(label, row, 0)
            self._grid.addWidget(widget, row, 1)

    def _add_heading(self, title: str, icon: Path | None) -> QWidget:
        heading = QWidget()
        row = QHBoxLayout(heading)
        row.setContentsMargins(0, 8, 0, 0)
        if icon is not None:
            picture = QLabel()
            picture.setPixmap(theme.icon(icon).pixmap(ICON_SIZE))
            row.addWidget(picture)
        text = QLabel(title)
        text.setObjectName("heading")
        theme.style_heading(text)
        row.addWidget(text, stretch=1)
        self._add_row(heading)
        return heading


def _title_of(heading: QWidget) -> str:
    text = heading.findChild(QLabel, "heading")
    assert text is not None  # Every heading has its text.
    return text.text()
