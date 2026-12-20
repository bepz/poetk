"""The Craft assist tool. So far, it logs the item under the mouse."""

import logging
from collections.abc import Callable
from pathlib import Path
from typing import override

from pydantic import BaseModel, Field

from poetk import Hotkey, HotkeyError, Tool
from poetk_craft_assist.reader import COPY_SHORTCUT, ItemReader

logger = logging.getLogger(__name__)

PANEL_ICON = Path(__file__).with_name("icons") / "craft-assist.svg"

NO_HOTKEY_HINT = "Set a hotkey in the options to copy an item."
OWN_SHORTCUT_HINT = (
    f"Choose another hotkey than {COPY_SHORTCUT}: poetk presses that one in the game."
)
COPIED = "Copied the item to poetk's log."
NOTHING_COPIED = "No item copied. Hold the mouse over one in the game."


class CraftAssistConfig(BaseModel):
    """Options of Craft assist."""

    copy_hotkey: Hotkey | None = Field(
        default=None,
        title="Copy item",
        description="Copies the item under the mouse, for now into poetk's log.",
    )


class CraftAssist(Tool[CraftAssistConfig]):
    """Reads the item under the mouse when the player presses a hotkey."""

    name = "Craft assist"
    config_model = CraftAssistConfig

    def start(self) -> None:
        """Show the panel, and listen for the hotkey."""
        self.context.panel.icon = PANEL_ICON
        self.status = self.context.panel.add_label()
        self._reader = ItemReader(self._read)
        self._remove_hotkey: Callable[[], None] = lambda: None
        self.context.on_config_changed(self._set_hotkey)
        self._set_hotkey(self.context.config)
        self.context.add_action("copy_hotkey", self._copy)

    @override
    def stop(self) -> None:
        """Stop waiting for an item."""
        self._reader.stop()

    def _set_hotkey(self, config: CraftAssistConfig) -> None:
        self._remove_hotkey()
        self._remove_hotkey = lambda: None
        shortcut = config.copy_hotkey
        if shortcut is None:
            self.status.setText(NO_HOTKEY_HINT)
            return
        if shortcut == COPY_SHORTCUT:
            # As a hotkey, it wouldn't reach the game anymore.
            self.status.setText(OWN_SHORTCUT_HINT)
            return
        try:
            self._remove_hotkey = self.context.add_hotkey(shortcut, self._copy)
        except HotkeyError as error:
            self.status.setText(f"Copy item hotkey: {error}")
            return
        self.status.setText(f"Press {shortcut} to copy the item under the mouse.")

    def _copy(self) -> None:
        if self.context.game_focused:
            self._reader.read()

    def _read(self, item: str | None) -> None:
        if item is None:
            logger.info("The game copied no item.")
            self.status.setText(NOTHING_COPIED)
            return
        logger.info("Copied an item:\n%s", item)
        self.status.setText(COPIED)
