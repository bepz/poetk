"""The options page that makes, edits and deletes the user's menus."""

from collections.abc import Callable, Mapping, Sequence
from itertools import groupby
from pathlib import Path
from typing import Any, override

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QPaintEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QStackedWidget,
    QStyle,
    QStyleOptionComboBox,
    QStylePainter,
    QVBoxLayout,
    QWidget,
)

from poetk import theme
from poetk.actions import Action
from poetk.app.menus.config import (
    DELETED_MENU,
    Chat,
    ChatCommand,
    Menu,
    MenuAction,
    MenuItem,
    OpenMenu,
    PasteText,
    UseHotkey,
)
from poetk.hotkeys import HotkeyEditor
from poetk.options import EditorContext
from poetk.widgets import GroupedComboBox, icon_button

MENU_LIST_WIDTH = 150
ITEM_LIST_HEIGHT = 130

NO_MENUS = (
    "Make a menu to send chat commands, paste texts and use your tools' "
    "hotkeys with the mouse, while you play."
)
NO_OTHER_MENU = "Make another menu first"
CHOOSE_MENU = "Choose a menu"
HOTKEY_HINT = (
    "Opens the menu around the mouse, even while you play. "
    "Leave it empty for a menu that only another menu opens."
)

_ICONS = Path(__file__).parents[2] / "icons"
BREADCRUMB_MARK = "\u203a"  # A single right-pointing angle, as in the radial menus.

_ITEM_ROLE = Qt.ItemDataRole.UserRole
_BREADCRUMB_ROLE = Qt.ItemDataRole.UserRole + 1
"""What the closed list shows for a hotkey: its tool, then its title."""

_KINDS = {"chat": "Chat command", "paste": "Paste text", "menu": "Open menu"}
"""What an item can do besides using the hotkeys of the tools."""

_LOOKS = {
    "chat": ("send.svg", "Sends it in the game's chat"),
    "paste": ("text.svg", "Pastes the text"),
    "hotkey": ("hotkey.svg", "Does what the hotkey does"),
    "menu": ("menus.svg", "Opens another menu"),
}
"""The icon and the tooltip of an item, by the kind of its action."""


class ActionPicker(GroupedComboBox):
    """Chooses what an item does: one of `_KINDS`, or a hotkey of a tool.

    A line sets the hotkeys apart, grouped by tool. Once chosen, a hotkey
    shows after the name of its tool, like a breadcrumb: *Stats*, an angle, *Reset*.
    """

    def __init__(self, actions: Sequence[Action]) -> None:
        """Create a list that offers the hotkeys that do ``actions``."""
        super().__init__()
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
        for kind, title in _KINDS.items():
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


class ItemsEditor(QWidget):
    """Lists the items of a menu, and adds, edits, orders and deletes them."""

    def __init__(self, items: Sequence[MenuItem], actions: Sequence[Action]) -> None:
        """Create an editor for ``items``, which can use ``actions``."""
        super().__init__()
        self._menu_titles: Mapping[str, str] = {}
        self.list = QListWidget()
        self.list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.list.setMinimumHeight(ITEM_LIST_HEIGHT)
        theme.style(self.list, _framed)
        self.new = icon_button(_ICONS / "new.svg", "New item")
        self.delete = icon_button(_ICONS / "delete.svg", "Delete item")

        # Created in the order they show, which is also the order of Tab.
        self.label = QLineEdit()
        self.label.setPlaceholderText("Optional, shown instead of what the item does")
        self.action = ActionPicker(actions)
        self.chat = QComboBox()
        for chat in Chat:
            self.chat.addItem(chat.capitalize(), chat)
        self.recipient = QLineEdit()
        self.recipient.setPlaceholderText("The name of the character")
        self.text = QLineEdit()
        self.menu = QComboBox()
        self._fields = QWidget()
        self._form = QFormLayout(self._fields)
        self._form.setContentsMargins(0, 0, 0, 0)
        self._form.addRow("Label", self.label)
        self._form.addRow("Action", self.action)
        self._form.addRow("Chat", self.chat)
        self._form.addRow("To", self.recipient)
        self._form.addRow("Text", self.text)
        self._form.addRow("Menu", self.menu)

        buttons = QHBoxLayout()
        buttons.addWidget(self.new)
        buttons.addWidget(self.delete)
        buttons.addStretch()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.list, stretch=1)
        layout.addLayout(buttons)
        layout.addWidget(self._fields)

        for item in items:
            self._add(item)
        self.list.currentRowChanged.connect(lambda row: self._show_current())
        self.new.clicked.connect(lambda: self.add_item())
        self.delete.clicked.connect(lambda: self.delete_current())
        for field in (self.label, self.recipient, self.text):
            field.textEdited.connect(lambda text: self._edit())
        for choices in (self.action, self.chat, self.menu):
            choices.activated.connect(lambda row: self._edit())
        self.list.setCurrentRow(0)
        self._show_current()  # Also without items.

    @property
    def items(self) -> list[MenuItem]:
        """The items as the user edited them, in the order of the list."""
        return [
            self.list.item(row).data(_ITEM_ROLE) for row in range(self.list.count())
        ]

    def add_item(self) -> None:
        """Add an empty item at the end and edit it."""
        self._add(MenuItem())
        self.list.setCurrentRow(self.list.count() - 1)
        self.label.setFocus()

    def delete_current(self) -> None:
        """Delete the selected item."""
        self.list.takeItem(self.list.currentRow())
        self._show_current()

    def show_actions(self, actions: Sequence[Action]) -> None:
        """Offer the hotkeys that do ``actions``."""
        self.action.show_actions(actions)

    def show_menus(self, titles: Mapping[str, str]) -> None:
        """Offer to open the menus with ``titles``, by id."""
        self._menu_titles = titles
        for row in range(self.list.count()):
            list_item = self.list.item(row)
            self._show_item(list_item, list_item.data(_ITEM_ROLE))
        self._show_current()

    def _add(self, item: MenuItem) -> None:
        list_item = QListWidgetItem()
        list_item.setSizeHint(QSize(0, 24))
        self._show_item(list_item, item)
        self.list.addItem(list_item)

    def _show_item(self, list_item: QListWidgetItem, item: MenuItem) -> None:
        """Show ``item`` in the list, with an icon for what it does."""
        icon, hint = _LOOKS[item.action.kind]
        list_item.setData(_ITEM_ROLE, item)
        list_item.setText(item.title(self._menu_titles) or "(empty)")
        list_item.setIcon(theme.icon(_ICONS / icon))
        list_item.setToolTip(hint)

    def _show_current(self) -> None:
        """Show the selected item in the fields."""
        list_item = self.list.currentItem()
        selected = list_item is not None
        self._fields.setEnabled(selected)
        self.delete.setEnabled(selected)
        item: MenuItem = list_item.data(_ITEM_ROLE) if selected else MenuItem()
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
        """Take over what the user changed in the fields."""
        action = self._edited_action()
        item = MenuItem(label=self.label.text(), action=action)
        self._show_item(self.list.currentItem(), item)
        self._show_fields_of(action)

    def _edited_action(self) -> MenuAction:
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
        self._form.setRowVisible(self.chat, is_chat)
        self._form.setRowVisible(self.recipient, is_whisper)
        self._form.setRowVisible(self.text, is_chat or isinstance(action, PasteText))
        self._form.setRowVisible(self.menu, isinstance(action, OpenMenu))
        self.text.setPlaceholderText(
            "e.g. /hideout" if is_chat else "e.g. what to search for in the stash"
        )


def _framed(colors: theme.Theme) -> str:
    line = theme.translucent(colors.accent, 100)
    return f"QListWidget {{ border: 1px solid {line}; border-radius: 3px; }}"


class MenuEditor(QWidget):
    """Edits one menu: its name, its hotkey and its items."""

    renamed = Signal()

    def __init__(
        self,
        menu: Menu,
        actions: Sequence[Action],
        on_recording: Callable[[bool], None],
    ) -> None:
        """Create an editor for ``menu``. See `MenusPage` for the rest."""
        super().__init__()
        self._menu = menu
        self.name = QLineEdit(menu.name)
        self.name.setPlaceholderText("e.g. Trade")
        self._hotkey = HotkeyEditor().create(
            menu.hotkey, optional=True, context=EditorContext(on_recording=on_recording)
        )
        self._hotkey.widget.setToolTip(HOTKEY_HINT)
        self.problem = QLabel()
        self.problem.setWordWrap(True)
        theme.style(self.problem, lambda colors: f"color: {colors.error};")
        self.items = ItemsEditor(menu.items, actions)

        self._form = QFormLayout()
        self._form.addRow("Name", self.name)
        self._form.addRow("Hotkey", self._hotkey.widget)
        self._form.addRow("", self.problem)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self._form)
        layout.addWidget(self.items, stretch=1)

        self.name.textEdited.connect(lambda text: self.renamed.emit())
        self.show_problem("")

    @property
    def id(self) -> str:
        """The id of the menu."""
        return self._menu.id

    @property
    def title(self) -> str:
        """What the menu is called, with the name as the user edited it."""
        return self._menu.model_copy(update={"name": self.name.text()}).title

    @property
    def values(self) -> dict[str, Any]:
        """The menu as the user edited it, to be validated as a `Menu`."""
        return {
            "id": self.id,
            "type": self._menu.type,
            "name": self.name.text(),
            "hotkey": self._hotkey.value(),
            "items": self.items.items,
        }

    def show_problem(self, text: str) -> None:
        """Tell the user why the hotkey doesn't work, or nothing if it does."""
        self.problem.setText(text)
        self._form.setRowVisible(self.problem, bool(text))


class MenusPage(QWidget):
    """Lists the user's menus, with an editor for the selected one."""

    def __init__(
        self,
        menus: Sequence[Menu],
        actions: Sequence[Action],
        on_recording: Callable[[bool], None] = lambda recording: None,
    ) -> None:
        """Create a page that edits ``menus``.

        Args:
            menus: The menus as they are saved.
            actions: What the hotkeys of the running tools do.
            on_recording: Called with `True` when a hotkey field starts to
                record keys, and with `False` when it stops.
        """
        super().__init__()
        self._actions = actions
        self._on_recording = on_recording
        self.list = QListWidget()
        self.list.setFixedWidth(MENU_LIST_WIDTH)
        self.new = icon_button(_ICONS / "new.svg", "New radial menu")
        self.delete = icon_button(_ICONS / "delete.svg", "Delete menu")
        self.hint = QLabel(NO_MENUS)
        self.hint.setWordWrap(True)
        self.hint.setAlignment(Qt.AlignmentFlag.AlignTop)
        theme.style_dim(self.hint)
        self.editors = QStackedWidget()

        buttons = QHBoxLayout()
        buttons.addWidget(self.new)
        buttons.addWidget(self.delete)
        buttons.addStretch()
        left = QVBoxLayout()
        left.addWidget(self.list, stretch=1)
        left.addLayout(buttons)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(left)
        layout.addWidget(self.editors, stretch=1)
        layout.addWidget(self.hint, stretch=1)

        self.list.currentRowChanged.connect(self.editors.setCurrentIndex)
        for menu in menus:
            self._add(menu)
        self.list.setCurrentRow(0)
        self._show_titles()
        self.new.clicked.connect(lambda: self.add_menu())
        self.delete.clicked.connect(lambda: self.delete_current())

    @property
    def values(self) -> dict[str, Any]:
        """The menus as the user edited them, to be validated as `MenusConfig`."""
        return {"menus": [editor.values for editor in self._editors]}

    @property
    def current(self) -> MenuEditor | None:
        """The editor of the selected menu, if there is one."""
        editor = self.editors.currentWidget()
        assert editor is None or isinstance(editor, MenuEditor)
        return editor

    def add_menu(self) -> None:
        """Add an empty menu at the end and edit it."""
        editor = self._add(Menu())
        self.list.setCurrentRow(self.list.count() - 1)
        self._show_titles()
        editor.name.setFocus()

    def delete_current(self) -> None:
        """Delete the selected menu. Items that open it stay, but do nothing."""
        editor = self.current
        assert editor is not None  # Without a menu, the button is disabled.
        # First from the stack, so that both select the same menu afterwards.
        self.editors.removeWidget(editor)
        editor.deleteLater()
        self.list.takeItem(self.list.currentRow())
        self.editors.setCurrentIndex(self.list.currentRow())
        self._show_titles()

    def show_actions(self, actions: Sequence[Action]) -> None:
        """Offer the hotkeys that do ``actions``."""
        self._actions = actions
        for editor in self._editors:
            editor.items.show_actions(actions)

    def show_hotkey_problems(self, problems: Mapping[str, str]) -> None:
        """Show why hotkeys don't work, by menu id."""
        for editor in self._editors:
            editor.show_problem(problems.get(editor.id, ""))

    def select_menu(self, id: str) -> None:
        """Show the editor of the menu with ``id``."""
        self.list.setCurrentRow([editor.id for editor in self._editors].index(id))

    @property
    def _editors(self) -> list[MenuEditor]:
        """The editors of the menus, in the order of the list."""
        widgets = (self.editors.widget(row) for row in range(self.editors.count()))
        return [widget for widget in widgets if isinstance(widget, MenuEditor)]

    def _add(self, menu: Menu) -> MenuEditor:
        editor = MenuEditor(menu, self._actions, self._on_recording)
        editor.renamed.connect(self._show_titles)
        self.editors.addWidget(editor)
        self.list.addItem(QListWidgetItem())
        return editor

    def _show_titles(self) -> None:
        """Name the menus in the list, and for the items that can open them."""
        editors = self._editors
        titles = {editor.id: editor.title for editor in editors}
        for row, editor in enumerate(editors):
            self.list.item(row).setText(editor.title)
            others = {id: title for id, title in titles.items() if id != editor.id}
            editor.items.show_menus(others)
        self.delete.setEnabled(bool(editors))
        self.editors.setVisible(bool(editors))
        self.hint.setVisible(not editors)
