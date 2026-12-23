"""The options page with the hotkeys of poetk and every tool, and the user's own."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, override

from pydantic import BaseModel
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QWidget,
)

from poetk import theme
from poetk.app.clickable import Clickable
from poetk.app.menus.text_hotkeys_editor import LABEL_GAP, TextHotkeysEditor
from poetk.app.model_form import create_editor
from poetk.hotkeys import HotkeyEditor
from poetk.options import Editor, EditorContext, field_title, option_editor
from poetk.theme import ICON_SIZE

TEXT_HEADING = "Text hotkeys"
TEXT_GROUP = "poetk.text"
"""The key of the user's own hotkeys, for `HotkeysPage.show_group`."""

MIN_LABEL_WIDTH = 120
"""The narrowest the column of the labels gets, so that text hotkeys show."""

_ICONS = Path(__file__).parent.parent / "icons"
TEXT_ICON = _ICONS / "hotkey.svg"
_FOLDED_ICON = _ICONS / "chevron-right.svg"
_UNFOLDED_ICON = _ICONS / "chevron-down.svg"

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


class _Heading(Clickable):
    """The heading of a group, which folds or unfolds the group when clicked.

    Folded, it sums up the group's hotkeys at its end.
    """

    def __init__(self, title: str, icon: Path | None) -> None:
        super().__init__()
        self.setObjectName("groupHeading")
        self.setToolTip("Click to fold or unfold")
        self._chevron = QLabel()
        self.text = QLabel(title)
        theme.style_heading(self.text)
        self.summary = QLabel()
        theme.style_dim(self.summary)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 8, 0, 0)
        row.addWidget(self._chevron)
        if icon is not None:
            picture = QLabel()
            picture.setPixmap(theme.icon(icon).pixmap(ICON_SIZE))
            row.addWidget(picture)
        row.addWidget(self.text, stretch=1)
        row.addWidget(self.summary)
        self.show_folded(False, "")

    def show_folded(self, folded: bool, summary: str) -> None:
        """Show whether the group is folded, and then ``summary``."""
        chevron = _FOLDED_ICON if folded else _UNFOLDED_ICON
        self._chevron.setPixmap(theme.icon(chevron).pixmap(ICON_SIZE))
        self.summary.setText(summary)
        self.summary.setVisible(folded)


@dataclass
class _Group:
    heading: _Heading
    rows: list[QWidget] = field(default_factory=list)
    """What folding hides: everything below the heading."""
    editors: dict[str, Editor] = field(default_factory=dict)
    folded: bool = False
    shown: bool = True

    def show_rows(self) -> None:
        """Show the rows while the group shows and isn't folded."""
        for row in self.rows:
            row.setVisible(self.shown and not self.folded)


class HotkeysPage(QScrollArea):
    """Lists the hotkeys of poetk and the tools, grouped, then the user's own.

    The hotkeys of poetk and the tools stay part of their options: the page
    only edits them, see `values_of`. Clicking the heading of a group folds or
    unfolds it.
    """

    def __init__(
        self,
        groups: Sequence[HotkeyGroup],
        text_hotkeys: QWidget,
        on_recording: Callable[[bool], None] = lambda recording: None,
    ) -> None:
        """Create a page with ``groups`` first, then ``text_hotkeys``, the user's.

        ``on_recording`` is called with `True` when a hotkey field starts to
        record keys, and with `False` when it stops.
        """
        super().__init__()
        self.text_hotkeys = text_hotkeys
        self._context = EditorContext(on_recording=on_recording)
        self._groups: dict[str, _Group] = {}
        self._content = QWidget()
        # One grid for all groups, so that their fields line up.
        self._grid = QGridLayout(self._content)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setColumnStretch(1, 1)
        self._grid.setHorizontalSpacing(LABEL_GAP)
        self._labels: list[QLabel] = []
        for group in groups:
            self._add_group(group)
        self._add_heading(TEXT_GROUP, TEXT_HEADING, TEXT_ICON)
        self._add_row(text_hotkeys)
        self._grid.setRowStretch(self._grid.rowCount(), 1)
        self.setWidget(self._content)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet(_TRANSPARENT)

    @property
    def group_titles(self) -> list[str]:
        """The titles of the groups that show, in order, then the user's hotkeys."""
        return [
            group.heading.text.text() for group in self._groups.values() if group.shown
        ]

    def values_of(self, key: str) -> dict[str, Any]:
        """The hotkeys of the group ``key`` as edited, by option name.

        Empty for a group that the page doesn't have, or doesn't edit.
        """
        group = self._groups.get(key)
        editors = group.editors if group else {}
        return {name: editor.value() for name, editor in editors.items()}

    @override
    def showEvent(self, event: QShowEvent) -> None:
        # Only now are the labels in the font they show in.
        width = max(
            [MIN_LABEL_WIDTH, *(label.sizeHint().width() for label in self._labels)]
        )
        self._grid.setColumnMinimumWidth(0, width)
        if isinstance(self.text_hotkeys, TextHotkeysEditor):
            self.text_hotkeys.label_width = width
        super().showEvent(event)

    def is_folded(self, key: str) -> bool:
        """Whether the group ``key`` is folded."""
        return self._groups[key].folded

    def set_folded(self, key: str, folded: bool) -> None:
        """Fold the group ``key``, or unfold it."""
        group = self._groups[key]
        group.folded = folded
        group.show_rows()
        group.heading.show_folded(folded, _summary(group.editors))

    def set_shown(self, key: str, shown: bool) -> None:
        """Show the group ``key``, or hide it, like that of a tool that is off.

        Its hotkeys stay part of `values_of`.
        """
        group = self._groups[key]
        group.shown = shown
        group.heading.setVisible(shown)
        group.show_rows()

    def show_group(self, key: str) -> None:
        """Unfold the group ``key``, and scroll to it."""
        self.set_folded(key, False)
        self._content.adjustSize()  # Places the headings, also before it shows.
        self.verticalScrollBar().setValue(self._groups[key].heading.y())

    def _add_heading(self, key: str, title: str, icon: Path | None) -> None:
        heading = _Heading(title, icon)
        heading.clicked.connect(lambda: self.set_folded(key, not self.is_folded(key)))
        self._groups[key] = _Group(heading)
        self._add_row(heading)

    def _add_group(self, group: HotkeyGroup) -> None:
        self._add_heading(group.key, group.title, group.icon)
        if group.value is None:
            problem = QLabel(group.problem)
            problem.setWordWrap(True)
            theme.style_dim(problem)
            self._add_row(problem)
            return
        editors = self._groups[group.key].editors
        model = type(group.value)
        for name in hotkey_options(model):
            field = model.model_fields[name]
            editor = create_editor(field, getattr(group.value, name), self._context)
            label = QLabel(field_title(name, field))
            label.setToolTip(field.description or "")
            editor.widget.setToolTip(field.description or "")
            self._add_row(editor.widget, label)
            self._labels.append(label)
            editors[name] = editor

    def _add_row(self, widget: QWidget, label: QLabel | None = None) -> None:
        """Add ``widget`` below the others, after ``label`` or across both columns.

        A row below a heading belongs to that heading's group.
        """
        row = self._grid.rowCount()
        if label is None:
            self._grid.addWidget(widget, row, 0, 1, 2)
        else:
            self._grid.addWidget(label, row, 0)
            self._grid.addWidget(widget, row, 1)
        group = next(reversed(self._groups.values()))
        if widget is not group.heading:
            group.rows += [widget] if label is None else [label, widget]


def _summary(editors: Mapping[str, Editor]) -> str:
    """The hotkeys that are set, or how many there are if none is."""
    if not editors:
        return ""
    keys = [key for editor in editors.values() if (key := editor.value())]
    if keys:
        return ", ".join(keys)
    count = len(editors)
    return f"{count} hotkey{'s' if count > 1 else ''}, none set"
