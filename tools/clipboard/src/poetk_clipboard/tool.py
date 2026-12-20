"""The Clipboard tool: saved texts and tools' hotkeys, in a radial menu."""

from collections.abc import Callable

from pydantic import BaseModel, Field
from PySide6.QtCore import QTimer

from poetk import Hotkey, HotkeyError, RadialItem, Tool
from poetk_clipboard.entries import Entries, Entry
from poetk_clipboard.keyboard import Keyboard
from poetk_clipboard.panel import PANEL_ICON, EntriesEditor

NO_TEXTS = "No texts yet"
"""Shown in the menu while there is nothing to choose."""

ACTION_DELAY_MS = 50
"""A moment for the game to take the focus back, and to notice that the mouse is
back where it was, e.g. over an item, before a tool's hotkey does its work."""

NO_HOTKEY_HINT = "Set a hotkey in the options to open the menu while you play."


class ClipboardConfig(BaseModel):
    """Options of the Clipboard."""

    menu_hotkey: Hotkey | None = Field(
        default=None,
        title="Open menu",
        description="Opens the menu of texts around the mouse, even while you play.",
    )


class Clipboard(Tool[ClipboardConfig]):
    """Writes the text, or uses the hotkey, that the player picks from a radial menu."""

    name = "Clipboard"
    icon = PANEL_ICON
    config_model = ClipboardConfig

    def start(self) -> None:
        """Show the texts in interactive mode, and listen for the hotkey."""
        self._state_file = self.context.state_file(Entries)
        self.keyboard = Keyboard()

        self.editor = EntriesEditor()
        self.editor.show_actions(self.context.actions)
        self.editor.show_entries(self._state_file.load().entries)
        self.editor.changed.connect(self._changed)
        # Shown in interactive mode only, where the texts can be edited.
        self.panel = self.context.add_panel("texts", self.name, on_demand=True)
        self.panel.icon = PANEL_ICON
        self.panel.add_widget(self.editor)
        self.panel.open()

        self.menu = self.context.add_radial_menu(self._menu_items(), self._chosen)
        self._remove_hotkey: Callable[[], None] = lambda: None
        self.context.on_config_changed(self._set_hotkey)
        self._set_hotkey(self.context.config)
        self.context.on_actions_changed(self._actions_changed)

    def _menu_items(self) -> list[RadialItem]:
        entries = [entry for entry in self.editor.entries if entry.text or entry.hotkey]
        if not entries:
            return [RadialItem(NO_TEXTS, enabled=False)]
        return [
            RadialItem(entry.title, value=entry, enabled=self._is_usable(entry))
            for entry in entries
        ]

    def _is_usable(self, entry: Entry) -> bool:
        """Whether ``entry`` is a text, or a hotkey of a tool that runs."""
        running = {action.id for action in self.context.actions}
        return entry.hotkey is None or entry.hotkey.action in running

    def _actions_changed(self) -> None:
        self.editor.show_actions(self.context.actions)
        self.menu.items = self._menu_items()

    def _changed(self) -> None:
        self._state_file.save(Entries(entries=self.editor.entries))
        self.menu.items = self._menu_items()

    def _chosen(self, item: RadialItem) -> None:
        entry: Entry = item.value
        if entry.hotkey is None:
            self.keyboard.write(entry.text, send=entry.send)
            return
        action_id = entry.hotkey.action
        QTimer.singleShot(ACTION_DELAY_MS, lambda: self._run_action(action_id))

    def _run_action(self, action_id: str) -> None:
        # Looked up only now, as the tool may have stopped in the meantime.
        for action in self.context.actions:
            if action.id == action_id:
                action.run()

    def _set_hotkey(self, config: ClipboardConfig) -> None:
        self._remove_hotkey()
        self._remove_hotkey = lambda: None
        if config.menu_hotkey is None:
            self.editor.show_status(NO_HOTKEY_HINT)
            return
        try:
            self._remove_hotkey = self.context.add_hotkey(
                config.menu_hotkey, self.menu.open
            )
        except HotkeyError as error:
            self.editor.show_status(f"Open menu hotkey: {error}")
            return
        self.editor.show_status("")
