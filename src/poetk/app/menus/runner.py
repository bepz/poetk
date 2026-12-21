"""Opening the user's menus in the game, and doing what they choose there."""

import logging
from collections.abc import Callable, Mapping

from PySide6.QtCore import QTimer

from poetk.actions import Actions
from poetk.app.menus.config import (
    ChatCommand,
    Menu,
    MenuItem,
    MenusConfig,
    OpenMenu,
    PasteText,
    UseHotkey,
)
from poetk.app.menus.writing import paste_text, send_to_chat
from poetk.config import ConfigSection
from poetk.hotkeys import HotkeyError
from poetk.overlay import Overlay
from poetk.radial_menu import RadialItem, RadialMenu
from poetk.tool import Hotkeys

NO_ITEMS = "No items yet"
"""Shown in a menu while there is nothing to choose."""

ACTION_DELAY_MS = 50
"""A moment for the game to take the focus back, and to notice that the mouse is
back where it was, e.g. over an item, before a tool's hotkey does its work."""

logger = logging.getLogger(__name__)


class Menus:
    """Opens the menus in the user's options with their hotkeys."""

    def __init__(
        self,
        section: ConfigSection[MenusConfig],
        overlay: Overlay,
        hotkeys: Hotkeys,
        actions: Actions,
    ) -> None:
        """Follow the options in ``section``. Call `start` once they are loaded.

        Args:
            section: The menus.
            overlay: Shows them.
            hotkeys: Registers their hotkeys.
            actions: What the hotkeys of the tools do, for items to use.
        """
        self.section = section
        self.actions = actions
        self._overlay = overlay
        self._hotkeys = hotkeys
        self._config = MenusConfig()
        self._radial_menus: dict[str, RadialMenu] = {}
        self._remove_hotkeys: list[Callable[[], None]] = []
        self._hotkey_problems: dict[str, str] = {}
        section.on_change(self._apply)
        actions.on_changed(self._show_items)

    @property
    def hotkey_problems(self) -> Mapping[str, str]:
        """Why a menu's hotkey doesn't work, by the menu's id."""
        return dict(self._hotkey_problems)

    def radial_menu(self, id: str) -> RadialMenu:
        """The menu with ``id`` as it shows in the game."""
        return self._radial_menus[id]

    def start(self) -> None:
        """Let the hotkeys open the menus. Without valid options, there are none."""
        self._apply(self.section.value_with_defaults)

    def set_hotkeys(self) -> None:
        """Register the menus' hotkeys, also those that were in use before."""
        for remove in self._remove_hotkeys:
            remove()
        self._remove_hotkeys.clear()
        self._hotkey_problems.clear()
        for menu in self._config.menus:
            if menu.hotkey is not None:
                self._set_hotkey(menu, menu.hotkey)

    def _set_hotkey(self, menu: Menu, hotkey: str) -> None:
        try:
            remove = self._hotkeys.add(hotkey, self._radial_menus[menu.id].open)
        except HotkeyError as error:
            logger.warning("Could not set the hotkey of %r: %s", menu.title, error)
            self._hotkey_problems[menu.id] = str(error)
        else:
            self._remove_hotkeys.append(remove)

    def _apply(self, config: MenusConfig) -> None:
        self._config = config
        for radial_menu in self._radial_menus.values():
            self._overlay.remove_radial_menu(radial_menu)
        self._radial_menus = {
            menu.id: self._overlay.add_radial_menu(self._items(menu), self._chosen)
            for menu in config.menus
        }
        self.set_hotkeys()

    def _show_items(self) -> None:
        """Show which tools' hotkeys can be used now."""
        for menu in self._config.menus:
            self._radial_menus[menu.id].items = self._items(menu)

    def _items(self, menu: Menu) -> list[RadialItem]:
        items = [self._item(item) for item in menu.items if item.action.is_complete]
        return items or [RadialItem(NO_ITEMS, enabled=False)]

    def _item(self, item: MenuItem) -> RadialItem:
        title = item.title(self._config.titles)
        match item.action:
            case OpenMenu(menu=id):
                menu = self._config.menu(id)
                if menu is None:
                    return RadialItem(title, enabled=False)
                return RadialItem(title, items=lambda: self._items(menu))
            case UseHotkey(id=id) as action:
                running = {running.id for running in self.actions.all}
                return RadialItem(title, value=action, enabled=id in running)
            case action:
                return RadialItem(title, value=action)

    def _chosen(self, item: RadialItem) -> None:
        match item.value:
            case ChatCommand() as command:
                send_to_chat(command.message)
            case PasteText(text=text):
                paste_text(text)
            case hotkey:
                QTimer.singleShot(ACTION_DELAY_MS, lambda: self._run_action(hotkey.id))

    def _run_action(self, id: str) -> None:
        # Looked up only now, as the tool may have stopped in the meantime.
        for action in self.actions.all:
            if action.id == id:
                action.run()
