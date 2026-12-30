"""The fields that set what an item of a menu, or a text hotkey, does."""

from collections.abc import Mapping, Sequence
from itertools import groupby
from pathlib import Path
from typing import override

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPaintEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QLineEdit,
    QListWidgetItem,
    QStyle,
    QStyleOptionComboBox,
    QStylePainter,
    QWidget,
)

from poetk import theme
from poetk.actions import Action
from poetk.app.menus.config import (
    DELETED_MENU,
    ChatCommand,
    MenuAction,
    MenuItem,
    OpenMenu,
    PasteText,
    UseHotkey,
)
from poetk.chat import Chat
from poetk.widgets import GroupedComboBox

NO_OTHER_MENU = "Make another menu first"
CHOOSE_MENU = "Choose a menu"
EMPTY = "(empty)"
"""Shown in a list for an item that does nothing yet."""

ICONS = Path(__file__).parents[2] / "icons"
BREADCRUMB_MARK = "\u203a"  # A single right-pointing angle, as in the radial menus.

_BREADCRUMB_ROLE = Qt.ItemDataRole.UserRole + 1
"""What the closed list shows for a hotkey: its tool, then its title."""

MENU_KINDS = {"chat": "Chat command", "paste": "Paste text", "menu": "Open menu"}
"""What an item of a menu can do besides using the hotkeys of the tools."""

TEXT_KINDS = {"chat": "Chat command", "paste": "Paste text"}
"""What a text hotkey can do."""

_LOOKS = {
    "chat": ("send.svg", "Sends it in the game's chat"),
    "paste": ("text.svg", "Pastes the text"),
    "hotkey": ("hotkey.svg", "Does what the hotkey does"),
    "menu": ("menus.svg", "Opens a menu"),
}
"""The icon and the tooltip of an item, by the kind of its action."""


def look_of(action: MenuAction) -> tuple[Path, str]:
    """The icon file of ``action``, and a tooltip that says what it does."""
    icon, hint = _LOOKS[action.kind]
    return ICONS / icon, hint


def show_look(list_item: QListWidgetItem, item: MenuItem) -> None:
    """Give ``list_item`` the icon and tooltip of what ``item`` does."""
    icon, hint = look_of(item.action)
    list_item.setIcon(theme.icon(icon))
    list_item.setToolTip(hint)


class ActionPicker(GroupedComboBox):
    """Chooses what an item does: one of its kinds, or a hotkey of a tool.

    A line sets the hotkeys apart, grouped by tool. Once chosen, a hotkey
    shows after the name of its tool, like a breadcrumb: *Stats*, an angle, *Reset*.
    """

    def __init__(
        self, actions: Sequence[Action], kinds: Mapping[str, str] = MENU_KINDS
    ) -> None:
        """Create a list that offers ``kinds`` and the hotkeys that do ``actions``.

        ``kinds`` are the titles of the kinds of actions, by kind.
        """
        super().__init__()
        self._kinds = kinds
        self._actions: Sequence[Action] = ()
        self.show_actions(actions)

    @property
    def choice(self) -> str | UseHotkey:
        """The chosen kind of action, or hotkey.

        A hotkey of a tool that is off is added, marked as such.
        """
        return self.currentData()

    @choice.setter
    def choice(self, choice: str | UseHotkey) -> None:
        self.clear()
        for kind, title in self._kinds.items():
            self.addItem(title, kind)
        if self._actions:
            self.insertSeparator(self.count())
        for tool, actions in groupby(self._actions, key=_tool):
            self.add_header(tool)
            for action in actions:
                hotkey = UseHotkey(id=action.id, title=action.title)
                self.addItem(f"  {action.title}", hotkey)
                breadcrumb = f"{tool} {BREADCRUMB_MARK} {action.title}"
                self.setItemData(self.count() - 1, breadcrumb, _BREADCRUMB_ROLE)
        self.setCurrentIndex(self._row_of(choice))

    @property
    def shown_text(self) -> str:
        """What the closed list shows: the choice, a hotkey after its tool."""
        breadcrumb = self.currentData(_BREADCRUMB_ROLE)
        return self.currentText() if breadcrumb is None else breadcrumb

    @override
    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the list like Qt does, but with `shown_text`."""
        painter = QStylePainter(self)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        option.currentText = self.shown_text
        painter.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, option)
        painter.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, option)

    def show_actions(self, actions: Sequence[Action]) -> None:
        """Offer the hotkeys that do ``actions``, and keep what is chosen."""
        self._actions = sorted(actions, key=_tool)
        self.choice = self.choice or "chat"  # Lists them anew.

    def _row_of(self, choice: str | UseHotkey) -> int:
        """The row of ``choice``, added at the end if it is of a tool that is off."""
        if isinstance(choice, str):
            return self.findData(choice)
        for row in range(self.count()):
            offered = self.itemData(row)
            if isinstance(offered, UseHotkey) and offered.id == choice.id:
                return row
        if not self._actions:
            self.insertSeparator(self.count())
        self.addItem(f"{choice.title} (tool is off)", choice)
        return self.count() - 1


def _tool(action: Action) -> str:
    return action.tool


class ItemFields(QWidget):
    """Edits what an item does: its label, its action, and what the action needs.

    Only the fields that matter to the chosen action show.
    """

    edited = Signal()
    """The user changed the item."""

    def __init__(
        self, actions: Sequence[Action], kinds: Mapping[str, str] = MENU_KINDS
    ) -> None:
        """Create empty fields that offer ``kinds`` and the hotkeys of ``actions``.

        ``kinds`` are the titles of the kinds of actions, by kind.
        """
        super().__init__()
        self._menu_titles: Mapping[str, str] = {}
        # Created in the order they show, which is also the order of Tab.
        self.label = QLineEdit()
        self.label.setPlaceholderText("Optional, shown instead of what it does")
        self.action = ActionPicker(actions, kinds)
        self.chat = QComboBox()
        for chat in Chat:
            self.chat.addItem(chat.capitalize(), chat)
        self.recipient = QLineEdit()
        self.recipient.setPlaceholderText("The name of the character")
        self.text = QLineEdit()
        self.menu = QComboBox()
        self.form = QFormLayout(self)
        self.form.setContentsMargins(0, 0, 0, 0)
        self.form.addRow("Label", self.label)
        self.form.addRow("Action", self.action)
        self.form.addRow("Chat", self.chat)
        self.form.addRow("To", self.recipient)
        self.form.addRow("Text", self.text)
        self.form.addRow("Menu", self.menu)
        for field in (self.label, self.recipient, self.text):
            field.textEdited.connect(lambda text: self._edit())
        for choices in (self.action, self.chat, self.menu):
            choices.activated.connect(lambda row: self._edit())
        self.item = MenuItem()

    @property
    def item(self) -> MenuItem:
        """The item as the fields show it."""
        return MenuItem(label=self.label.text(), action=self._action())

    @item.setter
    def item(self, item: MenuItem) -> None:
        action = item.action
        self.label.setText(item.label)
        self.action.choice = action if isinstance(action, UseHotkey) else action.kind
        chat = action if isinstance(action, ChatCommand) else ChatCommand()
        self.chat.setCurrentIndex(self.chat.findData(chat.chat))
        self.recipient.setText(chat.recipient)
        has_text = isinstance(action, ChatCommand | PasteText)
        self.text.setText(action.text if has_text else "")
        self._list_menus(action.menu if isinstance(action, OpenMenu) else None)
        self._show_fields_of(action)

    def show_actions(self, actions: Sequence[Action]) -> None:
        """Offer the hotkeys that do ``actions``."""
        self.action.show_actions(actions)

    def show_menus(self, titles: Mapping[str, str]) -> None:
        """Offer to open the menus with ``titles``, by id, and keep the item."""
        item = self.item
        self._menu_titles = titles
        self.item = item

    def _list_menus(self, current: str | None) -> None:
        self.menu.clear()
        for id, title in self._menu_titles.items():
            self.menu.addItem(title, id)
        if current is not None and current not in self._menu_titles:
            self.menu.addItem(DELETED_MENU, current)
        self.menu.setPlaceholderText(
            CHOOSE_MENU if self.menu.count() else NO_OTHER_MENU
        )
        self.menu.setCurrentIndex(self.menu.findData(current))

    def _edit(self) -> None:
        self._show_fields_of(self._action())
        self.edited.emit()

    def _action(self) -> MenuAction:
        match self.action.choice:
            case UseHotkey() as hotkey:
                return hotkey
            case "menu":
                return OpenMenu(menu=self.menu.currentData())
            case "paste":
                return PasteText(text=self.text.text())
            case _:
                return ChatCommand(
                    chat=self.chat.currentData(),
                    recipient=self.recipient.text(),
                    text=self.text.text(),
                )

    def _show_fields_of(self, action: MenuAction) -> None:
        """Show only the fields that matter to ``action``."""
        is_chat = isinstance(action, ChatCommand)
        is_whisper = isinstance(action, ChatCommand) and action.chat is Chat.WHISPER
        self.form.setRowVisible(self.chat, is_chat)
        self.form.setRowVisible(self.recipient, is_whisper)
        self.form.setRowVisible(self.text, is_chat or isinstance(action, PasteText))
        self.form.setRowVisible(self.menu, isinstance(action, OpenMenu))
        self.text.setPlaceholderText(
            "e.g. /hideout" if is_chat else "e.g. what to search for in the stash"
        )
