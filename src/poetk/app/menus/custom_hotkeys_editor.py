"""Adds, edits and deletes the hotkeys that the user adds themselves."""

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from poetk import theme
from poetk.actions import Action
from poetk.app.menus.config import CustomHotkey, MenuItem
from poetk.app.menus.item_fields import EMPTY, ICONS, ItemFields, show_look
from poetk.app.menus.page import framed
from poetk.hotkeys import HotkeyEditor
from poetk.options import EditorContext
from poetk.widgets import icon_button

LIST_HEIGHT = 110

NO_KEY = "No key"
"""Shown in the list for a hotkey without keys yet."""

NO_CUSTOM_HOTKEYS = (
    "Add a hotkey that does what an item of a menu does, e.g. F5 to send "
    "/hideout in the chat."
)


class CustomHotkeyEditor(QWidget):
    """Edits one hotkey: its keys, and what it does."""

    changed = Signal()
    """The user changed the hotkey."""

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
        self.fields = ItemFields(actions)
        self.fields.item = hotkey
        # In the form of the fields, so that all labels line up.
        self.fields.form.insertRow(0, "Hotkey", self._keys.widget)
        self.fields.form.insertRow(1, "", self.problem)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.fields)

        recorder = self._keys.widget.findChild(QKeySequenceEdit)
        assert recorder is not None  # The hotkey editor records the keys.
        recorder.keySequenceChanged.connect(lambda keys: self.changed.emit())
        self.fields.edited.connect(self.changed)
        self.show_problem("")

    @property
    def id(self) -> str:
        """The id of the hotkey."""
        return self._id

    @property
    def values(self) -> dict[str, Any]:
        """The hotkey as the user edited it, to be validated as a `CustomHotkey`."""
        item = self.fields.item
        keys = self._keys.value()
        return {
            "id": self.id,
            "hotkey": keys,
            "label": item.label,
            "action": item.action,
        }

    def title(self, menu_titles: Mapping[str, str]) -> str:
        """The keys and what they do, for the list."""
        keys = self._keys.value() or NO_KEY
        return f"{keys}: {self.fields.item.title(menu_titles) or EMPTY}"

    def show_problem(self, text: str) -> None:
        """Tell the user why the hotkey doesn't work, or nothing if it does."""
        self.problem.setText(text)
        self.fields.form.setRowVisible(self.problem, bool(text))


class CustomHotkeysEditor(QWidget):
    """Lists the hotkeys that the user added, with an editor for the selected one."""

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
        self.list = QListWidget()
        self.list.setFixedHeight(LIST_HEIGHT)
        theme.style(self.list, framed)
        self.new = icon_button(ICONS / "new.svg", "New hotkey")
        self.delete = icon_button(ICONS / "delete.svg", "Delete hotkey")
        self.hint = QLabel(NO_CUSTOM_HOTKEYS)
        self.hint.setWordWrap(True)
        theme.style_dim(self.hint)
        self.editors = QStackedWidget()

        buttons = QHBoxLayout()
        buttons.addWidget(self.new)
        buttons.addWidget(self.delete)
        buttons.addStretch()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.list)
        layout.addLayout(buttons)
        layout.addWidget(self.hint)
        layout.addWidget(self.editors)

        self.list.currentRowChanged.connect(self.editors.setCurrentIndex)
        for hotkey in hotkeys:
            self._add(hotkey)
        self.list.setCurrentRow(0)
        self._show_titles()
        self.new.clicked.connect(lambda: self.add_hotkey())
        self.delete.clicked.connect(lambda: self.delete_current())

    @property
    def values(self) -> dict[str, Any]:
        """The hotkeys as edited, to be validated as `CustomHotkeysConfig`."""
        return {"hotkeys": [editor.values for editor in self._editors]}

    @property
    def current(self) -> CustomHotkeyEditor | None:
        """The editor of the selected hotkey, if there is one."""
        editor = self.editors.currentWidget()
        assert editor is None or isinstance(editor, CustomHotkeyEditor)
        return editor

    def add_hotkey(self) -> None:
        """Add a hotkey without keys at the end, and edit it."""
        editor = self._add(CustomHotkey())
        self.list.setCurrentRow(self.list.count() - 1)
        self._show_titles()
        editor.fields.label.setFocus()

    def delete_current(self) -> None:
        """Delete the selected hotkey."""
        editor = self.current
        assert editor is not None  # Without a hotkey, the button is disabled.
        # First from the stack, so that both select the same hotkey afterwards.
        self.editors.removeWidget(editor)
        editor.deleteLater()
        self.list.takeItem(self.list.currentRow())
        self.editors.setCurrentIndex(self.list.currentRow())
        self._show_titles()

    def show_actions(self, actions: Sequence[Action]) -> None:
        """Offer the hotkeys of the tools that do ``actions``."""
        self._actions = actions
        for editor in self._editors:
            editor.fields.show_actions(actions)

    def show_menus(self, titles: Mapping[str, str]) -> None:
        """Offer to open the menus with ``titles``, by id."""
        self._menu_titles = titles
        for editor in self._editors:
            editor.fields.show_menus(titles)
        self._show_titles()

    def show_hotkey_problems(self, problems: Mapping[str, str]) -> None:
        """Show why hotkeys don't work, by their id."""
        for editor in self._editors:
            editor.show_problem(problems.get(editor.id, ""))

    def select(self, id: str) -> None:
        """Show the editor of the hotkey with ``id``."""
        self.list.setCurrentRow([editor.id for editor in self._editors].index(id))

    @property
    def _editors(self) -> list[CustomHotkeyEditor]:
        """The editors of the hotkeys, in the order of the list."""
        widgets = (self.editors.widget(row) for row in range(self.editors.count()))
        return [widget for widget in widgets if isinstance(widget, CustomHotkeyEditor)]

    def _add(self, hotkey: CustomHotkey) -> CustomHotkeyEditor:
        editor = CustomHotkeyEditor(hotkey, self._actions, self._on_recording)
        editor.fields.show_menus(self._menu_titles)
        editor.changed.connect(self._show_titles)
        self.editors.addWidget(editor)
        list_item = QListWidgetItem()
        list_item.setSizeHint(QSize(0, 24))
        self.list.addItem(list_item)
        return editor

    def _show_titles(self) -> None:
        """Show the hotkeys in the list as edited."""
        editors = self._editors
        for row, editor in enumerate(editors):
            list_item = self.list.item(row)
            list_item.setText(editor.title(self._menu_titles))
            show_look(list_item, MenuItem(action=editor.fields.item.action))
        self.delete.setEnabled(bool(editors))
        self.editors.setVisible(bool(editors))
        self.hint.setVisible(not editors)
