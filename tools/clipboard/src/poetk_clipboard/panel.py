"""The panel that edits the clipboard's entries, in interactive mode."""

from collections.abc import Sequence
from itertools import groupby
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from poetk import Action, GroupedComboBox, icon_button, theme
from poetk_clipboard.entries import Entry, ToolHotkey

LIST_HEIGHT = 150

_ICONS = Path(__file__).with_name("icons")

PANEL_ICON = _ICONS / "clipboard.svg"
"""Shown on the button of the minimized panel."""

WRITE_TEXT = "Write a text"
"""The choice that isn't a hotkey of a tool."""

_ENTRY_ROLE = Qt.ItemDataRole.UserRole


class HotkeyPicker(GroupedComboBox):
    """Chooses a hotkey of a running tool, grouped by tool, or to write a text."""

    def __init__(self) -> None:
        """Create a list that only offers to write a text."""
        super().__init__()
        self._actions: Sequence[Action] = ()
        self.hotkey = None

    @property
    def hotkey(self) -> ToolHotkey | None:
        """The chosen hotkey, or `None` to write a text.

        A hotkey of a tool that is off is added, marked as such.
        """
        return self.currentData()

    @hotkey.setter
    def hotkey(self, hotkey: ToolHotkey | None) -> None:
        self.clear()
        self.addItem(WRITE_TEXT, None)
        for tool, actions in groupby(self._actions, key=_tool):
            self.add_header(tool)
            for action in actions:
                choice = ToolHotkey(action=action.id, title=action.title)
                self.addItem(f"  {action.title}", choice)
        self.setCurrentIndex(self._row_of(hotkey))

    def show_actions(self, actions: Sequence[Action]) -> None:
        """Offer the hotkeys that do ``actions``, and keep what is chosen."""
        self._actions = sorted(actions, key=_tool)
        self.hotkey = self.hotkey  # Lists them anew.

    def _row_of(self, hotkey: ToolHotkey | None) -> int:
        """The row of ``hotkey``, added at the end if its tool is off."""
        if hotkey is None:
            return 0
        for row in range(self.count()):
            choice = self.itemData(row)
            if choice is not None and choice.action == hotkey.action:
                return row
        self.addItem(f"{hotkey.title} (tool is off)", hotkey)
        return self.count() - 1


def _tool(action: Action) -> str:
    return action.tool


class EntriesEditor(QWidget):
    """Lists the texts and hotkeys, and adds, edits, orders and deletes them."""

    changed = Signal()
    """The entries or their order changed."""

    def __init__(self) -> None:
        """Create an editor without entries."""
        super().__init__()
        self.list = QListWidget()
        self.list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.list.setMinimumHeight(LIST_HEIGHT)
        self.new = icon_button(_ICONS / "new.svg", "New entry")
        self.delete = icon_button(_ICONS / "delete.svg", "Delete entry")

        # Created in the order they show, which is also the order of Tab.
        self.label = QLineEdit()
        self.label.setPlaceholderText("Shown in the menu instead of the text")
        self.hotkey = HotkeyPicker()
        self.text = QLineEdit()
        self.text.setPlaceholderText("e.g. /hideout")
        self.send = QCheckBox("Send: press Enter before and after, e.g. for chat")
        self._fields = QWidget()
        form = QFormLayout(self._fields)
        form.setContentsMargins(0, 0, 0, 0)
        form.addRow("Label", self.label)
        form.addRow("Action", self.hotkey)
        form.addRow("Text", self.text)
        form.addRow(self.send)
        self._form = form

        self.status = QLabel()
        theme.style_dim(self.status)
        self.status.setWordWrap(True)

        buttons = QHBoxLayout()
        buttons.addWidget(self.new)
        buttons.addWidget(self.delete)
        buttons.addStretch()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.list, stretch=1)
        layout.addLayout(buttons)
        layout.addWidget(self._fields)
        layout.addWidget(self.status)

        self.list.currentRowChanged.connect(lambda row: self._show_current())
        self.list.model().rowsMoved.connect(lambda: self.changed.emit())
        self.new.clicked.connect(lambda: self.add_entry())
        self.delete.clicked.connect(lambda: self.delete_current())
        self.text.textEdited.connect(lambda text: self._edit(text=text))
        self.label.textEdited.connect(lambda label: self._edit(label=label))
        self.send.clicked.connect(lambda send: self._edit(send=send))
        self.hotkey.activated.connect(lambda row: self._choose_hotkey())
        self._show_current()

    @property
    def entries(self) -> list[Entry]:
        """The entries, in the order of the list."""
        return [
            self.list.item(row).data(_ENTRY_ROLE) for row in range(self.list.count())
        ]

    @property
    def current(self) -> Entry | None:
        """The entry selected in the list, if any."""
        item = self.list.currentItem()
        return None if item is None else item.data(_ENTRY_ROLE)

    def show_entries(self, entries: Sequence[Entry]) -> None:
        """List ``entries`` and select the first."""
        self.list.clear()
        for entry in entries:
            self._add_item(entry)
        self.list.setCurrentRow(0)
        self._show_current()

    def add_entry(self) -> None:
        """Add an empty entry at the end and edit it."""
        self._add_item(Entry())
        self.list.setCurrentRow(self.list.count() - 1)
        self.label.setFocus()
        self.changed.emit()

    def delete_current(self) -> None:
        """Delete the selected entry."""
        row = self.list.currentRow()
        self.list.takeItem(row)
        self._show_current()
        self.changed.emit()

    def show_actions(self, actions: Sequence[Action]) -> None:
        """Offer the hotkeys that do ``actions``."""
        self.hotkey.show_actions(actions)

    def show_status(self, text: str) -> None:
        """Tell the user something, e.g. that the hotkey can't be used."""
        self.status.setText(text)
        self.status.setVisible(bool(text))

    def _add_item(self, entry: Entry) -> None:
        item = QListWidgetItem()
        item.setSizeHint(QSize(0, 24))
        _show_entry(item, entry)
        self.list.addItem(item)

    def _show_current(self) -> None:
        entry = self.current
        self._fields.setEnabled(entry is not None)
        self.delete.setEnabled(entry is not None)
        entry = entry or Entry()
        self.text.setText(entry.text)
        self.label.setText(entry.label)
        self.send.setChecked(entry.send)
        self.hotkey.hotkey = entry.hotkey
        self._show_text_fields(entry.hotkey is None)

    def _choose_hotkey(self) -> None:
        self._edit(hotkey=self.hotkey.hotkey)
        self._show_text_fields(self.hotkey.hotkey is None)

    def _show_text_fields(self, visible: bool) -> None:
        """Show the fields that only matter to an entry that writes a text."""
        self._form.setRowVisible(self.text, visible)
        self._form.setRowVisible(self.send, visible)

    def _edit(self, **changes: object) -> None:
        item = self.list.currentItem()
        _show_entry(item, item.data(_ENTRY_ROLE).model_copy(update=changes))
        self.changed.emit()


SEND_HINT = "Sends: Enter, the text, Enter"
TEXT_HINT = "Writes the text"
HOTKEY_HINT = "Does what the hotkey does"


def _show_entry(item: QListWidgetItem, entry: Entry) -> None:
    """Show ``entry`` in ``item``, with an icon for what it does."""
    item.setData(_ENTRY_ROLE, entry)
    item.setText(entry.title or "(empty)")
    if entry.hotkey is not None:
        icon, hint = "hotkey.svg", HOTKEY_HINT
    elif entry.send:
        icon, hint = "send.svg", SEND_HINT
    else:
        icon, hint = "text.svg", TEXT_HINT
    item.setIcon(theme.icon(_ICONS / icon))
    item.setToolTip(hint)
