"""The options page that makes, edits and deletes the user's menus."""

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from poetk import theme
from poetk.actions import Action
from poetk.app.menus.config import Menu, MenuItem
from poetk.app.menus.item_fields import EMPTY, ICONS, ItemFields, show_look
from poetk.hotkeys import HotkeyEditor
from poetk.options import EditorContext
from poetk.widgets import icon_button

MENU_LIST_WIDTH = 150
ITEM_LIST_HEIGHT = 130

NO_MENUS = (
    "Make a menu to send chat commands, paste texts and use your tools' "
    "hotkeys with the mouse, while you play."
)
HOTKEY_HINT = (
    "Opens the menu around the mouse, even while you play. "
    "Leave it empty for a menu that only another menu opens."
)

_ITEM_ROLE = Qt.ItemDataRole.UserRole


class ItemsEditor(QWidget):
    """Lists the items of a menu, and adds, edits, orders and deletes them."""

    def __init__(self, items: Sequence[MenuItem], actions: Sequence[Action]) -> None:
        """Create an editor for ``items``, which can use ``actions``."""
        super().__init__()
        self._menu_titles: Mapping[str, str] = {}
        self.list = QListWidget()
        self.list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.list.setMinimumHeight(ITEM_LIST_HEIGHT)
        theme.style(self.list, framed)
        self.new = icon_button(ICONS / "new.svg", "New item")
        self.delete = icon_button(ICONS / "delete.svg", "Delete item")
        self.fields = ItemFields(actions)

        buttons = QHBoxLayout()
        buttons.addWidget(self.new)
        buttons.addWidget(self.delete)
        buttons.addStretch()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.list, stretch=1)
        layout.addLayout(buttons)
        layout.addWidget(self.fields)

        for item in items:
            self._add(item)
        self.list.currentRowChanged.connect(lambda row: self._show_current())
        self.new.clicked.connect(lambda: self.add_item())
        self.delete.clicked.connect(lambda: self.delete_current())
        self.fields.edited.connect(self._edit)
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
        self.fields.label.setFocus()

    def delete_current(self) -> None:
        """Delete the selected item."""
        self.list.takeItem(self.list.currentRow())
        self._show_current()

    def show_actions(self, actions: Sequence[Action]) -> None:
        """Offer the hotkeys that do ``actions``."""
        self.fields.show_actions(actions)

    def show_menus(self, titles: Mapping[str, str]) -> None:
        """Offer to open the menus with ``titles``, by id."""
        self._menu_titles = titles
        for row in range(self.list.count()):
            list_item = self.list.item(row)
            self._show_item(list_item, list_item.data(_ITEM_ROLE))
        self.fields.show_menus(titles)

    def _add(self, item: MenuItem) -> None:
        list_item = QListWidgetItem()
        list_item.setSizeHint(QSize(0, 24))
        self._show_item(list_item, item)
        self.list.addItem(list_item)

    def _show_item(self, list_item: QListWidgetItem, item: MenuItem) -> None:
        """Show ``item`` in the list, with an icon for what it does."""
        list_item.setData(_ITEM_ROLE, item)
        list_item.setText(item.title(self._menu_titles) or EMPTY)
        show_look(list_item, item)

    def _show_current(self) -> None:
        """Show the selected item in the fields."""
        list_item = self.list.currentItem()
        selected = list_item is not None
        self.fields.setEnabled(selected)
        self.delete.setEnabled(selected)
        self.fields.item = list_item.data(_ITEM_ROLE) if selected else MenuItem()

    def _edit(self) -> None:
        """Take over what the user changed in the fields."""
        self._show_item(self.list.currentItem(), self.fields.item)


def framed(colors: theme.Theme) -> str:
    """A list with a frame, like that of a field."""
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

    titles_changed = Signal(dict)
    """Emitted with `titles` when a menu was added, renamed or deleted."""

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
        self.new = icon_button(ICONS / "new.svg", "New radial menu")
        self.delete = icon_button(ICONS / "delete.svg", "Delete menu")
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
        self.titles: Mapping[str, str] = titles
        """The titles of the menus as edited, by id."""
        for row, editor in enumerate(editors):
            self.list.item(row).setText(editor.title)
            others = {id: title for id, title in titles.items() if id != editor.id}
            editor.items.show_menus(others)
        self.delete.setEnabled(bool(editors))
        self.editors.setVisible(bool(editors))
        self.hint.setVisible(not editors)
        self.titles_changed.emit(titles)
