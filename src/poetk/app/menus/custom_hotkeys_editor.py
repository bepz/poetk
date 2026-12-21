"""Adds, edits and deletes the custom hotkeys: those that the user adds."""

from collections.abc import Callable, Mapping, Sequence
from typing import Any, override

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import (
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from poetk import theme
from poetk.actions import Action
from poetk.app.clickable import Clickable
from poetk.app.menus.config import CustomHotkey
from poetk.app.menus.item_fields import EMPTY, ICONS, ItemFields, look_of
from poetk.hotkeys import HotkeyEditor
from poetk.options import EditorContext
from poetk.theme import ICON_SIZE
from poetk.widgets import icon_button

LABEL_GAP = 12
"""The space between a label and its field, the same on the whole page."""

INDENT = 12
"""How far the fields of an open hotkey are indented, past a line."""

ADD_HOTKEY = "Add custom hotkey"

NO_CUSTOM_HOTKEYS = (
    "Add a hotkey that does what an item of a menu does, e.g. F5 to send "
    "/hideout in the chat."
)


_LINE_WIDTH = 2


def _details_style(colors: theme.Theme) -> str:
    line = theme.translucent(colors.accent, 60)
    return (
        f"QFrame#details {{ border: none; border-left: {_LINE_WIDTH}px solid {line}; }}"
    )


class CustomHotkeyEditor(QWidget):
    """Edits one hotkey: a row with what it does and its keys, and fields below.

    The fields show while the hotkey is `editing`. Clicking the row asks for
    that, see `edit_requested`.
    """

    changed = Signal()
    """The user changed the hotkey."""

    edit_requested = Signal()
    """The user clicked the row, to edit the hotkey or to stop."""

    delete_requested = Signal()
    """The user clicked the bin."""

    def __init__(
        self,
        hotkey: CustomHotkey,
        actions: Sequence[Action],
        on_recording: Callable[[bool], None],
    ) -> None:
        """Create an editor for ``hotkey``. See `CustomHotkeysEditor` for the rest."""
        super().__init__()
        self._id = hotkey.id
        self._keys = HotkeyEditor().create(
            hotkey.hotkey,
            optional=True,
            context=EditorContext(on_recording=on_recording),
        )
        self.problem = QLabel()
        self.problem.setWordWrap(True)
        theme.style(self.problem, lambda colors: f"color: {colors.error};")
        self.delete = icon_button(ICONS / "delete.svg", "Delete custom hotkey")
        self.delete.clicked.connect(self.delete_requested)

        self.row = Clickable()
        self.row.setToolTip("Click to edit what it does")
        self.row.clicked.connect(self.edit_requested)
        self._icon = QLabel()
        self.text = QLabel()
        self.text.setWordWrap(True)
        theme.style(
            self.text,
            lambda colors: f'QLabel[editing="true"] {{ color: {colors.accent}; }}',
        )
        title = QHBoxLayout(self.row)
        title.setContentsMargins(0, 0, 0, 0)
        title.addWidget(self._icon)
        title.addWidget(self.text, stretch=1)

        self.fields = ItemFields(actions)
        self.fields.item = hotkey
        self.fields.form.setHorizontalSpacing(LABEL_GAP)
        self.details = QFrame()
        self.details.setObjectName("details")
        theme.style(self.details, _details_style)
        details = QVBoxLayout(self.details)
        details.setContentsMargins(INDENT - _LINE_WIDTH, 2, 0, 6)
        details.addWidget(self.fields)
        self.details.hide()

        keys = QHBoxLayout()
        keys.setSpacing(LABEL_GAP)
        keys.addWidget(self._keys.widget, stretch=1)
        # At the top, next to the field: a warning may show below the field.
        keys.addWidget(self.delete, alignment=Qt.AlignmentFlag.AlignTop)
        right = QVBoxLayout()
        right.addLayout(keys)
        right.addWidget(self.problem)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(LABEL_GAP)
        grid.addWidget(self.row, 0, 0, Qt.AlignmentFlag.AlignTop)
        # At the top, so that the bin stays next to the field.
        grid.addLayout(right, 0, 1, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(self.details, 1, 0, 1, 2)
        grid.setColumnStretch(1, 1)

        recorder = self._keys.widget.findChild(QKeySequenceEdit)
        assert recorder is not None  # The hotkey editor records the keys.
        self.recorder = recorder
        recorder.keySequenceChanged.connect(lambda keys: self.changed.emit())
        self.fields.edited.connect(self.changed)
        self.show_problem("")
        self.show_title({})

    @override
    def showEvent(self, event: QShowEvent) -> None:
        # As tall as the field, which is known only in the font it shows in.
        # What it does is centered on the field, also when a problem shows.
        height = self.recorder.sizeHint().height()
        self.delete.setFixedHeight(height)
        self.row.setMinimumHeight(height)
        super().showEvent(event)

    @property
    def id(self) -> str:
        """The id of the hotkey."""
        return self._id

    @property
    def editing(self) -> bool:
        """Whether the fields of the hotkey show; set it to show or hide them."""
        return not self.details.isHidden()

    @editing.setter
    def editing(self, editing: bool) -> None:
        self.details.setVisible(editing)
        # What it does shows in the accent while its fields show.
        self.text.setProperty("editing", editing)
        self.text.style().unpolish(self.text)
        self.text.style().polish(self.text)

    def set_label_width(self, width: int) -> None:
        """Make the labels ``width`` wide, so that the fields line up with others."""
        self.row.setFixedWidth(width)
        form = self.fields.form
        for row in range(form.rowCount()):
            item = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
            assert item is not None  # Every row of the fields has a label.
            label = item.widget()
            assert label is not None
            label.setFixedWidth(width - INDENT)

    @property
    def values(self) -> dict[str, Any]:
        """The hotkey as the user edited it, to be validated as a `CustomHotkey`."""
        item = self.fields.item
        return {
            "id": self.id,
            "hotkey": self._keys.value(),
            "label": item.label,
            "action": item.action,
        }

    def show_title(self, menu_titles: Mapping[str, str]) -> None:
        """Show what the hotkey does in its row; it may open one of ``menu_titles``."""
        item = self.fields.item
        icon, hint = look_of(item.action)
        self._icon.setPixmap(theme.icon(icon).pixmap(ICON_SIZE))
        self._icon.setToolTip(hint)
        self.text.setText(item.title(menu_titles) or EMPTY)

    def show_problem(self, text: str) -> None:
        """Tell the user why the hotkey doesn't work, or nothing if it does."""
        self.problem.setText(text)
        self.problem.setVisible(bool(text))


class CustomHotkeysEditor(QWidget):
    """Lists the custom hotkeys, each with its keys, and edits one at a time."""

    def __init__(
        self,
        hotkeys: Sequence[CustomHotkey],
        actions: Sequence[Action],
        on_recording: Callable[[bool], None] = lambda recording: None,
    ) -> None:
        """Create an editor of ``hotkeys``.

        Args:
            hotkeys: The hotkeys as they are saved.
            actions: What the hotkeys of the running tools do.
            on_recording: Called with `True` when a hotkey field starts to
                record keys, and with `False` when it stops.
        """
        super().__init__()
        self._actions = actions
        self._on_recording = on_recording
        self._menu_titles: Mapping[str, str] = {}
        self._label_width: int | None = None
        self._rows = QVBoxLayout()
        self.hint = QLabel(NO_CUSTOM_HOTKEYS)
        self.hint.setWordWrap(True)
        theme.style_dim(self.hint)
        self.new = QPushButton(theme.icon(ICONS / "new.svg"), ADD_HOTKEY)
        self.new.setIconSize(ICON_SIZE)
        self.new.clicked.connect(lambda: self.add_hotkey())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self._rows)
        layout.addWidget(self.hint)
        layout.addWidget(self.new, alignment=Qt.AlignmentFlag.AlignLeft)
        for hotkey in hotkeys:
            self._add(hotkey)
        self._show_hint()

    @property
    def values(self) -> dict[str, Any]:
        """The hotkeys as edited, to be validated as `CustomHotkeysConfig`."""
        return {"hotkeys": [editor.values for editor in self.editors]}

    @property
    def editors(self) -> list[CustomHotkeyEditor]:
        """The editors of the hotkeys, in order."""
        rows = (self._rows.itemAt(index) for index in range(self._rows.count()))
        widgets = (row.widget() for row in rows if row is not None)
        return [widget for widget in widgets if isinstance(widget, CustomHotkeyEditor)]

    @property
    def current(self) -> CustomHotkeyEditor | None:
        """The editor of the hotkey whose fields show, if one does."""
        return next((editor for editor in self.editors if editor.editing), None)

    @property
    def label_width(self) -> int | None:
        """How wide the labels are, so that the fields line up with others.

        `None` until it is set: then they are as wide as they need.
        """
        return self._label_width

    @label_width.setter
    def label_width(self, width: int) -> None:
        self._label_width = width
        for editor in self.editors:
            editor.set_label_width(width)

    def add_hotkey(self) -> None:
        """Add a hotkey without keys at the end, and record its keys."""
        editor = self._add(CustomHotkey())
        self.select(editor.id)
        self._show_hint()
        editor.recorder.setFocus()

    def select(self, id: str) -> None:
        """Show the fields of the hotkey with ``id``, and only those."""
        for editor in self.editors:
            editor.editing = editor.id == id

    def show_actions(self, actions: Sequence[Action]) -> None:
        """Offer the hotkeys of the tools that do ``actions``."""
        self._actions = actions
        for editor in self.editors:
            editor.fields.show_actions(actions)

    def show_menus(self, titles: Mapping[str, str]) -> None:
        """Offer to open the menus with ``titles``, by id."""
        self._menu_titles = titles
        for editor in self.editors:
            editor.fields.show_menus(titles)
            editor.show_title(titles)

    def show_hotkey_problems(self, problems: Mapping[str, str]) -> None:
        """Show why hotkeys don't work, by their id."""
        for editor in self.editors:
            editor.show_problem(problems.get(editor.id, ""))

    def _add(self, hotkey: CustomHotkey) -> CustomHotkeyEditor:
        editor = CustomHotkeyEditor(hotkey, self._actions, self._on_recording)
        editor.fields.show_menus(self._menu_titles)
        editor.show_title(self._menu_titles)
        if self._label_width is not None:
            editor.set_label_width(self._label_width)
        editor.changed.connect(lambda: editor.show_title(self._menu_titles))
        editor.edit_requested.connect(lambda: self._toggle(editor))
        editor.delete_requested.connect(lambda: self._delete(editor))
        self._rows.addWidget(editor)
        return editor

    def _toggle(self, editor: CustomHotkeyEditor) -> None:
        self.select("" if editor.editing else editor.id)

    def _delete(self, editor: CustomHotkeyEditor) -> None:
        self._rows.removeWidget(editor)
        editor.hide()
        editor.deleteLater()
        self._show_hint()

    def _show_hint(self) -> None:
        self.hint.setVisible(not self.editors)
