"""The Craft assist tool: what can be used on the item under the mouse."""

import logging
from collections.abc import Callable
from pathlib import Path
from typing import override

from pydantic import BaseModel, Field

from poetk import Hotkey, HotkeyError, Tool
from poetk_craft_assist.crafts import crafts_for
from poetk_craft_assist.item_text import CopiedItem, UnknownItemError, parse_item
from poetk_craft_assist.panel import CraftView
from poetk_craft_assist.reader import COPY_SHORTCUT, ItemReader

logger = logging.getLogger(__name__)

NO_HOTKEY_HINT = "Set a hotkey in the options to read an item."
OWN_SHORTCUT_HINT = (
    f"Choose another hotkey than {COPY_SHORTCUT}: poetk presses that one in the game."
)


class CraftAssistConfig(BaseModel):
    """Options of Craft assist."""

    copy_hotkey: Hotkey | None = Field(
        default=None,
        title="Open Craft assist",
        description="Shows the item under the mouse, and what can be used on it.",
    )


class CraftAssist(Tool[CraftAssistConfig]):
    """Shows the item under the mouse when the player presses a hotkey.

    It shows on a temporary panel, which closes when the player clicks next to it.
    Reading the same item again shows it as the player left it.
    """

    name = "Craft assist"
    icon = Path(__file__).with_name("icons") / "craft-assist.svg"
    config_model = CraftAssistConfig

    def start(self) -> None:
        """Add the panel, and listen for the hotkey."""
        self.panel = self.context.add_panel("item", self.name, temporary=True)
        self.status = self.panel.add_label()
        self.status.setWordWrap(True)
        self.view = CraftView()
        self.panel.add_widget(self.view)
        self._copied: CopiedItem | None = None
        self._text = ""
        """What the game copied for the shown item."""
        self.context.on_league_changed(lambda _: self._show_item())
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
        self.status.show()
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
            self.status.setText(f"Open Craft assist hotkey: {error}")
            return
        self.status.setText(f"Press {shortcut} to read the item under the mouse.")

    def _copy(self) -> None:
        if self.context.game_focused:
            self._reader.read()

    def _read(self, text: str | None) -> None:
        if text is None:
            logger.info("The game copied no item.")
            return
        self._show(text)
        self.panel.open()

    def _show(self, text: str) -> None:
        logger.info("Copied an item:\n%s", text)
        if text == self._text:
            self.status.hide()  # It may tell about a changed hotkey.
            return
        try:
            self._copied = parse_item(text)
        except UnknownItemError as error:
            logger.info("Can't show the item: %s", error)
            self._copied = None
            self._text = ""
            self.status.setText(str(error))
            self.status.show()
            self.view.hide()
            return
        self._text = text
        self.status.hide()
        self._show_item()

    def _show_item(self) -> None:
        if self._copied is not None:
            crafts = crafts_for(self._copied.item, self.context.league)
            self.view.show_item(self._copied, crafts)
